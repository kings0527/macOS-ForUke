# Long passive monitor after rebooting into the macOS attempt (vendor_boot_auto.img, timeout=0 xnu).
# Logs: when the tablet is in fastboot / adb / any USB PnP device (incl. Apple VID 05AC or serial ports).
# Never flashes or reboots anything.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\boot-watch.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
Log 'boot-watch started (passive; no flashing)'
$start = Get-Date
$deadline = $start.AddMinutes(60)
$baseUsb = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'USB\*' -or $_.InstanceId -like 'ACPI\*' } | ForEach-Object { $_.InstanceId })
$seen = @{}
$lastState = ''
while ((Get-Date) -lt $deadline) {
    $f = (& $fb devices 2>$null | Out-String).Trim()
    $a = (@(adb devices 2>$null | Select-Object -Skip 1 | Where-Object { $_ -notmatch 'PME110|OP61C1L1' }) -join ';')
    $state = if ($f) { 'FASTBOOT' } elseif ($a) { 'ADB:' + $a } else { 'away' }
    if ($state -ne $lastState) { Log ("[{0:0}s] state -> {1}" -f ((Get-Date) - $start).TotalSeconds, $state); $lastState = $state }
    $usb = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'USB\*' -and $_.InstanceId -notin $baseUsb })
    foreach ($d in $usb) { if (-not $seen.ContainsKey($d.InstanceId)) { $seen[$d.InstanceId] = $true; Log ("NEW USB: {0} | {1} | {2}" -f $d.Status, $d.FriendlyName, $d.InstanceId) } }
    if ($state -eq 'FASTBOOT') { Log 'fastboot returned -> macOS attempt ended/failed; stop monitor'; break }
    Start-Sleep -Seconds 3
}
Log 'boot-watch finished'
