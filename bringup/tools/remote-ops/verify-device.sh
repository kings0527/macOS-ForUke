#!/bin/bash
# Read-only verification after flashing a candidate (expected: 7035n).
# Run ON the tablet as root, e.g.:
#   scp -i <key> verify-device.sh uke@<ip>:/tmp/
#   ssh -i <key> uke@<ip> 'echo <password> | sudo -S -p "" bash /tmp/verify-device.sh'
# No password is stored in this script.
exec 2>&1
echo "===== date / uptime / battery ====="
date; uptime; pmset -g batt
echo
echo "===== AUDIO: CoreAudio devices (expect ShengAudio / Speaker / Microphone) ====="
system_profiler SPAudioDataType 2>&1 | head -70
echo "-- coreaudiod / HAL files --"
ps -axo pid,user,%cpu,comm | grep -i coreaudiod | grep -v grep
ls -la "/Library/Audio/Plug-Ins/HAL" 2>&1 | head -12
echo "-- kernel audio / ADSP (dmesg) --"
dmesg 2>/dev/null | grep -E 'UKE AUDIO|UKE MIC|UKE ADSP|UKE SSR|WCD939|ShengAudio|fs19xx' | tail -30
echo
echo "===== BATTERY: kernel + ADSP freshness + charge limit ====="
sysctl kern.unixnu_charge_limit 2>&1
ioreg -l -w0 -c IOPMPowerSource 2>/dev/null | grep -E 'BatteryDataStale|ErrorCondition|CurrentCapacity|IsCharging|ExternalConnected|CycleCount|DesignCapacity|MaxCapacity' | head -20
ioreg -l -w0 -rc ShengBattery 2>/dev/null | grep -E 'BatteryDataStale|ChargeLimitPct|SmartChgRaw|ErrorCondition|CommunicationError' | head -12
echo "-- charge-limit daemon --"
ls -la /Library/LaunchDaemons/org.unixnu.charge-limit.plist /Library/Preferences/org.unixnu.charge-limit.plist /usr/local/sbin/uke-charge-limit.sh 2>&1
launchctl list 2>/dev/null | grep -i 'charge-limit'
tail -n 8 /Users/Shared/uke-charge-limit.log 2>&1
echo "-- location services process/state --"
ps -axo pid,comm | grep locationd | grep -v grep
echo
echo "===== TOUCH / INPUT: WindowServer invalid digitizer events ====="
echo "(have the user click a Settings toggle first for a live sample; count is for the last 5 minutes)"
log show --last 5m --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "Invalid event type"' 2>/dev/null | tail -n 5
echo -n "invalid-event lines in last 5m: "
log show --last 5m --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "Invalid event type"' 2>/dev/null | grep -c 'Invalid event type'
echo "-- WindowServer fence/timeout errors in last 10m --"
log show --last 10m --style compact --predicate 'process == "WindowServer"' 2>/dev/null | grep -c -E 'timed out fence|synchronize timed out'
echo
echo "===== BLUETOOTH ====="
system_profiler SPBluetoothDataType 2>&1 | grep -E 'Address:|State:|Firmware Version|Transport|Chipset' | head -8
echo
echo "===== WIFI ====="
ifconfig en0 2>&1 | grep -E 'inet |status|media' | head -6
ps -axo pid,user,args | grep -i wpa_supplicant | grep -v grep | head -3
echo
echo "===== unixnu launchd jobs ====="
launchctl list 2>/dev/null | grep -i -E 'unixnu|com.uke.charge' | head -20
echo
echo "===== perf snapshot ====="
sysctl vm.loadavg vm.swapusage hw.memsize 2>&1
sysctl kern.unixnu_gpu_dcvs kern.unixnu_dpu9_ubwc_diag 2>&1 | head -4
top -l 1 -n 8 -o cpu -stats pid,command,cpu,mem,threads 2>/dev/null | tail -14
