#!/bin/bash
exec 2>&1
PW=uke1234
echo "==== Bluetooth ===="
system_profiler SPBluetoothDataType 2>&1 | head -40
echo "==== BT kernel log ===="
echo "$PW" | sudo -S -p '' dmesg 2>/dev/null | grep -i -E 'bluetooth|qbt_|BlueTool' | tail -25
echo "==== keychain status ===="
security list-keychains 2>&1
security default-keychain 2>&1
security show-keychain-info ~/Library/Keychains/login.keychain-db 2>&1
ls -la ~/Library/Keychains 2>&1 | head -10
echo "==== networks ===="
networksetup -listpreferredwirelessnetworks en0 2>&1 | head -15
networksetup -getairportpower en0 2>&1
networksetup -getairportnetwork en0 2>&1
echo "==== wifi procs ===="
ps -axo pid,user,comm | grep -E 'wifid|airportd|wpa_supplicant|securityd' | grep -v grep | head -10
echo "==== recent wifi/keychain log ===="
log show --last 8m --style compact --predicate '(process == "wifid" OR process == "airportd" OR process == "securityd" OR process == "wpa_supplicant") AND (eventMessage CONTAINS[c] "fail" OR eventMessage CONTAINS[c] "keychain" OR eventMessage CONTAINS[c] "auth" OR eventMessage CONTAINS[c] "assoc")' 2>/dev/null | tail -25
