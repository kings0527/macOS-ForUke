# Wait for the tablet to (re)appear on USB, then flash the patched UEFI boot image and test first boot.
# Logs everything to D:\mipad\auto-test.log. Stops after one test cycle.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\auto-test.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$adb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\adb.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log 'auto-test watcher started'
$end = (Get-Date).AddHours(72)
$found = $false
while ((Get-Date) -lt $end) {
    $fbdev = (& $fb devices 2>$null | Out-String).Trim()
    $adbdev = (& $adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
    if ($fbdev) { Log "fastboot device appeared: $($fbdev -replace "`n", ' ')"; $found = $true; break }
    if ($adbdev) { Log "adb device appeared: $($adbdev -replace "`n", ' ')"; $found = $true; break }
    Start-Sleep -Seconds 5
}
if (-not $found) { Log 'timed out waiting for a device'; exit 2 }
# If the tablet is in Android/recovery, reboot to the bootloader first.
$fbdev = (& $fb devices 2>$null | Out-String).Trim()
if (-not $fbdev) {
    Log 'rebooting adb device to bootloader'
    & $adb reboot bootloader 2>&1 | ForEach-Object { Log "adb: $_" }
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 2
        $fbdev = (& $fb devices 2>$null | Out-String).Trim()
        if ($fbdev) { break }
    }
    if (-not $fbdev) { Log 'no fastboot device after adb reboot'; exit 3 }
}
Log "fastboot: $($fbdev -replace "`n", ' ')"
foreach ($v in 'battery-voltage', 'battery-soc-ok', 'current-slot', 'slot-retry-count:a', 'slot-unbootable:a') {
    $o = & $fb getvar $v 2>&1 | Out-String
    Log ("getvar {0}: {1}" -f $v, (($o -split "`n" | Where-Object { $_ -match "battery|current-slot|slot-" } | Select-Object -First 1).Trim()))
}
Log 'flashing patched DEBUG boot.img (Mu patches + SB0, no ramdisk)'
& $fb flash boot_a 'D:\mipad\build\images-final\boot-final-part.img' 2>&1 | ForEach-Object { Log "flash boot_a: $_" }
if ($LASTEXITCODE -ne 0) { Log 'boot_a flash failed'; exit 4 }
Log 'flashing vendor_boot_a (80 MiB payload, data-reset=1, timeout=3)'
& $fb flash vendor_boot_a 'D:\mipad\build\images-final\vendor_boot_final.img' 2>&1 | ForEach-Object { Log "flash vendor_boot_a: $_" }
if ($LASTEXITCODE -ne 0) { Log 'vendor_boot_a flash failed'; exit 5 }
& $fb set_active a 2>&1 | ForEach-Object { Log "set_active: $_" }
$sw = [System.Diagnostics.Stopwatch]::StartNew()
& $fb reboot 2>&1 | ForEach-Object { Log "reboot: $_" }
$last = ''
while ($sw.Elapsed.TotalSeconds -lt 150) {
    Start-Sleep -Milliseconds 700
    $f = (& $fb devices 2>$null | Out-String).Trim()
    $a = (& $adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
    $state = if ($f) { 'fastboot' } elseif ($a) { "adb:$($a -replace "`n", ' ')" } else { 'away' }
    if ($state -ne $last) { Log ("t+{0:0.0}s -> {1}" -f $sw.Elapsed.TotalSeconds, $state); $last = $state }
    if ($state -eq 'fastboot' -and $sw.Elapsed.TotalSeconds -lt 60) { break }
}
Log 'auto-test watcher finished'




