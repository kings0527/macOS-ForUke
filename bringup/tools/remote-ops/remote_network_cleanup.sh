#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
bash /tmp/install_heatguard.sh >/tmp/heatguard2.log 2>&1
sleep 3
echo "--- top ---"
ps -axo pid,%cpu,%mem,comm -r | head -14
echo "--- wdutil ---"
SUDO wdutil info 2>&1 | grep -i -E 'SSID|RSSI|Tx Rate|PHY Mode|MCS|Channel' | head -8
echo "--- curl timings ---"
curl -s -o /dev/null --max-time 10 -w 'baidu total=%{time_total} dns=%{time_namelookup}\n' https://www.baidu.com/ 2>&1
uptime; pmset -g batt
