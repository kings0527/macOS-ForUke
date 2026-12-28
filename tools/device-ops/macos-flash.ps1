# Full macOS flash (run only after the UEFI probe says UEFI_OK, or on explicit go-ahead):
#   userdata     = userdata-root.img (17.6 GB SHNGROOT v2 macOS Data seed)
#   boot_a       = boot-final-part.img (patched UEFI)
#   vendor_boot_a= vendor_boot_final.img (payload: default=xnu, data-reset=1 for the first boot)
# Leaves stock recovery untouched. Logs to D:\mipad\macos-flash.log.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\macos-flash.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log 'macos-flash started: waiting for fastboot (up to 30 min)'
$end = (Get-Date).AddMinutes(30)
$f = ''
while ((Get-Date) -lt $end) {
    $f = (& $fb devices 2>$null | Out-String).Trim()
    if ($f) { break }
    Start-Sleep -Seconds 2
}
if (-not $f) { Log 'timed out waiting for fastboot'; exit 2 }
Log "fastboot: $($f -replace "`n",' ')"
foreach ($v in 'battery-voltage', 'battery-soc-ok') {
    $o = & $fb getvar $v 2>&1 | Out-String
    Log ("{0}: {1}" -f $v, (($o -split "`n" | Where-Object { $_ -match "^${v}:" } | Select-Object -First 1) -replace '^[a-z-]+:\s*', '').Trim())
}
Log 'flashing userdata = userdata-root.img (17.6 GB, -S 256M)'
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$out = & $fb -S 256M flash userdata 'D:\mipad\build\userdata\userdata-root.img' 2>&1 | Out-String
$lines = $out -split "`n" | Where-Object { $_.Trim() }
Log ("userdata flash finished in {0:0.0}s; last lines:" -f $sw.Elapsed.TotalSeconds)
$lines | Select-Object -Last 4 | ForEach-Object { Log "  $($_.Trim())" }
if ($out -match 'FAILED') { Log 'userdata flash FAILED'; exit 4 }
if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot after userdata flash'; exit 5 }
Log 'flashing boot_a = boot-final-part.img'
& $fb flash boot_a 'D:\mipad\build\images-final\boot-final-part.img' 2>&1 | ForEach-Object { Log "  boot_a: $($_.Trim())" }
if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot during boot_a flash'; exit 6 }
Log 'flashing vendor_boot_a = vendor_boot_final.img (default=xnu, data-reset=1, timeout=3)'
& $fb flash vendor_boot_a 'D:\mipad\build\images-final\vendor_boot_final.img' 2>&1 | ForEach-Object { Log "  vendor_boot_a: $($_.Trim())" }
if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot during vendor_boot_a flash'; exit 7 }
& $fb set_active a 2>&1 | ForEach-Object { Log "  set_active: $($_.Trim())" }
Log 'rebooting into macOS (first boot: data-reset=1 initialises the 87 GiB Data volume; takes minutes)'
$sw2 = [System.Diagnostics.Stopwatch]::StartNew()
& $fb reboot 2>&1 | ForEach-Object { Log "  reboot: $($_.Trim())" }
$last = ''
$returned = $false
while ($sw2.Elapsed.TotalSeconds -lt 420) {
    Start-Sleep -Milliseconds 700
    $f2 = (& $fb devices 2>$null | Out-String).Trim()
    $a2 = (& adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
    $state = if ($f2) { 'fastboot' } elseif ($a2) { "adb:$($a2 -replace "`n",' ')" } else { 'away' }
    if ($state -ne $last) { Log ("  t+{0:0.0}s -> {1}" -f $sw2.Elapsed.TotalSeconds, $state); $last = $state }
    if ($state -eq 'fastboot' -and $sw2.Elapsed.TotalSeconds -lt 120) { $returned = $true; break }
}
if ($returned) { Log 'MACOS_BOOT_FAILED: fastboot returned early; stock ABL fell back to fastboot. Stock boot/vendor can be restored to return to Android.' }
else { Log 'MACOS_BOOT_ATTEMPT: device stayed away for 420 s (may be booting macOS or powered off). Check the screen.' }
Log 'macos-flash finished'
