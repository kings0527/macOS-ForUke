# FINAL macOS flash with auto-boot payload (timeout = 0, default = xnu, data-reset = 1).
#   boot_a        = artifacts\boot-props-avb.img  (BootShim + UEFI + stock-props AVB footer; boots to UniXNU menu, verified by QR log)
#   vendor_boot_a = build\images-final\vendor_boot_auto.img (payload unixnu.toml timeout=0 default=xnu data-reset=1)
#   userdata      = build\userdata\userdata-root.img (17.6 GB SHNGROOT v2 macOS image, sha256 35b1c581...)
# Waits up to 45 min for fastboot 717d9bc1 (uke). Logs to D:\mipad\flash-macos-auto.log.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\flash-macos-auto.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$boot = 'D:\mipad\.pi-board\fields\flux-1798449249942--field-1798449249974\artifacts\boot-props-avb.img'
$vendor = 'D:\mipad\build\images-final\vendor_boot_auto.img'
$userdata = 'D:\mipad\build\userdata\userdata-root.img'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log "flash-macos-autoboot start (waits for fastboot up to 45 min)"
foreach ($p in $boot, $vendor, $userdata) { if (-not (Test-Path $p)) { Log "MISSING $p"; exit 2 } }
$f = ''
$end = (Get-Date).AddMinutes(45)
while ((Get-Date) -lt $end) {
    $lines = @(& $fb devices 2>$null | Where-Object { $_ -match 'fastboot' })
    $f = ($lines | Where-Object { $_ -match '717d9bc1' } | Select-Object -First 1)
    if (-not $f) { $f = $lines | Select-Object -First 1 }
    if ($f) { break }
    Start-Sleep -Seconds 2
}
if (-not $f) { Log 'timed out waiting for fastboot'; exit 2 }
Log "fastboot: $($f.Trim())"
$socOk = ''
$volt = 0
while ($true) {
    $o = & $fb getvar battery-soc-ok 2>&1 | Out-String
    $socOk = (($o -split "`n" | Where-Object { $_ -match 'battery-soc-ok:' } | Select-Object -First 1) -replace '^[a-z-]+:\s*', '').Trim()
    $o2 = & $fb getvar battery-voltage 2>&1 | Out-String
    $vt = (($o2 -split "`n" | Where-Object { $_ -match 'battery-voltage:' } | Select-Object -First 1) -replace '^[a-z-]+:\s*', '').Trim()
    if ($vt -match '^\d+$') { $volt = [int]$vt }
    Log ("battery: soc-ok=$socOk voltage=$volt mV")
    if ($socOk -eq 'yes' -and $volt -ge 3700) { break }
    if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot while waiting for battery; waiting for it again'; break }
    Log 'battery too low for a 17.6 GB write + first boot; waiting 60 s (charge on wall charger; this script only runs while the tablet is in FASTBOOT on the PC)'
    Start-Sleep -Seconds 60
}
if ($socOk -ne 'yes' -or $volt -lt 3700) {
    # keep waiting for the operator to re-enter fastboot with a charged battery
    $sw0 = [System.Diagnostics.Stopwatch]::StartNew()
    while ($sw0.Elapsed.TotalMinutes -lt 120) {
        Start-Sleep -Seconds 5
        $lines = @(& $fb devices 2>$null | Where-Object { $_ -match 'fastboot' })
        if ($lines) { Log 'fastboot came back; re-checking battery'; break }
    }
    if (-not $lines) { Log 'gave up waiting for a charged fastboot'; exit 3 }
    continue
}
Log '--- step 1/3: flash userdata-root.img (17.6 GB, -S 256M) ---'
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$out = & $fb -S 256M flash userdata $userdata 2>&1 | Out-String
$sw.Stop()
$lines = $out -split "`n" | Where-Object { $_.Trim() }
Log ("userdata flash took {0:0.0}s; last lines:" -f $sw.Elapsed.TotalSeconds)
$lines | Select-Object -Last 4 | ForEach-Object { Log "  $($_.Trim())" }
if ($out -match 'FAILED') { Log 'userdata flash FAILED'; exit 4 }
if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot after userdata; aborting'; exit 5 }
Log '--- step 2/3: flash boot_a = boot-props-avb.img ---'
& $fb flash boot_a $boot 2>&1 | ForEach-Object { Log "  $($_.Trim())" }
if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot during boot_a; aborting'; exit 6 }
Log '--- step 3/3: flash vendor_boot_a = vendor_boot_auto.img (timeout=0 default=xnu data-reset=1) ---'
& $fb flash vendor_boot_a $vendor 2>&1 | ForEach-Object { Log "  $($_.Trim())" }
if (-not ((& $fb devices 2>$null | Out-String).Trim())) { Log 'device left fastboot during vendor_boot_a; aborting'; exit 7 }
& $fb set_active a 2>&1 | ForEach-Object { Log "  $($_.Trim())" }
Log 'rebooting into macOS (UniXNU auto-boots xnu; first boot data-reset=1 initialises Data, may take minutes)'
$sw2 = [System.Diagnostics.Stopwatch]::StartNew()
& $fb reboot 2>&1 | ForEach-Object { Log "  reboot: $($_.Trim())" }
$last = ''
$returned = $false
while ($sw2.Elapsed.TotalSeconds -lt 900) {
    Start-Sleep -Milliseconds 700
    $f2 = (& $fb devices 2>$null | Out-String).Trim()
    $a2 = (& adb devices 2>$null | Select-Object -Skip 1 | Where-Object { $_ -notmatch 'PME110|OP61C1L1' } | Out-String).Trim()
    $state = if ($f2) { 'fastboot' } elseif ($a2) { "adb:$($a2 -replace "`n",' ')" } else { 'away' }
    if ($state -ne $last) { Log ("  t+{0:0.0}s -> {1}" -f $sw2.Elapsed.TotalSeconds, $state); $last = $state }
    if ($state -eq 'fastboot' -and $sw2.Elapsed.TotalSeconds -lt 120) { $returned = $true; break }
    if ($state -eq 'fastboot' -and $sw2.Elapsed.TotalSeconds -gt 600) { $returned = $true; break }
}
if ($returned) { Log 'RESULT: fastboot came back (boot failed or returned).' } else { Log 'RESULT: device stayed away 900 s (macOS boot or hang). Check the screen.' }
Log 'flash-macos-autoboot finished'
