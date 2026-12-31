#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
date; uptime; pmset -g batt
echo "=== en0 ==="
ifconfig en0 2>&1 | head -12
echo "=== default route ==="
route -n get default 2>&1 | head -8
GW=$(route -n get default 2>/dev/null | awk '/gateway:/{print $2}')
echo "gateway=$GW"
echo "=== ping gateway / 223.5.5.5 / 1.1.1.1 ==="
if [ -n "$GW" ]; then ping -c 5 -W 2000 "$GW" 2>&1 | tail -3; fi
ping -c 5 -W 2000 223.5.5.5 2>&1 | tail -3
ping -c 5 -W 2000 1.1.1.1 2>&1 | tail -3
echo "=== DNS ==="
scutil --dns 2>/dev/null | grep -E 'nameserver|resolver' | head -8
echo "=== curl timings (baidu / apple) ==="
curl -s -o /dev/null --max-time 12 -w 'baidu code=%{http_code} dns=%{time_namelookup} conn=%{time_connect} tls=%{time_appconnect} total=%{time_total} speed=%{speed_download}\n' https://www.baidu.com/ 2>&1
curl -s -o /dev/null --max-time 12 -w 'apple code=%{http_code} dns=%{time_namelookup} conn=%{time_connect} tls=%{time_appconnect} total=%{time_total} speed=%{speed_download}\n' https://www.apple.com/ 2>&1
echo "=== netstat en0 ==="
netstat -i 2>/dev/null | grep -E 'Name|en0' | head -4
echo "=== wifi status ==="
SUDO wdutil info 2>&1 | grep -i -E 'SSID|BSSID|RSSI|Noise|Channel|Tx Rate|PHY Mode|MCS|Power|Security|IPv4|Link|Status|Network' | head -25
echo "=== airport ==="
/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport -I 2>&1 | head -20
echo "=== top / WindowServer ==="
ps -axo pid,%cpu,%mem,comm -r | head -10
ps -axo pid,%cpu,comm | grep WindowServer | grep -v grep
echo "=== active network-heavy processes ==="
ps -axo pid,%cpu,comm | grep -i -E 'VTDecoder|WebKit|Safari|softwareupdate|cloudd|bird|mds|corespotlight|nsurlsession|networkd|WiFi|awdl|wifip2p' | grep -v grep | head -15
