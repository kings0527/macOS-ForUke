# UEFI probe (does not touch userdata): flash the patched UEFI boot image + the charge-safe payload
# (UniXNU menu timeout=3 s, default action = shutdown) and reboot. If the patched UEFI really reaches
# the UniXNU menu, the device powers off after ~3 s and USB stays away. If the UEFI dies early, the
# stock ABL falls back to fastboot within ~6-10 s and the fastboot device reappears.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\uefi-probe.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log 'uefi-probe started: waiting for fastboot (up to 30 min)'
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
Log 'flashing boot_a = boot-final-part.img (patched UEFI: 6 Mu patches + SB0, no ramdisk)'
& $fb flash boot_a 'D:\mipad\build\images-final\boot-final-part.img' 2>&1 | ForEach-Object { Log "  boot_a: $_" }
if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot during boot_a flash'; exit 3 }
Log 'flashing vendor_boot_a = vendor_boot_charge.img (UniXNU menu 3 s -> shutdown; data-reset=0)'
& $fb flash vendor_boot_a 'D:\mipad\build\images-final\vendor_boot_charge.img' 2>&1 | ForEach-Object { Log "  vendor_boot_a: $_" }
if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot during vendor_boot_a flash'; exit 3 }
& $fb set_active a 2>&1 | ForEach-Object { Log "  set_active: $_" }
Log 'rebooting; watching USB for 90 s. UEFI_OK = device stays away (menu shown, then shutdown). UEFI_FAILED = fastboot returns.'
$sw = [System.Diagnostics.Stopwatch]::StartNew()
& $fb reboot 2>&1 | ForEach-Object { Log "  reboot: $_" }
$last = ''
$returned = $false
while ($sw.Elapsed.TotalSeconds -lt 90) {
    Start-Sleep -Milliseconds 600
    $f2 = (& $fb devices 2>$null | Out-String).Trim()
    $state = if ($f2) { 'fastboot' } else { 'away' }
    if ($state -ne $last) { Log ("  t+{0:0.0}s -> {1}" -f $sw.Elapsed.TotalSeconds, $state); $last = $state }
    if ($state -eq 'fastboot') { $returned = $true; break }
}
if ($returned) { Log 'UEFI_FAILED: fastboot came back within 90 s (patched UEFI did not reach the UniXNU menu)' }
else { Log 'UEFI_OK: device stayed away for 90 s; if the screen showed the UniXNU menu for ~3 s then powered off, the patched UEFI works' }
Log 'uefi-probe finished'
