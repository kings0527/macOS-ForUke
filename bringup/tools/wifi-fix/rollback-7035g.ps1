# Roll back to the verified 7035g vendor_boot (Wi-Fi candidate removed).
# Only vendor_boot_a is written; boot_a / userdata (root + Data/auto-login) are untouched.
$ErrorActionPreference = 'Stop'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$img = 'D:\mipad\build\images-clean\vendor_boot-clean-addon-7035g.img'
$log = Join-Path $PSScriptRoot 'rollback-7035g.log'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
function Fb($argline) {
  $tmp = Join-Path $PSScriptRoot 'fb.step'
  Remove-Item $tmp -ErrorAction SilentlyContinue
  & cmd.exe /c "`"$fb`" $argline > `"$tmp`" 2>&1"
  $code = $LASTEXITCODE
  $out = ((Get-Content $tmp -ErrorAction SilentlyContinue) -join ' | ')
  Log ("fastboot {0} -> exit {1}: {2}" -f $argline, $code, $out)
  return $code
}
if (-not (Test-Path $img)) { throw "missing rollback image $img" }
Log '=== rollback-7035g start ==='
$sha = (Get-FileHash -Algorithm SHA256 $img).Hash.ToLower()
Log ("image vendor_boot-clean-addon-7035g.img {0} bytes sha256 {1}" -f (Get-Item $img).Length, $sha)
if ($sha -ne '1872606e607fa9fd788ab640a974e38eacd43dfbb34b77430f59d20cef30eafc') { throw '7035g rollback image hash changed; refusing to flash' }
$dev = ((& $fb devices 2>$null | Out-String).Trim())
if ($dev -notmatch '^\S+\s+fastboot' -or $dev -match '\?\?\?') { throw "no responsive fastboot device ('$dev')" }
if ((Fb "flash vendor_boot_a `"$img`"") -ne 0) { throw 'flash vendor_boot_a failed' }
if ((Fb 'set_active a') -ne 0) { throw 'set_active a failed' }
[void](Fb 'reboot')
Log '=== rollback-7035g done ==='
