# Flash ONLY vendor_boot_a with the Wi-Fi-supplicant candidate (7035h).
# Keeps boot_a (r16 UEFI), recovery_a, misc, userdata (root image + Data/auto-login state).
# Rollback: .\rollback-7035g.ps1 (re-flashes the verified 7035g vendor_boot).
# Run from an elevated/normal PowerShell with the tablet in fastboot; nothing here touches argv/boot_a.
$ErrorActionPreference = 'Stop'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$img = Join-Path $PSScriptRoot 'vendor_boot-clean-addon-7035h.img'
$rollback = 'D:\mipad\build\images-clean\vendor_boot-clean-addon-7035g.img'
$log = Join-Path $PSScriptRoot 'flash-7035h.log'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
function Fb($argline) {
  $tmp = Join-Path $PSScriptRoot 'fb.step'
  Remove-Item $tmp -ErrorAction SilentlyContinue
  & cmd.exe /c "`"$fb`" $argline > `"$tmp`" 2>&1"
  $code = $LASTEXITCODE
  $out = ((Get-Content $tmp -ErrorAction SilentlyContinue) -join ' | ')
  Log ("fastboot {0} -> exit {1}: {2}" -f $argline, $code, $out)
  return $code
}
if (-not (Test-Path $img)) { throw "missing $img" }
Log '=== flash-candidate-7035h start ==='
$dev = ((& $fb devices 2>$null | Out-String).Trim())
if ($dev -notmatch '^\S+\s+fastboot' -or $dev -match '\?\?\?') { throw "no responsive fastboot device ('$dev')" }
$soc = ((& $fb getvar battery-soc-ok 2>&1 | Select-Object -First 1 | Out-String).Trim()); Log $soc
if ($soc -notmatch 'yes') { throw 'battery-soc-ok is not yes; charge before flashing' }
$bat = ((& $fb getvar battery-voltage 2>&1 | Select-Object -First 1 | Out-String).Trim()); Log $bat
if ($bat -match '(\d+)\s*$' -and [int]$Matches[1] -lt 3600) { throw 'battery voltage < 3600 mV; charge before flashing' }
$slot = ((& $fb getvar current-slot 2>&1 | Select-Object -First 1 | Out-String).Trim()); Log $slot
# sanity: the candidate must still be the byte-verified 7035h image, and the rollback image must exist
$sha = (Get-FileHash -Algorithm SHA256 $img).Hash.ToLower()
Log ("image vendor_boot-clean-addon-7035h.img {0} bytes sha256 {1}" -f (Get-Item $img).Length, $sha)
if ($sha -ne 'b4e88a856e848175d74295b1d65acb15c6debbdc6056481d95f88f76a0e43bcc') { throw 'candidate image hash changed; refusing to flash' }
if (-not (Test-Path $rollback)) { throw "missing rollback image $rollback" }
Log ("rollback image present: {0}" -f $rollback)
if ((Fb "flash vendor_boot_a `"$img`"") -ne 0) { throw 'flash vendor_boot_a failed' }
if ((Fb 'set_active a') -ne 0) { throw 'set_active a failed' }
[void](Fb 'reboot')
Log '=== flash-candidate-7035h done; watching boot: expect owner Data: GPU addon 37 files, UKE WIFI AHB: control connect entry, UKE WIFI STATS scans>0 ==='
