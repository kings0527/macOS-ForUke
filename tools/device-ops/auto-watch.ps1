# Unattended uke macOS bring-up watcher (72 h). Replaces auto-test.ps1:
#  - only accepts the tablet itself: USB fastboot, or a USB adb device whose ro.product.device == uke
#    (a stray Wi-Fi adb endpoint such as 192.168.0.105:5556 is ignored and never rebooted);
#  - survives transient failures: keeps waiting after every error instead of exiting;
#  - after flashing the patched no-ramdisk boot.img and the 80 MiB vendor_boot payload, monitors
#    USB for 180 s; an early fastboot return (< 90 s) counts as a failed first boot, and the watcher
#    then restores the stock boot stack, boots OrangeFox from recovery_a, dumps logfs and decodes it;
#  - logs everything to D:\mipad\auto-test.log.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\auto-test.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$adb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\adb.exe'
$bootImg = 'D:\mipad\build\images-final\boot-final-part.img'
$vendorImg = 'D:\mipad\build\images-final\vendor_boot_final.img'
$stockBoot = 'D:\uke-dump\stock\boot_a.img'
$stockVendor = 'D:\uke-dump\stock\vendor_boot_a.img'
$ofox = 'D:\mipad\orangefox\orangefox-r12-uke-modded-v003.img'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
function FbDevices { (& $fb devices 2>$null | Out-String).Trim() }
function AdbTable { @(& $adb devices 2>$null | Select-Object -Skip 1 | Where-Object { $_.Trim() }) }

function Get-TabletAdb {
    # returns @{serial; state} for the uke tablet over USB only, or $null
    foreach ($line in (AdbTable)) {
        $parts = ($line.Trim() -split '\s+')
        if ($parts.Count -lt 2) { continue }
        $serial, $state = $parts[0], $parts[1]
        if ($serial -match ':') { continue }              # network adb endpoint: not ours
        if ($state -notin @('device', 'recovery')) { continue }
        $dev = (& $adb -s $serial shell getprop ro.product.device 2>$null | Out-String).Trim()
        if ($dev -eq 'uke') { return @{ serial = $serial; state = $state } }
        Log "ignoring non-uke adb device ${serial} (device=$dev)"
    }
    return $null
}

function Diagnose {
    Log 'first boot attempt failed; starting OrangeFox logfs diagnosis'
    $f = FbDevices
    if (-not $f) {
        Log 'no fastboot device now; waiting up to 10 min'
        for ($i = 0; $i -lt 60; $i++) { Start-Sleep -Seconds 10; $f = FbDevices; if ($f) { break } }
        if (-not $f) { Log 'device went away; cannot diagnose now'; return }
    }
    Log 'restoring stock boot_a and vendor_boot_a'
    & $fb flash boot_a $stockBoot 2>&1 | ForEach-Object { Log "flash stock boot_a: $_" }
    & $fb flash vendor_boot_a $stockVendor 2>&1 | ForEach-Object { Log "flash stock vendor_boot_a: $_" }
    Log 'flashing OrangeFox to recovery_a'
    & $fb flash recovery_a $ofox 2>&1 | ForEach-Object { Log "flash recovery_a: $_" }
    & $fb set_active a 2>&1 | ForEach-Object { Log "set_active: $_" }
    & $fb reboot recovery 2>&1 | ForEach-Object { Log "reboot recovery: $_" }
    $ok = $false
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Seconds 2
        if ((AdbTable) -match 'recovery') { $ok = $true; break }
    }
    if (-not $ok) { Log 'OrangeFox adb did not appear; stock boot restored and OrangeFox sits in recovery_a'; return }
    $id = (& $adb shell id 2>&1 | Out-String).Trim()
    Log "adb in recovery: $id"
    New-Item -ItemType Directory -Force -Path 'D:\mipad\logs' | Out-Null
    cmd /c "adb exec-out dd if=/dev/block/by-name/logfs bs=1M 2>NUL > D:\mipad\logs\auto-logfs.bin"
    $bin = 'D:\mipad\logs\auto-logfs.bin'
    if (-not (Test-Path $bin) -or (Get-Item $bin).Length -lt 1000) { Log 'logfs dump empty/failed'; return }
    Log "logfs dumped: $((Get-Item $bin).Length) bytes"
    $py = "import re; d=open(r'$bin','rb').read(); txt=re.sub(rb'[^\x09\x0a\x0d\x20-\x7e]',b'\n',d).decode(errors='replace'); lines=[l.strip() for l in txt.split('\n') if l.strip()]; open(r'D:\mipad\logs\auto-logfs.txt','w',encoding='utf-8').write('\n'.join(lines)); print('lines',len(lines))"
    & python -c $py 2>&1 | ForEach-Object { Log "decode: $_" }
    Log 'decoded strings saved to D:\mipad\logs\auto-logfs.txt'
}

