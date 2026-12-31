#!/bin/bash
exec 2>&1
echo "--- before ---"
ps -axo pid,%cpu,%mem,comm -r | head -8
killall Safari 2>/dev/null
killall 'com.apple.WebKit.WebContent' 2>/dev/null
killall 'com.apple.WebKit.GPU' 2>/dev/null
killall 'com.apple.WebKit.Networking' 2>/dev/null
sleep 3
echo "--- after killing Safari/WebKit ---"
ps -axo pid,%cpu,%mem,comm -r | head -12
echo "--- WindowServer / load ---"
ps -axo pid,%cpu,comm | grep WindowServer | grep -v grep
uptime
pmset -g batt
