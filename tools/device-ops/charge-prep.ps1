# Wait (up to 60 min) for the tablet to appear in fastboot, then flash the charge-safe pair:
#   boot_a        = boot-final-part.img   (patched UEFI, SB0, no ramdisk)
#   vendor_boot_a = vendor_boot_charge.img (UniXNU menu default=shutdown, xnu data-reset=0)
# and LEAVE THE DEVICE IN FASTBOOT (no reboot): the user then swaps the cable to the wall charger
# so the bootloader's charger can charge without booting Android/macOS.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\charge-prep.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log 'charge-prep watcher started (waiting for fastboot; will flash charge-safe pair and not reboot)'
$end = (Get-Date).AddHours(8)
$done = $false
while ((Get-Date) -lt $end -and -not $done) {
    $f = (& $fb devices 2>$null | Out-String).Trim()
    if (-not $f) { Start-Sleep -Seconds 3; continue }
    Log "fastboot device: $($f -replace "`n",' ')"
    foreach ($v in 'battery-voltage', 'battery-soc-ok') {
        $o = & $fb getvar $v 2>&1 | Out-String
        Log ("{0}: {1}" -f $v, (($o -split "`n" | Where-Object { $_ -match "^${v}:" } | Select-Object -First 1) -replace '^[a-z-]+:\s*', '').Trim())
    }
    Log 'flashing boot_a = boot-final-part.img'
    & $fb flash boot_a 'D:\mipad\build\images-final\boot-final-part.img' 2>&1 | ForEach-Object { Log "flash boot_a: $_" }
    if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot after boot_a; will wait for it again'; continue }
    Log 'flashing vendor_boot_a = vendor_boot_charge.img'
    & $fb flash vendor_boot_a 'D:\mipad\build\images-final\vendor_boot_charge.img' 2>&1 | ForEach-Object { Log "flash vendor_boot_a: $_" }
    if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot after vendor_boot_a; will wait for it again'; continue }
    & $fb set_active a 2>&1 | ForEach-Object { Log "set_active: $_" }
    Log 'DONE: charge-safe pair flashed. Device left in FASTBOOT (no reboot). Swap cable to wall charger; keep it in fastboot.'
    $done = $true
}
if (-not $done) { Log 'timed out waiting for fastboot' }
