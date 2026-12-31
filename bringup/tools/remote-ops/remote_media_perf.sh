#!/bin/bash
exec 2>&1
PW=uke1234
echo "==== date/uptime/battery ===="
date
uptime
pmset -g batt
echo "==== AUDIO system_profiler ===="
system_profiler SPAudioDataType 2>&1 | head -70
echo "==== AUDIO ioreg/procs ===="
ps -axo pid,user,%cpu,comm | grep -i -E 'coreaudiod|audio|Audio' | grep -v grep | head -12
echo "$PW" | sudo -S -p '' dmesg 2>/dev/null | grep -E 'UKE AUDIO|UKE MIC|UKE ADSP|ShengAudio' | tail -25
echo "==== CAMERA ===="
system_profiler SPCameraDataType 2>&1 | head -35
ls /System/Library/Extensions 2>/dev/null | grep -i -E 'camera|CMIO|AVC|UVC|ISP' | head -10
echo "$PW" | sudo -S -p '' dmesg 2>/dev/null | grep -i -E 'camera|CSI|OV[0-9]|ISP' | tail -20
ls -d /System/Library/CoreServices/Camera\ Assistant.app 2>&1
echo "==== BATTERY ===="
echo "$PW" | sudo -S -p '' sysctl kern.unixnu_charge_limit 2>&1
echo "$PW" | sudo -S -p '' ioreg -l -w0 2>/dev/null | grep -i -E 'ShengBattery|BatteryDataStale|charge_limit|Capacity|CurrentCapacity|IsCharging' | head -20
ls /Library/LaunchDaemons 2>/dev/null | grep -i -E 'battery|unixnu|uke' | head -15
echo "==== PERF ===="
top -l 1 -n 15 -o cpu -stats pid,command,cpu,mem,threads 2>/dev/null | tail -25
vm_stat | head -15
sysctl vm.swapusage vm.loadavg hw.memsize hw.ncpu 2>&1
ps -axo pid,%cpu,%mem,comm -r 2>/dev/null | head -15
echo "==== SPOTLIGHT ===="
mdutil -s / 2>&1 | head -8
echo "==== userland/launchd ===="
launchctl list | grep -i -E 'unixnu|uke|wifi|ssh|audio|battery' | head -20
ls /usr/local/bin 2>/dev/null | head -20
