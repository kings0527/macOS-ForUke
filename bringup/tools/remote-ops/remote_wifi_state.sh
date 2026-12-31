#!/bin/bash
exec 2>&1
PW=uke1234
echo "==== date/ip ===="
date
ifconfig en0 2>&1 | grep -E 'inet |status|media' | head -6
echo "==== recent kernel wifi lines ===="
echo "$PW" | sudo -S -p '' dmesg 2>/dev/null | grep -E 'UKE WIFI|wlan0|wpa_supplicant' | tail -35
echo "==== recent airportd / supplicant log ===="
log show --last 8m --style compact --predicate 'process == "airportd" OR process == "unixnu-wpa_supplicant"' 2>/dev/null | grep -i -E 'assoc|join|iHangZhou|succeed|success|fail|auth|link|scan|error' | tail -30
echo "==== processes ===="
ps -axo pid,user,comm | grep -E 'airportd|wpa_supplicant|wifid' | grep -v grep
echo "==== wdutil / ipconfig ===="
/usr/bin/wdutil info 2>&1 | head -20
ipconfig getsummary en0 2>/dev/null | grep -i -E 'ssid|bssid|link|ipv4' | head -8
