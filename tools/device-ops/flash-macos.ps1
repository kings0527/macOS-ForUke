# Flash the macOS 27.3 (uke) images to the Xiaomi Pad 7.
#   boot_a         <- boot.img            (UEFI firmware volume + device tree)
#   vendor_boot_a  <- vendor_boot_a.img   (stock vendor_boot repacked with payload.img as vendor ramdisk)
#   userdata       <- userdata-root.img   (SHNGROOT v2: OS/SystemOS/App windows + signed vroot tables)
# The device must be in Android/adb (USB debugging on) or already in fastboot.
# Never runs `oem lock`; stock backups stay in D:\uke-dump\stock.
param(
  [string]$Boot = 'D:\mipad\build\images\boot.img',
  [string]$VendorBoot = 'D:\mipad\build\images\vendor_boot_a.img',
  [string]$Userdata = 'D:\mipad\build\userdata\userdata-root.img',
  [switch]$SkipUserdata
)
$ErrorActionPreference = 'Stop'
$log = 'D:\mipad\flash-macos.log'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Add-Content -Path $log -Value $line; Write-Host $line }
Log "=== flash-macos start ==="
foreach ($f in @($Boot, $VendorBoot) + $(if (-not $SkipUserdata) { $Userdata })) {
  if (-not (Test-Path $f)) { throw "missing image: $f" }
  $fi = Get-Item $f
  Log ("image {0}: {1} bytes" -f $fi.Name, $fi.Length)
}
$fb = (Get-Command fastboot -ErrorAction SilentlyContinue).Source
$ad = (Get-Command adb -ErrorAction SilentlyContinue).Source
Log "adb=$ad fastboot=$fb"
$devs = & $fb devices 2>&1
if (-not ($devs -match '\tfastboot')) {
  Log 'not in fastboot; asking Android to reboot into the bootloader'
  & $ad reboot bootloader 2>&1 | ForEach-Object { Log "adb: $_" }
  for ($i = 0; $i -lt 40; $i++) { Start-Sleep -Seconds 3; $devs = & $fb devices 2>&1; if ($devs -match '\tfastboot') { break } }
}
if (-not ($devs -match '\tfastboot')) { throw 'device did not appear in fastboot' }
Log "fastboot devices: $($devs -join ' | ')"
Log '--- getvar'
& $fb getvar current-slot 2>&1 | ForEach-Object { Log $_ }
& $fb getvar partition-size:userdata 2>&1 | ForEach-Object { Log $_ }
Log '--- set_active a'
& $fb set_active a 2>&1 | ForEach-Object { Log $_ }
Log '--- flash boot_a'
& $fb flash boot_a $Boot 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { throw 'flash boot_a failed' }
Log '--- flash vendor_boot_a'
& $fb flash vendor_boot_a $VendorBoot 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { throw 'flash vendor_boot_a failed' }
if (-not $SkipUserdata) {
  Log '--- flash userdata (17.6 GB raw, sparse -S 256M)'
  & $fb -S 256M flash userdata $Userdata 2>&1 | ForEach-Object { Log $_ }
  if ($LASTEXITCODE -ne 0) { throw 'flash userdata failed' }
}
Log '--- reboot'
& $fb reboot 2>&1 | ForEach-Object { Log $_ }
Log '=== flash-macos done: images flashed, device rebooting ==='
