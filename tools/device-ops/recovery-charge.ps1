# Charging helper: when the tablet shows up in fastboot, boot the STOCK Android recovery (no flashing)
# and keep reading the battery from it whenever it is on this PC. Stock recovery has the official
# battery/charger driver and stays alive at 1%, so it can charge without the low-battery boot loop.
# While it is on the wall charger, adb is not available; readings resume when the cable is moved back.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\recovery-charge.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$adb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\adb.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
function Batt {
    $b = (& $adb shell 'cat /sys/class/power_supply/battery/uevent' 2>&1 | Out-String)
    $u = (& $adb shell 'cat /sys/class/power_supply/usb/uevent' 2>&1 | Out-String)
    $get = { param($txt, $k) ((($txt -split "`n") | Where-Object { $_ -match "$k=" } | Select-Object -First 1) -replace '^.*?=', '').Trim() }
    $cap = & $get $b 'CAPACITY'; $st = & $get $b 'STATUS'; $v = & $get $b 'VOLTAGE_NOW'; $c = & $get $b 'CURRENT_NOW'; $t = & $get $b 'TEMP'
    $uv = & $get $u 'VOLTAGE_NOW'; $uc = & $get $u 'CURRENT_NOW'
    "batt cap=$cap% status=$st v=$([int]$v/1000)mV cur=$([int]$c/1000)mA temp=$([int]$t/10)C | usb v=$([int]$uv/1000)mV cur=$([int]$uc/1000)mA"
}
Log 'recovery-charge watcher started (waits for fastboot; boots stock recovery; logs battery)'
$end = (Get-Date).AddHours(12)
$sawFastboot = $false
$lastAdb = $false
while ((Get-Date) -lt $end) {
    $f = (& $fb devices 2>$null | Out-String).Trim()
    if ($f) {
        $sawFastboot = $true
        Log "fastboot: $($f -replace "`n",' ')"
        foreach ($v in 'battery-voltage', 'battery-soc-ok') {
            $o = & $fb getvar $v 2>&1 | Out-String
            Log ("{0}: {1}" -f $v, (($o -split "`n" | Where-Object { $_ -match "^${v}:" } | Select-Object -First 1) -replace '^[a-z-]+:\s*', '').Trim())
        }
        Log 'booting STOCK recovery (fastboot reboot recovery; no flash)'
        & $fb reboot recovery 2>&1 | ForEach-Object { Log "reboot recovery: $_" }
        Start-Sleep -Seconds 3
        continue
    }
    $a = (& $adb devices 2>$null | Select-Object -Skip 1 | Out-String).Trim()
    if ($a -match '\brecovery\b') {
        if (-not $lastAdb) { Log "stock recovery adb online: $($a -replace "`n",' ')"; $lastAdb = $true }
        try { Log (Batt) } catch { Log "battery read failed: $_" }
        Start-Sleep -Seconds 15
    } else {
        if ($lastAdb) { Log 'recovery adb gone (cable moved or rebooted)'; $lastAdb = $false }
        Start-Sleep -Seconds 2
    }
}
Log 'recovery-charge watcher timed out'
