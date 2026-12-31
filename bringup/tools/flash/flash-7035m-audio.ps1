# Flash ONLY vendor_boot_a with the 7035m candidate (ShengAudio HAL + uke-sensors=0).
# boot_a (r16 UEFI), userdata/Data, recovery, misc are left untouched.
# Rollback: flash vendor_boot-clean-addon-7035l.img back to vendor_boot_a.
param([switch]$NoReboot)
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\logs\flash-7035m-audio.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$vb = 'D:\mipad\build\images-clean\vendor_boot-clean-addon-7035m.img'
$expectSha = 'dc6f8e43f5f6ab41b14e792a31aa9d44ba6614676eef3d2a65b660cec4b52a56'
New-Item -ItemType Directory -Force -Path (Split-Path $log -Parent) | Out-Null
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
function Fb($argline) {
  $sl = "$log.step"; Remove-Item $sl -ErrorAction SilentlyContinue
  & cmd.exe /c "`"$fb`" $argline >> `"$sl`" 2>&1"
  $code = $LASTEXITCODE
  $out = ((Get-Content $sl -ErrorAction SilentlyContinue) -join ' | ')
  Log ("fastboot {0} -> exit {1}: {2}" -f $argline, $code, $out)
  return $code
}
if (!(Test-Path $vb)) { Log "ABORT: missing $vb"; exit 2 }
$sha = (Get-FileHash -Algorithm SHA256 $vb).Hash.ToLower()
$bytes = (Get-Item $vb).Length
Log ("candidate {0} bytes={1} sha256={2}" -f $vb, $bytes, $sha)
if ($sha -ne $expectSha) { Log "ABORT: sha256 mismatch (expected $expectSha)"; exit 2 }
Get-Process fastboot -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 500
$dev = ((& $fb devices 2>$null | Out-String).Trim())
if ($dev -notmatch '^\S+\s+fastboot' -or $dev -match '\?\?\?') { Log "ABORT: no responsive fastboot device ('$dev')"; exit 2 }
Log "fastboot device: $dev"
$bat = ((& $fb getvar battery-voltage 2>&1 | Select-Object -First 1 | Out-String).Trim())
$soc = ((& $fb getvar battery-soc-ok 2>&1 | Select-Object -First 1 | Out-String).Trim())
$cur = ((& $fb getvar current-slot 2>&1 | Select-Object -First 1 | Out-String).Trim())
Log $bat; Log $soc; Log $cur
if ($soc -notmatch 'yes') { Log 'ABORT: battery-soc-ok is not yes'; exit 4 }
if ($bat -match '(\d+)\s*$' -and [int]$Matches[1] -lt 3600) { Log 'ABORT: battery voltage < 3600 mV; charge before flashing'; exit 4 }
if ((Fb "flash vendor_boot_a `"$vb`"") -ne 0) { exit 3 }
if ((Fb 'set_active a') -ne 0) { exit 3 }
if (-not $NoReboot) { [void](Fb 'reboot') }
Log '=== 7035m vendor_boot_a flashed; boot_a untouched ==='
