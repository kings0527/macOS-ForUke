#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "--- networkQuality ---"
command -v networkQuality && timeout 40s networkQuality -s -v 2>&1 | head -40
echo "--- wifi info after test ---"
SUDO wdutil info 2>&1 | grep -i -E 'SSID|RSSI|Noise|Channel|Tx Rate|PHY Mode|MCS|Link|Status' | head -15
echo "--- top now ---"
ps -axo pid,%cpu,%mem,comm -r | head -12
echo "--- WindowServer ---"
ps -axo pid,%cpu,comm | grep WindowServer | grep -v grep
uptime
