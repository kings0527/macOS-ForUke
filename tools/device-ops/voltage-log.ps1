# Passive battery-voltage logger: whenever the tablet is in fastboot (e.g. briefly swapped
# back to the PC cable from the wall charger), log battery-voltage / battery-soc-ok every
# 5 s while it stays, and a single line when it leaves. Never flashes or reboots anything.
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\voltage.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8 }
Log 'voltage logger started'
$end = (Get-Date).AddHours(12)
$present = $false
while ((Get-Date) -lt $end) {
    $f = (& $fb devices 2>$null | Out-String).Trim()
    if ($f) {
        $v = (& $fb getvar battery-voltage 2>&1 | Out-String)
        $s = (& $fb getvar battery-soc-ok 2>&1 | Out-String)
        $vv = (($v -split "`n" | Where-Object { $_ -match 'battery-voltage:' } | Select-Object -First 1) -replace '^.*battery-voltage:\s*', '').Trim()
        $ss = (($s -split "`n" | Where-Object { $_ -match 'battery-soc-ok:' } | Select-Object -First 1) -replace '^.*battery-soc-ok:\s*', '').Trim()
        if (-not $present) { Log "device present $($f -replace "`n",' ')" ; $present = $true }
        Log "voltage=$vv mV soc-ok=$ss"
        Start-Sleep -Seconds 5
    } else {
        if ($present) { Log 'device left fastboot'; $present = $false }
        Start-Sleep -Seconds 2
    }
}