Log 'auto-watch (v3) started'
$end = (Get-Date).AddHours(72)
while ((Get-Date) -lt $end) {
    $f = FbDevices
    if (-not $f) {
        $t = Get-TabletAdb
        if ($t) {
            Log "tablet adb appeared: $($t.serial) [$($t.state)]; rebooting to bootloader"
            & $adb -s $t.serial reboot bootloader 2>&1 | ForEach-Object { Log "adb: $_" }
            for ($i = 0; $i -lt 40; $i++) {
                Start-Sleep -Seconds 2
                $f = FbDevices
                if ($f) { break }
            }
            if (-not $f) { Log 'no fastboot device after adb reboot; will keep waiting'; Start-Sleep -Seconds 5; continue }
        } else {
            Start-Sleep -Seconds 5
            continue
        }
    }
    Log "fastboot: $($f -replace "`n",' ')"
    # Do not flash or boot a critically empty battery: the bootloader reports battery-soc-ok=no then.
    # Ask the user to charge with the wall charger; keep waiting until the battery is ready.
    $socOk = (& $fb getvar battery-soc-ok 2>&1 | Out-String)
    if ($socOk -match 'battery-soc-ok:\s*no') {
        Log 'battery-soc-ok=no (battery too low); waiting for charge; not flashing'
        Start-Sleep -Seconds 60
        continue
    }
    & $fb set_active a 2>&1 | ForEach-Object { Log "set_active: $_" }
    Log 'flashing patched final boot.img (6 Mu patches + SB0, no ramdisk)'
    & $fb flash boot_a $bootImg 2>&1 | ForEach-Object { Log "flash boot_a: $_" }
    if (-not (FbDevices)) { Log 'lost fastboot during boot_a flash; will keep waiting'; Start-Sleep -Seconds 5; continue }
    Log 'flashing vendor_boot_a (80 MiB payload, data-reset=1, timeout=3)'
    & $fb flash vendor_boot_a $vendorImg 2>&1 | ForEach-Object { Log "flash vendor_boot_a: $_" }
    if (-not (FbDevices)) { Log 'lost fastboot during vendor_boot_a flash; will keep waiting'; Start-Sleep -Seconds 5; continue }
    & $fb set_active a 2>&1 | ForEach-Object { Log "set_active: $_" }
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    & $fb reboot 2>&1 | ForEach-Object { Log "reboot: $_" }
    $last = ''
    $earlyFastboot = $false
    while ($sw.Elapsed.TotalSeconds -lt 180) {
        Start-Sleep -Milliseconds 700
        $f2 = FbDevices
        $a2 = (AdbTable | Where-Object { $_ -match 'device|recovery' }) -join ';'
        $state = if ($f2) { 'fastboot' } elseif ($a2) { "adb:$($a2 -replace "`n",' ')" } else { 'away' }
        if ($state -ne $last) { Log ("t+{0:0.0}s -> {1}" -f $sw.Elapsed.TotalSeconds, $state); $last = $state }
        if ($state -eq 'fastboot') {
            if ($sw.Elapsed.TotalSeconds -lt 90) { $earlyFastboot = $true; break }
            else { Log 'fastboot returned after 90 s (slow failure)'; $earlyFastboot = $true; break }
        }
        if ($state -ne 'away') { Start-Sleep -Seconds 1 }
    }
    if ($earlyFastboot) {
        Diagnose
        Log 'diagnosis finished; resetting for next attempt in 20 s'
        Start-Sleep -Seconds 20
    } else {
        Log 'device stayed away for 180 s (possible macOS boot); monitoring USB for 20 min'
        $m = [System.Diagnostics.Stopwatch]::StartNew()
        while ($m.Elapsed.TotalSeconds -lt 1200) {
            Start-Sleep -Seconds 10
            if (FbDevices) { Log 'fastboot returned after a long wait (failed boot)'; Diagnose; break }
            if ((AdbTable) -match 'device|recovery') { Log 'adb device present; stopping monitor'; break }
        }
        Log 'monitor window over; back to waiting loop'
    }
}
Log 'auto-watch timed out after 72 h'
