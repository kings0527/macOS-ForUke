# Read the userdata log window (32 MiB tail) using OrangeFox's root adb, then restore the r16 images
# + stock recovery AND clear the BCB that `fastboot reboot recovery` left in misc (otherwise the next
# boot runs boot_a's UEFI with Recovery:1 and crashes in ArmCpuDxe).
# Never touches userdata itself; never runs oem lock. Device must be in responsive fastboot.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\logs\readback-stock.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$adb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\adb.exe'
$stock = 'D:\uke-rom\rom\uke_images_OS3.0.306.0.WOZCNXM_16.0\images'
$ofox = 'D:\mipad\orangefox\orangefox-r12-uke-modded-v003.img'
$r16 = 'D:\mipad\build\images-16k'
$zero = 'D:\mipad\build\misc-zero-4m.bin'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
function Fb($argline) {
  $sl = "$log.step"; Remove-Item $sl -ErrorAction SilentlyContinue
  & cmd.exe /c "`"$fb`" $argline >> `"$sl`" 2>&1"
  $code = $LASTEXITCODE
  $out = ((Get-Content $sl -ErrorAction SilentlyContinue) -join ' | ')
  Log ("fastboot {0} -> exit {1}: {2}" -f $argline, $code, $out)
  return $code
}
Get-Process fastboot -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1
Log '=== readback-clear-1231 start ==='
$dev = ((& $fb devices 2>$null | Out-String).Trim())
if ($dev -notmatch '^\S+\s+fastboot' -or $dev -match '\?\?\?') { Log "ABORT: no responsive fastboot device ('$dev')"; exit 2 }
foreach ($v in 'battery-voltage', 'battery-soc-ok', 'slot-retry-count:a') { Log ((& $fb getvar $v 2>&1 | Select-Object -First 1 | Out-String).Trim()) }
if ((Fb "flash boot_a `"$stock\boot.img`"") -ne 0) { exit 3 }
if ((Fb "flash vendor_boot_a `"$stock\vendor_boot.img`"") -ne 0) { exit 3 }
if ((Fb "flash recovery_a `"$ofox`"") -ne 0) { exit 3 }
if ((Fb 'set_active a') -ne 0) { exit 3 }
if ((Fb 'reboot recovery') -ne 0) { exit 3 }
$a = ''
for ($i = 0; $i -lt 40; $i++) {
  Start-Sleep -Seconds 3
  $a = ((& $adb devices 2>$null | Select-Object -Skip 1 | Where-Object { $_ -match '717d9bc1' }) -join ';')
  if ($a) { break }
}
Log "adb: '$a'"
if (-not $a) { Log 'ABORT: OrangeFox adb did not appear'; exit 4 }
Start-Sleep -Seconds 3
$id = (& $adb -s 717d9bc1 shell id 2>$null | Out-String).Trim()
Log "adb id: $id"
if ($id -notmatch 'uid=0') { Log 'ABORT: adb is not root'; exit 5 }
$size = (& $adb -s 717d9bc1 shell 'blockdev --getsz /dev/block/by-name/userdata' 2>$null | Out-String).Trim()
Log "userdata sectors: $size"
$skip = [int64]([int64]$size / 8 - 8192)
Log "skip blocks(4096): $skip"
& $adb -s 717d9bc1 shell "dd if=/dev/block/by-name/userdata bs=4096 skip=$skip count=8192 of=/tmp/ukelog.bin 2>&1; ls -l /tmp/ukelog.bin" 2>&1 | ForEach-Object { Log $_ }
$stamp = Get-Date -Format 'HHmmss'
$keep = "D:\mipad\logs\ukelog-$stamp.bin"
& $adb -s 717d9bc1 pull /tmp/ukelog.bin $keep 2>&1 | ForEach-Object { Log $_ }
Copy-Item $keep D:\mipad\logs\ukelog-latest.bin -Force
$env:PYTHONIOENCODING = 'utf-8'
python D:\mipad\tools\decode-ukelog.py D:\mipad\logs\ukelog-latest.bin -o D:\mipad\logs\ukelog-latest.log --all 2>&1 | ForEach-Object { Log $_ }
Log "kept ring dump: $keep"
Log '--- KEY LINES (last 60) ---'
Select-String -Path D:\mipad\logs\ukelog-latest.log -Pattern 'UKE PANIC|UFS ROOT FAILURE|UFSDIAG|stage=|pubPhase=|SourceStorage:|NativeUfs:|UKE USB|userdata log window|UKEP' -ErrorAction SilentlyContinue | Select-Object -Last 60 | ForEach-Object { Log $_.Line }
Log '--- marker counts ---'
foreach ($p in 'UFSDIAG:', 'UKE PANIC', 'root preparation failed', 'SourceStorage: UFS') {
  $c = (Select-String -Path D:\mipad\logs\ukelog-latest.log -Pattern ([regex]::Escape($p)) -AllMatches | ForEach-Object { $_.Matches.Count } | Measure-Object -Sum).Sum
  Log ("{0} = {1}" -f $p, $c)
}
& $adb -s 717d9bc1 reboot bootloader 2>&1 | Out-Null
for ($i = 0; $i -lt 30; $i++) {
  Start-Sleep -Seconds 2
  $dev = ((& $fb devices 2>$null | Out-String).Trim())
  if ($dev -match '^\S+\s+fastboot' -and $dev -notmatch '\?\?\?') { break }
}
Log "fastboot after recovery: '$dev'"
if ($dev -match '^\S+\s+fastboot' -and $dev -notmatch '\?\?\?') {
  [void](Fb "flash boot_a `"$r16\boot-props-avb-16k-r16.img`"")
  [void](Fb "flash vendor_boot_a `"$r16\vendor_boot_16k-r16.img`"")
  [void](Fb "flash recovery_a `"$stock\recovery.img`"")
  [void](Fb "flash misc `"$zero`"")
  [void](Fb 'set_active a')
  Log 'restored r16 boot_a + vendor_boot 16k-r16 + stock recovery_a + CLEARED misc BCB, slot a active'
} else {
  Log 'WARNING: fastboot not back after recovery; restore manually'
}
Log '=== readback-clear-1231 done ==='
