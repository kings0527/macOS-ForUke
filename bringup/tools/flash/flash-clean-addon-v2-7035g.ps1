# Flash the verified clean 8+128GB first-boot set:
#   boot_a        <- build/images-clean/..\images-16k\boot-props-avb-16k-r16.img      (upstream 12-30 unified 16K UEFI + AVB props footer)
#   vendor_boot_a <- build/images-clean/vendor_boot-clean-addon-7035g.img (clean payload, timeout=0, args + data-reset=1 data-fua=1, 80 GiB seed)
#   recovery_a    <- stock recovery
#   misc          <- zeros (no BCB), set_active a, reboot
# Keeps the verified userdata-root.img (vroot digests match the clean payload exactly).
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\logs\flash-clean-addon-v2-7035g.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$d = 'D:\mipad\build\images-clean'
$stock = 'D:\uke-rom\rom\uke_images_OS3.0.306.0.WOZCNXM_16.0\images'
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
Log '=== flash-clean-initial start ==='
$dev = ((& $fb devices 2>$null | Out-String).Trim())
if ($dev -notmatch '^\S+\s+fastboot' -or $dev -match '\?\?\?') { Log "ABORT: no responsive fastboot device ('$dev')"; exit 2 }
$bat = ((& $fb getvar battery-voltage 2>&1 | Select-Object -First 1 | Out-String).Trim())
$soc = ((& $fb getvar battery-soc-ok 2>&1 | Select-Object -First 1 | Out-String).Trim())
$retry = ((& $fb getvar slot-retry-count:a 2>&1 | Select-Object -First 1 | Out-String).Trim())
$cur = ((& $fb getvar current-slot 2>&1 | Select-Object -First 1 | Out-String).Trim())
Log $bat; Log $soc; Log $retry; Log $cur
if ($soc -notmatch 'yes') { Log 'ABORT: battery-soc-ok is not yes; charge before flashing'; exit 4 }
if ($bat -match '(\d+)\s*$' -and [int]$Matches[1] -lt 3600) { Log 'ABORT: battery voltage < 3600 mV; charge before flashing'; exit 4 }
foreach ($f in "$d\..\images-16k\boot-props-avb-16k-r16.img", "$d\vendor_boot-clean-addon-7035g.img") {
  $h = (Get-FileHash -Algorithm SHA256 $f).Hash.ToLower()
  Log ("image {0} {1} bytes sha256 {2}" -f (Split-Path $f -Leaf), (Get-Item $f).Length, $h)
}
if ((Fb "flash boot_a `"$d\..\images-16k\boot-props-avb-16k-r16.img`"") -ne 0) { exit 3 }
if ((Fb "flash vendor_boot_a `"$d\vendor_boot-clean-addon-7035g.img`"") -ne 0) { exit 3 }
if ((Fb "flash recovery_a `"$stock\recovery.img`"") -ne 0) { exit 3 }
if ((Fb "flash misc `"$zero`"") -ne 0) { exit 3 }
if ((Fb 'set_active a') -ne 0) { exit 3 }
[void](Fb 'reboot')
Log '=== flash-clean-initial done: clean kernel + seed + old addon with OLD r16 UEFI + clean kernel + seed + GPU addon V2 NativeMetal 7035cd1 ==='









