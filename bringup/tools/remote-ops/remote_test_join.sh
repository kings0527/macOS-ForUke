#!/bin/bash
exec 2>&1
PW=uke1234
echo "==== keychain state now ===="
security show-keychain-info /Users/uke/Library/Keychains/login.keychain-db 2>&1
echo "==== current IP ===="
ifconfig en0 2>&1 | grep 'inet ' | head -2
echo "==== try networksetup join (uses saved keychain password) ===="
timeout 15 bash -c 'echo "$1" | sudo -S -p "" /usr/sbin/networksetup -setairportnetwork en0 iHangZhou' -- "$PW" 2>&1
echo "join_rc=$?"
sleep 3
ifconfig en0 2>&1 | grep 'inet ' | head -2
