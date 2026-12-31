#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
date; uptime; pmset -g batt
echo "=== pmset settings ==="
pmset -g | grep -E 'displaysleep|sleep|lowpowermode|powernap|ttyskeepawake|hibernatemode' | head -20
echo "=== top (2 samples, CPU) ==="
top -l 2 -n 22 -o cpu -stats pid,command,cpu,mem,threads 2>/dev/null | tail -28
echo "=== ps top CPU ==="
ps -axo pid,user,%cpu,%mem,rss,etime,comm -r 2>/dev/null | head -32
echo "=== memory / swap / pressure ==="
vm_stat | head -14
sysctl vm.swapusage vm.loadavg hw.memsize 2>&1
memory_pressure -Q 2>/dev/null | tail -6
echo "=== GPU/thermal ==="
SUDO sysctl kern.unixnu_gpu_dcvs kern.unixnu_dpu9_ubwc_diag 2>&1 | head -4
echo "=== Spotlight ==="
mdutil -s / 2>&1 | head -6
mdutil -s /System/Volumes/Data 2>&1 | head -6
ps -axo pid,%cpu,%mem,comm | grep -i -E 'mds|mdworker|spotlight|corespotlight' | grep -v grep | head -12
echo "=== launchctl user/system selected ==="
launchctl list 2>/dev/null | grep -i -E 'unixnu|uke|charge|sep|siri|assistant|shortcut|spotlight|mds|photo|mediaanalysis|cloudd|bird|sharing|nearby|searchparty|location|suggest' | head -30
echo "--- system disabled ---"
SUDO launchctl print-disabled system 2>/dev/null | grep -E 'true' | head -20
echo "--- user disabled ---"
launchctl print-disabled gui/$(id -u) 2>/dev/null | grep -E 'true' | head -20
echo "=== non-Apple launch items ==="
ls -la /Library/LaunchDaemons /Library/LaunchAgents 2>/dev/null | grep -v -E '^total|^d' | grep -v -E 'com\.apple\.' | head -30
echo "--- user LaunchAgents ---"
ls -la ~/Library/LaunchAgents 2>/dev/null | head -20
echo "=== top memory processes ==="
ps -axo pid,%cpu,%mem,rss,comm -m 2>/dev/null | head -22
echo "=== Safari/WebKit current ==="
ps -axo pid,%cpu,%mem,comm | grep -E 'Safari|WebKit' | grep -v grep | head -12
echo "=== recent sleep/wake ==="
pmset -g log 2>/dev/null | grep -E 'Sleep|Wake|DarkWake' | tail -6
