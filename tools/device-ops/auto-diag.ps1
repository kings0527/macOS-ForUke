# Second-stage unattended diagnostic: waits until auto-test.ps1 finishes a flash+boot
# attempt. If the device came back to fastboot within 60 s (failed first boot), it restores
# the stock boot stack, boots OrangeFox from recovery_a (already flashed there), dumps the
# XBL/stock-UEFI logfs partition and saves a decoded text copy to D:\mipad\logs\auto-logfs.txt.
# If the device stayed away for the full 150 s (possible macOS boot), it monitors USB for
# 15 minutes and only diagnoses when fastboot returns.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\auto-test.log'
$dlog = 'D:\mipad\auto-diag.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$adb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\adb.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $dlog -Value $line -Encoding utf8; Write-Host $line }

Log 'auto-diag started; waiting for auto-test to finish'
$deadline = (Get-Date).AddHours(80)
$finished = $false
while ((Get-Date) -lt $deadline) {
    $txt = Get-Content $log -Raw -ErrorAction SilentlyContinue
    if ($txt -match 'auto-test watcher finished') { $finished = $true; break }
    Start-Sleep -Seconds 10
}
if (-not $finished) { Log 'auto-test never finished within 80h; exiting'; exit 0 }

$txt = Get-Content $log -Raw -ErrorAction SilentlyContinue
$segments = $txt -split 'auto-test watcher started'
$seg = $segments[-1]
if ($seg -notmatch 'flash boot_a: Sending') { Log 'last auto-test segment did not flash (device likely never appeared); nothing to diagnose'; exit 0 }
$failedEarly = $seg -match 't\+\s*[0-9.]+\s*s -> fastboot'
if (-not $failedEarly) {
    Log 'auto-test did not see an early fastboot return; monitoring USB for 15 min in case macOS booted'
    $end = (Get-Date).AddMinutes(15)
    while ((Get-Date) -lt $end) {
        Start-Sleep -Seconds 10
        $f = (& $fb devices 2>$null | Out-String).Trim()
        $a = (& $adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
        if ($f) { Log "fastboot returned after auto-test: $($f -replace "`n",' ')"; $failedEarly = $true; break }
        if ($a) { Log "adb device present: $($a -replace "`n",' ')"; exit 0 }
    }
    if (-not $failedEarly) { Log 'no USB device after 15 min; leaving device untouched (could be macOS booted or powered off)'; exit 0 }
}

Log 'first boot attempt failed (device back in fastboot early); starting OrangeFox logfs diagnosis'
$f = (& $fb devices 2>$null | Out-String).Trim()
if (-not $f) {
    Log 'no fastboot device now; waiting up to 10 min for it to come back'
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep -Seconds 10; $f = (& $fb devices 2>$null | Out-String).Trim(); if ($f) { break } }
    if (-not $f) { Log 'device went away; exiting'; exit 0 }
}
Log 'restoring stock boot_a and vendor_boot_a'
& $fb flash boot_a 'D:\uke-dump\stock\boot_a.img' 2>&1 | ForEach-Object { Log "flash stock boot_a: $_" }
& $fb flash vendor_boot_a 'D:\uke-dump\stock\vendor_boot_a.img' 2>&1 | ForEach-Object { Log "flash stock vendor_boot_a: $_" }
Log 'flashing OrangeFox to recovery_a'
& $fb flash recovery_a 'D:\mipad\orangefox\orangefox-r12-uke-modded-v003.img' 2>&1 | ForEach-Object { Log "flash recovery_a: $_" }
& $fb set_active a 2>&1 | ForEach-Object { Log "set_active: $_" }
& $fb reboot recovery 2>&1 | ForEach-Object { Log "reboot recovery: $_" }
$ok = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 2
    $a = (& $adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
    if ($a -match 'recovery') { $ok = $true; break }
}
if (-not $ok) { Log 'OrangeFox adb did not appear; device left with stock boot + OrangeFox in recovery_a'; exit 0 }
$id = (& $adb shell id 2>&1 | Out-String).Trim()
Log "adb in recovery: $id"
New-Item -ItemType Directory -Force -Path 'D:\mipad\logs' | Out-Null
cmd /c "adb exec-out dd if=/dev/block/by-name/logfs bs=1M 2>NUL > D:\mipad\logs\auto-logfs.bin"
$bin = 'D:\mipad\logs\auto-logfs.bin'
if (-not (Test-Path $bin) -or (Get-Item $bin).Length -lt 1000) { Log 'logfs dump empty/failed'; exit 0 }
Log "logfs dumped: $((Get-Item $bin).Length) bytes"
python -c @"
import re
d=open(r'$bin','rb').read()
txt=re.sub(rb'[^\x09\x0a\x0d\x20-\x7e]',b'\n',d).decode(errors='replace')
lines=[l.strip() for l in txt.split('\n') if l.strip()]
open(r'D:\mipad\logs\auto-logfs.txt','w',encoding='utf-8').write('\n'.join(lines))
print('lines',len(lines))
"@
Log 'decoded strings saved to D:\mipad\logs\auto-logfs.txt'
Log 'auto-diag finished'
