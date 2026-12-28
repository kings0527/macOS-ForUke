# Fallback charging setup: when the tablet is in fastboot, flash the stock boot stack so the
# official Android recovery (with working battery/charger drivers) can boot and charge at full speed:
#   boot_a        = stock boot_a.img
#   vendor_boot_a = stock vendor_boot_a.img
#   recovery_a    = stock recovery.img (official ROM)
# then `fastboot reboot recovery`, wait for adb, print battery info. Logs to D:\mipad\stock-charge.log.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\stock-charge.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$adb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\adb.exe'
$rom = 'D:\uke-rom\rom\uke_images_OS3.0.306.0.WOZCNXM_16.0\images'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log 'stock-charge watcher started (waits for fastboot up to 6 h)'
$end = (Get-Date).AddHours(6)
$done = $false
while ((Get-Date) -lt $end -and -not $done) {
    $f = (& $fb devices 2>$null | Out-String).Trim()
    if (-not $f) { Start-Sleep -Seconds 3; continue }
    Log "fastboot: $($f -replace "`n",' ')"
    foreach ($v in 'battery-voltage', 'battery-soc-ok') {
        $o = & $fb getvar $v 2>&1 | Out-String
        Log ("{0}: {1}" -f $v, (($o -split "`n" | Where-Object { $_ -match "^${v}:" } | Select-Object -First 1) -replace '^[a-z-]+:\s*', '').Trim())
    }
    Log 'flashing stock boot_a'
    & $fb flash boot_a "$rom\boot.img" 2>&1 | ForEach-Object { Log "boot_a: $_" }
    if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'left fastboot during boot_a flash'; continue }
    Log 'flashing stock vendor_boot_a'
    & $fb flash vendor_boot_a "$rom\vendor_boot.img" 2>&1 | ForEach-Object { Log "vendor_boot_a: $_" }
    if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'left fastboot during vendor_boot_a flash'; continue }
    Log 'flashing stock recovery into recovery_a'
    & $fb flash recovery_a "$rom\recovery.img" 2>&1 | ForEach-Object { Log "recovery_a: $_" }
    if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'left fastboot during recovery_a flash'; continue }
    & $fb set_active a 2>&1 | ForEach-Object { Log "set_active: $_" }
    Log 'rebooting to stock recovery'
    & $fb reboot recovery 2>&1 | ForEach-Object { Log "reboot recovery: $_" }
    $ok = $false
    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 2
        $a = (& $adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
        if ($a -match 'recovery|device') { $ok = $true; break }
    }
    if ($ok) {
        $d = (& $adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
        Log "adb: $($d -replace "`n",' ')"
        $id = (& $adb shell id 2>&1 | Out-String).Trim()
        Log "adb shell id: $id"
        foreach ($n in 'battery', 'battery1', 'usb', 'pc_port', 'main', 'bms') {
            $u = (& $adb shell "cat /sys/class/power_supply/$n/uevent 2>/dev/null" 2>&1 | Out-String).Trim()
            if ($u) { Log "=== $n ==="; ($u -split "`n" | Where-Object { $_ -match 'VOLTAGE_NOW|CURRENT_NOW|CAPACITY|STATUS|CHARGE_TYPE|TEMP|ONLINE|PRESENT|CHARGE_FULL|POWER_NOW' }) | ForEach-Object { Log "  $_" } }
        }
        Log 'DONE: stock recovery booted (check battery lines above). Plug wall charger; stock recovery shows battery %.'
    } else {
        Log 'WARN: no adb after reboot recovery; check screen; device may need wall charger now'
    }
    $done = $true
}
if (-not $done) { Log 'timed out waiting for fastboot' }
