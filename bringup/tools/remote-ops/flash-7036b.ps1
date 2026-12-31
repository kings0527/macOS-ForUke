# Flash 7036b: latest upstream-main kernel injected into the proven 7035m payload
# (same as 7036a, only touch-hid=1 -> 2 to test the touch/WindowServer event storm).
# Only vendor_boot_a is changed; boot_a r16 UEFI, recovery, misc, userdata are untouched.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\logs\flash-7036b.log'
$vb = 'D:\mipad\build\images-clean\vendor_boot-clean-addon-7036b.img'
function Log($m) { $line = '{0} {1}' -f (Get-Date -Format 'HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log '=== flash-7036b start ==='
$dev = ((fastboot devices 2>$null | Out-String).Trim())
if ($dev -notmatch '^\S+\s+fastboot' -or $dev -match '\?\?\?') { Log "ABORT: no fastboot device ('$dev')"; exit 2 }
$soc = ((fastboot getvar battery-soc-ok 2>&1 | Select-Object -First 1 | Out-String).Trim())
$bat = ((fastboot getvar battery-voltage 2>&1 | Select-Object -First 1 | Out-String).Trim())
Log "soc: $soc"
Log "bat: $bat"
if ($soc -notmatch 'yes') { Log 'ABORT: battery-soc-ok is not yes; charge before flashing'; exit 4 }
if ($bat -match '(\d+)' -and [int]$Matches[1] -lt 3600) { Log 'ABORT: battery voltage < 3600 mV; charge before flashing'; exit 4 }
if (-not (Test-Path $vb)) { Log "ABORT: missing $vb"; exit 3 }
$h = (Get-FileHash -Algorithm SHA256 $vb).Hash.ToLower()
if ($h -ne '3f19e028354620af89d396b159f4766e3be8a0534d2b1b7bff3494877e2573f1') { Log "ABORT: vendor_boot hash mismatch $h"; exit 3 }
Log "image sha256 $h"
fastboot flash vendor_boot_a $vb 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { Log "ABORT: flash failed rc=$LASTEXITCODE"; exit 5 }
fastboot set_active a 2>&1 | ForEach-Object { Log $_ }
fastboot reboot 2>&1 | ForEach-Object { Log $_ }
Log '=== 7036b flashed; reboot requested ==='
