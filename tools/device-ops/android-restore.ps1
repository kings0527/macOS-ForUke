# Break the low-battery boot loop: the tablet has stock Android boot_a/vendor_boot_a/recovery_a but the
# old macOS userdata image, so every boot attempt fails to mount /data, reboots, and wastes charge.
# When the tablet appears in fastboot: flash the stock Android userdata.img (sparse, ~788 MB), then
# `fastboot reboot` into HyperOS so the real charging stack runs. userdata-root.img stays on this PC.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\android-restore.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$adb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\adb.exe'
$img = 'D:\uke-rom\rom\uke_images_OS3.0.306.0.WOZCNXM_16.0\images\userdata.img'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log 'android-restore watcher started (waiting for fastboot up to 6 h)'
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
    Log 'flashing stock Android userdata.img (sparse, restores /data so Android can boot and charge)'
    & $fb flash userdata $img 2>&1 | ForEach-Object { Log "userdata: $_" }
    if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot during userdata flash; will wait for it again'; continue }
    & $fb set_active a 2>&1 | ForEach-Object { Log "set_active: $_" }
    Log 'rebooting into stock Android'
    & $fb reboot 2>&1 | ForEach-Object { Log "reboot: $_" }
    $ok = $false
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 2
        $a = (& $adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
        if ($a -match '\bdevice\b') { $ok = $true; break }
        if ((& $fb devices 2>$null | Out-String).Trim()) { Log 'device is back in fastboot (Android boot failed)'; break }
    }
    if ($ok) {
        Log 'Android adb came up; reading battery'
        $b = (& $adb shell 'cat /sys/class/power_supply/battery/uevent' 2>&1 | Out-String)
        ($b -split "`n" | Where-Object { $_ -match 'CAPACITY=|STATUS=|VOLTAGE_NOW=|CURRENT_NOW=|TEMP=' }) | ForEach-Object { Log "  $($_.Trim())" }
        Log 'DONE: stock Android is running. Plug wall charger; battery should now charge at full speed.'
    } else {
        Log 'WARN: adb did not come up after reboot; check screen. Device may still need wall charger.'
    }
    $done = $true
}
if (-not $done) { Log 'timed out waiting for fastboot' }
