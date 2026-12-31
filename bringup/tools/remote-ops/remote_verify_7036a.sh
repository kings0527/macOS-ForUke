#!/bin/bash
# Verify 7036a (upstream latest kernel + 7035m payload + acm=3 sep=3) on the tablet.
# Run as root on board: echo uke1234 | sudo -S -p '' bash /tmp/remote_verify_7036a.sh
# (or run as uke and the script will use sudo -S for privileged reads).
exec 2>&1
PW=uke1234
SUDO() { echo "$PW" | sudo -S -p '' "$@"; }
echo "===== identity / uptime ====="
date; uptime
uname -a
sysctl -n kern.version 2>&1 | head -3
sysctl -n kern.osproductversion 2>&1
echo
echo "===== args actually in use (best-effort via klog strings) ====="
SUDO dmesg 2>/dev/null | grep -E 'acm=|sep=|uke-sensors|gpu-bundle-system|Auto-Join|auto-join|event 55' | tail -20
echo
echo "===== AUDIO ====="
system_profiler SPAudioDataType 2>&1 | head -55
ls -la "/Library/Audio/Plug-Ins/HAL" 2>&1
SUDO ioreg -c ShengAudioUserClient -r 2>/dev/null | head -8
SUDO dmesg 2>/dev/null | grep -E 'UKE AUDIO|UKE MIC|WCD939|ShengAudio|fs19xx|TDM|APR|ADSP' | tail -25
echo
echo "===== ADSP / BATTERY / CHARGE LIMIT ====="
SUDO dmesg 2>/dev/null | grep -E 'UKE ADSP|UKE SSR|UKE BATTERY|UKE SLEEP|ShengAudio' | tail -30
SUDO ioreg -l -w0 -c IOPMPowerSource 2>/dev/null | grep -E 'BatteryDataStale|ErrorCondition|CurrentCapacity|IsCharging|ExternalConnected|CycleCount|DesignCapacity|MaxCapacity' | head -16
SUDO ioreg -l -w0 -rc ShengBattery 2>/dev/null | grep -E 'BatteryDataStale|ChargeLimitPct|SmartChgRaw|ErrorCondition|CommunicationError' | head -10
sysctl kern.unixnu_charge_limit 2>&1
pmset -g batt
ls -la /Library/LaunchDaemons/org.unixnu.charge-limit.plist /Library/Preferences/org.unixnu.charge-limit.plist /usr/local/sbin/uke-charge-limit.sh 2>&1
SUDO tail -n 8 /Users/Shared/uke-charge-limit.log 2>&1
echo
echo "===== WIFI / AUTO-JOIN ====="
ifconfig en0 2>&1 | grep -E 'inet |status|media' | head -5
networksetup -getairportnetwork en0 2>&1
ps -axo pid,user,args | grep -i wpa_supplicant | grep -v grep | head -3
SUDO log show --last 8m --style compact --predicate 'process == "airportd" OR process == "unixnu-wpa_supplicant"' 2>/dev/null | grep -i -E 'auto.?join|event 55|assoc|join|iHangZhou|succeed|fail|auth' | tail -25
echo
echo "===== TOUCH / WINDOWSERVER ====="
echo -n "WindowServer invalid-event lines last 5m: "
SUDO log show --last 5m --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "Invalid event type"' 2>/dev/null | grep -c 'Invalid event type'
echo -n "WindowServer fence/timeout lines last 10m: "
SUDO log show --last 10m --style compact --predicate 'process == "WindowServer"' 2>/dev/null | grep -c -E 'timed out fence|synchronize timed out'
SUDO dmesg 2>/dev/null | grep -i -E 'touch|NT36532|NVT|HID' | tail -15
echo
echo "===== BLUETOOTH / SSH / LAUNCHD ====="
system_profiler SPBluetoothDataType 2>&1 | grep -E 'Address:|State:|Firmware Version|Transport|Chipset' | head -8
launchctl list 2>/dev/null | grep -i -E 'unixnu|com.uke|charge' | head -25
ps -axo pid,comm | grep -E 'locationd|coreaudiod|WindowServer|bluetoothd' | grep -v grep
echo
echo "===== SEP / AUTH ====="
ls -la /usr/local/bin/uke-sep-tool /Library/LaunchDaemons/com.uke.sep-sync.plist 2>&1
SUDO /usr/local/bin/uke-sep-tool status 2>&1 | head -20
SUDO launchctl print system/com.uke.sep-sync 2>&1 | head -8
SUDO tail -n 10 /var/log/uke_sep_sync.log 2>&1
dscl . -read /Users/uke AuthenticationAuthority 2>&1 | tail -2
echo
echo "===== PERF SNAPSHOT ====="
sysctl vm.loadavg vm.swapusage hw.memsize 2>&1
SUDO sysctl kern.unixnu_gpu_dcvs 2>&1 | head -2
top -l 1 -n 10 -o cpu -stats pid,command,cpu,mem,threads 2>/dev/null | tail -16
