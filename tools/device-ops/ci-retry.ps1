# Keep GitHub-hosted macOS builds queueing until a runner is allocated and the workflow succeeds.
# For each workflow (package / build-data-seed / build-macos27-gpu-addon):
#   - latest run active (queued/in_progress) -> wait
#   - latest run success -> done
#   - latest run cancelled/failed without ever getting a runner -> re-dispatch on the alternate label
#   - latest run failed after executing steps:
#       seed/addon  -> re-dispatch (up to 4 consecutive real failures, then wait for a code fix)
#       package     -> only re-dispatch when D:\mipad\retry-package.flag exists (then the flag is consumed)
# Logs every action to D:\mipad\ci-retry.log
param(
  [string]$Repo = 'kings0527/uke-macos-build',
  [int]$PollSeconds = 40,
  [int]$MaxMinutes = 360
)
$log = 'D:\mipad\ci-retry.log'
$flag = 'D:\mipad\retry-package.flag'
function Log($m) { $line = "{0} {1}" -f (Get-Date).ToString('HH:mm:ss'), $m; Add-Content -Path $log -Value $line; Write-Host $line }
function Gh($argsArr) { $out = & gh @argsArr 2>$null; if ($LASTEXITCODE -ne 0) { return $null }; return $out }
function Get-Runs($wf) {
  $raw = Gh @('api', "repos/$Repo/actions/workflows/$wf/runs?per_page=8")
  if (-not $raw) { return $null }
  return (($raw -join "`n") | ConvertFrom-Json).workflow_runs
}
function Get-Jobs($rid) {
  $raw = Gh @('api', "repos/$Repo/actions/runs/$rid/jobs")
  if (-not $raw) { return $null }
  return (($raw -join "`n") | ConvertFrom-Json).jobs
}
function Dispatch($wf, $fields, $ref = 'main') {
  $a = @('workflow', 'run', $wf, '-R', $Repo, '--ref', $ref)
  foreach ($k in $fields.Keys) { $a += @('-f', "$k=$($fields[$k])") }
  $out = & gh @a 2>&1
  if ($LASTEXITCODE -ne 0) { Log "dispatch $wf failed: $out" }
  return ($LASTEXITCODE -eq 0)
}
$labels = @('macos-15', 'macos-26')
$index = @{ 'package.yml' = 0; 'build-data-seed.yml' = 0; 'build-macos27-gpu-addon.yml' = 1 }
$failCount = @{ 'package.yml' = 0; 'build-data-seed.yml' = 0; 'build-macos27-gpu-addon.yml' = 0 }
$lastNote = @{}
$start = Get-Date
Log 'ci-retry.ps1 started'
while (((Get-Date) - $start).TotalMinutes -lt $MaxMinutes) {
  $allDone = $true
  foreach ($wf in @('package.yml', 'build-data-seed.yml', 'build-macos27-gpu-addon.yml')) {
    $runs = Get-Runs $wf
    if (-not $runs) { $allDone = $false; continue }
    $latest = $runs | Sort-Object created_at -Descending | Select-Object -First 1
    if (-not $latest) { Log "$wf : no runs yet"; $allDone = $false; continue }
    $rname = switch ($wf) { 'package.yml' { 'package' } 'build-data-seed.yml' { 'data-seed' } default { 'addon' } }
    if ($latest.status -eq 'in_progress' -or $latest.status -eq 'queued' -or $latest.status -eq 'waiting' -or $latest.status -eq 'requested' -or $latest.status -eq 'pending') {
      $jobs = Get-Jobs $latest.id
      $runner = ''
      if ($jobs -and $jobs.Count -gt 0) { $runner = $jobs[0].runner_name }
      $note = "{0} run {1} {2} runner='{3}' since {4}" -f $rname, $latest.id, $latest.status, $runner, $latest.created_at
      if ($lastNote[$wf] -ne $note) { Log $note; $lastNote[$wf] = $note }
      $allDone = $false
      continue
    }
    if ($latest.conclusion -eq 'success') {
      $note = "$rname run $($latest.id) SUCCESS"
      if ($lastNote[$wf] -ne $note) { Log $note; $lastNote[$wf] = $note }
      continue
    }
    $jobs = Get-Jobs $latest.id
    $rn = ''; $steps = 0
    if ($jobs -and $jobs.Count -gt 0) { $rn = [string]$jobs[0].runner_name; $steps = @($jobs[0].steps).Count }
    $neverRan = ((-not $rn) -or ($steps -eq 0))
    $doRetry = $false
    if ($neverRan) { $doRetry = $true }
    elseif ($wf -eq 'package.yml') {
      if (Test-Path $flag) { Remove-Item $flag -Force; $doRetry = $true; $failCount[$wf] = 0 }
      else { Log "package run $($latest.id) failed after running (runner=$rn steps=$steps) -> waiting for code fix (touch retry-package.flag to retry)"; $allDone = $false; continue }
    }
    else {
      $failCount[$wf] = [int]$failCount[$wf] + 1
      if ($failCount[$wf] -le 5) { $doRetry = $true }
      else { Log "$rname run $($latest.id) failed $($failCount[$wf]) times after running -> waiting for code fix"; $allDone = $false; continue }
    }
    if (-not $doRetry) { $allDone = $false; continue }
    $cur = $labels[$index[$wf]]
    $nxt = ($labels | Where-Object { $_ -ne $cur } | Select-Object -First 1)
    $index[$wf] = [array]::IndexOf($labels, $nxt)
    $ok = $false
    switch ($wf) {
      'package.yml' { $ok = Dispatch $wf @{ runner = $nxt; os = 'macos-27.3-uke' } }
      'build-data-seed.yml' { $ok = Dispatch $wf @{ runner = $nxt; data_gib = '87'; skip_setup = 'true'; user = 'uke:uke1234'; auto_login = 'true' } }
      'build-macos27-gpu-addon.yml' { $ok = Dispatch $wf @{ runner = $nxt; xcode = ($(if ($nxt -eq 'macos-26') { '26.6' } else { '16.4' })); metal_commit = 'a4f768f65f08cd7c1b1e33588a1d600774641049' } }
    }
    Log "$rname run $($latest.id) ended=$($latest.conclusion) neverRan=$neverRan -> re-dispatch on $nxt ok=$ok"
    $allDone = $false
    Start-Sleep -Seconds 6
  }
  if ($allDone) { Log 'ALL THREE WORKFLOWS SUCCEEDED'; break }
  Start-Sleep -Seconds $PollSeconds
}
Log 'ci-retry.ps1 exit'
