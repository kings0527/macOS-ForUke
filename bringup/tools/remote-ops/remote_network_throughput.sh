#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "--- download 10 MB via Cloudflare ---"
curl -sL --max-time 25 -o /dev/null -w 'cloudflare code=%{http_code} speed_Bps=%{speed_download} time=%{time_total} bytes=%{size_download}\n' 'https://speed.cloudflare.com/__down?bytes=10000000' 2>&1 &
CPID=$!
sleep 4
echo "--- wifi while downloading ---"
SUDO wdutil info 2>&1 | grep -i -E 'Tx Rate|PHY Mode|MCS|Channel|RSSI' | head -8
wait $CPID
echo "--- ali mirror 10 MB ---"
curl -sL --max-time 25 -o /dev/null -w 'aliyun code=%{http_code} speed_Bps=%{speed_download} time=%{time_total} bytes=%{size_download}\n' 'https://mirrors.aliyun.com/ubuntu/ls-lR.gz' 2>&1 &
CPID=$!
sleep 4
SUDO wdutil info 2>&1 | grep -i -E 'Tx Rate|PHY Mode|MCS|Channel|RSSI' | head -8
wait $CPID
echo "--- top after ---"
ps -axo pid,%cpu,%mem,comm -r | head -10
echo "--- airportd/wifivelocityd ---"
ps -axo pid,%cpu,comm | grep -i -E 'airportd|wifivelocity|WebKit|Safari|WindowServer' | grep -v grep | head -10
uptime
