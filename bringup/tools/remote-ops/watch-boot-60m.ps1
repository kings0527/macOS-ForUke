# Passive watcher after the clean-BCB r16 boot at 09:54:44. Logs state transitions (fastboot / adb / away)
# every 3 s for up to 14 minutes and exits when fastboot comes back (the known r16 7-panic-cycle signature).
$ErrorActionPreference = 'Continue'
$log = 'D:\mipad\logs\booting-clean.log'
$fb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
$adb = 'C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\adb.exe'
function Log($m) { $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -Path $log -Value $line -Encoding utf8; Write-Host $line }
$start = Get-Date
$deadline = $start.AddMinutes(60)
$last = ''
Log 'watch-boot-60m started'
while ((Get-Date) -lt $deadline) {
    $f = ((& $fb devices 2>$null | Out-String).Trim())
    $a = ((& $adb devices 2>$null | Select-Object -Skip 1 | Where-Object { $_ -match '717d9bc1' }) -join ';')
    $state = if ($f) { 'FASTBOOT' } elseif ($a) { 'ADB:' + $a } else { 'away' }
    $el = [int]((Get-Date) - $start).TotalSeconds
    if ($state -ne $last) {
        Log ("[{0}s] state -> {1}" -f $el, $state)
        $last = $state
        if ($state -eq 'FASTBOOT') {
            foreach ($v in 'battery-voltage', 'slot-retry-count:a', 'slot-unbootable:a', 'slot-successful:a') {
                $r = ((& $fb getvar $v 2>&1 | Select-Object -First 1 | Out-String).Trim())
                Log ("  {0}" -f $r)
            }
            Log 'watch-boot-60m: FASTBOOT returned; done'
            break
        }
    }
    Start-Sleep -Seconds 3
}
Log ("watch-boot-60m finished at {0}s last={1}" -f [int]((Get-Date) - $start).TotalSeconds, $last)


