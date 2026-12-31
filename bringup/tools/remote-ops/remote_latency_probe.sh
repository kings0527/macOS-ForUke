#!/bin/bash
exec 2>&1
PW=uke1234
echo "==== uptime/load ===="
date; uptime
echo "==== top ===="
top -l 1 -n 12 -o cpu -stats pid,command,cpu,mem,threads 2>/dev/null | tail -18
echo "==== unixnu/gpu sysctls ===="
sysctl -a 2>/dev/null | grep -i -E 'unixnu|WS_TIMEOUT|windowserver|fence' | head -50
echo "==== WindowServer timeout logs (last 20m) ===="
log show --last 20m --style compact --predicate 'process == "WindowServer"' 2>/dev/null | grep -i -E 'timed out|timeout|fence|sync|stall|error|warning' | tail -40
echo "==== all-process timeout logs (last 10m, filtered) ===="
log show --last 10m --style compact --predicate 'eventMessage CONTAINS[c] "timed out" OR eventMessage CONTAINS[c] "timeout"' 2>/dev/null | grep -i -E 'windowserver|setting|skywalk|skyLight|coreanimation|metal|iou|gpu|fence|tcc|sandbox' | tail -40
echo "==== processes ===="
ps -axo pid,%cpu,%mem,comm -r 2>/dev/null | head -15
echo "==== settings/extension processes ===="
ps -axo pid,%cpu,comm | grep -i -E 'System Settings|Settings|ExtensionKit|WindowServer|Dock|Sky|CoreAnimation|Wallpaper|bluetoothd|coreaudiod' | grep -v grep | head -20
echo "==== memory ===="
vm_stat | head -12
sysctl vm.swapusage 2>&1
echo "==== launchd unixnu ===="
launchctl list | grep -i -E 'unixnu|ssh|wifi' | head -20
