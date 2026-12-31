<#
.SYNOPSIS
Flash a Xiaomi Pad 7 (uke) UniXNU macOS 27.3 candidate vendor_boot with fastboot.

.DESCRIPTION
Portable version of the 2026-12-31 flash scripts. It only changes vendor_boot_a
unless -Boot is passed (which also flashes boot_a = r16 UEFI + AVB props).
The tablet must already be in fastboot and on a wall charger.

Assumptions:
  * release images were downloaded into <repo>/release/ (override with -ImagesDir)
  * `fastboot` (Android platform-tools) is in PATH
  * the tablet already has the 87 GiB Data seed / userdata-root from the earlier
    bring-up. This script never touches userdata.

.EXAMPLE
pwsh -File bringup/tools/flash/flash-candidate.ps1 -Tag 7035n

.EXAMPLE
# first-time full flash on a second tablet (data partition must already be set up)
pwsh -File bringup/tools/flash/flash-candidate.ps1 -Tag 7035n -Boot
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('7035g', '7035k', '7035l', '7035m', '7035n')]
    [string]$Tag,

    [string]$ImagesDir = (Join-Path $PSScriptRoot '..\..\..\release'),

    # Also flash boot_a with the r16 UEFI + AVB props image.
    [switch]$Boot,

    # Optional: stock recovery.img for recovery_a (usually not needed when switching vendor_boot).
    [string]$RecoveryImage = '',

    # Optional: 4 MiB zero image for misc (clears any bootloader BCB). Not needed for normal switching.
    [string]$MiscZeroImage = '',

    [switch]$NoReboot,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'

# SHA-256 of the release assets. Keep in sync with release SHA256SUMS.txt.
$Expected = @{
    'boot-props-avb-16k-r16.img'          = 'b22ebef941bba2688d54f000d2b44aacf40dd60bf273399c545ee8e141299485'
    'vendor_boot-clean-addon-7035g.img'   = '1872606e607fa9fd788ab640a974e38eacd43dfbb34b77430f59d20cef30eafc'
    'vendor_boot-clean-addon-7035k.img'   = 'c394617e2013635f64115f0038583ae82b47ebb46c2d3da3812e07ecf1282265'
    'vendor_boot-clean-addon-7035l.img'   = '592db85678211d52e7a8f076e73ab55cbcd6914a883533246b2a15b0b553d09c'
    'vendor_boot-clean-addon-7035m.img'   = 'dc6f8e43f5f6ab41b14e792a31aa9d44ba6614676eef3d2a65b660cec4b52a56'
    'vendor_boot-clean-addon-7035n.img'   = '685d102be519633ede677c2e82bc6701931397b5fb9c8ee9ca1c5ff482188666'
}

function Fail([string]$msg) {
    Write-Host "ABORT: $msg" -ForegroundColor Red
    exit 1
}

$fastboot = (Get-Command fastboot -ErrorAction SilentlyContinue | Select-Object -First 1).Source
if (-not $fastboot) { Fail 'fastboot not found in PATH (install Android platform-tools and add it to PATH)' }

$vendor = Join-Path $ImagesDir "vendor_boot-clean-addon-$Tag.img"
$boot = Join-Path $ImagesDir 'boot-props-avb-16k-r16.img'

$toVerify = @($vendor)
if ($Boot) { $toVerify += $boot }
foreach ($f in $toVerify) {
    if (-not (Test-Path $f)) { Fail "missing image: $f" }
    $name = Split-Path $f -Leaf
    $hash = (Get-FileHash -Algorithm SHA256 $f).Hash.ToLowerInvariant()
    if ($Expected.ContainsKey($name) -and $hash -ne $Expected[$name]) {
        if (-not $Force) { Fail "sha256 mismatch for $name`n  expected $($Expected[$name])`n  actual   $hash`n(re-run with -Force only if you know the file is intentional)" }
        Write-Host "WARNING: sha256 mismatch for $name ignored because -Force was passed" -ForegroundColor Yellow
    }
    Write-Host "image $name  $((Get-Item $f).Length) bytes  sha256 $hash"
}

# --- device / battery pre-flight ---
$devices = (& $fastboot devices 2>&1 | Out-String).Trim()
if ($devices -notmatch '^\S+\s+fastboot') { Fail "no fastboot device`n$devices" }
Write-Host "fastboot device: $($devices -split "`n" | Select-Object -First 1)"

$soc = (& $fastboot getvar battery-soc-ok 2>&1 | Out-String)
$volt = (& $fastboot getvar battery-voltage 2>&1 | Out-String)
Write-Host (($soc.Trim() -split "`n" | Select-Object -First 1))
Write-Host (($volt.Trim() -split "`n" | Select-Object -First 1))
if ($soc -notmatch 'battery-soc-ok:\s*yes') { Fail 'battery-soc-ok is not yes. Wall-charge the tablet before flashing (low-battery fastboot drains instead of charging).' }
if ($volt -match 'battery-voltage:\s*(\d+)') {
    $mv = [int]$Matches[1]
    if ($mv -lt 3600) { Fail "battery voltage ${mv} mV < 3600 mV. Wall-charge before flashing." }
} else {
    Fail "could not parse battery-voltage`n$volt"
}

# --- flash ---
function Flash([string]$partition, [string]$file) {
    Write-Host "flashing $partition <- $(Split-Path $file -Leaf)"
    & $fastboot flash $partition $file
    if ($LASTEXITCODE -ne 0) { Fail "fastboot flash $partition failed (exit $LASTEXITCODE)" }
}

if ($Boot) { Flash 'boot_a' $boot }
Flash 'vendor_boot_a' $vendor

if ($RecoveryImage) {
    if (-not (Test-Path $RecoveryImage)) { Fail "missing recovery image: $RecoveryImage" }
    Flash 'recovery_a' $RecoveryImage
}
if ($MiscZeroImage) {
    if (-not (Test-Path $MiscZeroImage)) { Fail "missing misc image: $MiscZeroImage" }
    Flash 'misc' $MiscZeroImage
}
& $fastboot set_active a
if ($LASTEXITCODE -ne 0) { Fail 'fastboot set_active a failed' }

if ($NoReboot) {
    Write-Host 'flashed; -NoReboot set, tablet stays in fastboot'
} else {
    & $fastboot reboot
    Write-Host "flashed $Tag and rebooted. Boot takes ~3.5-5 minutes; expect one automatic login."
}
Write-Host 'Do NOT run `fastboot oem lock` on this device.'
