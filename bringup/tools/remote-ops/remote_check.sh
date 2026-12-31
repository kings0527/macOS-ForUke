#!/bin/bash
exec 2>&1
echo "==== date ===="
date
echo "==== cryptex paths ===="
ls -la /System/Volumes/Preboot/Cryptexes 2>&1
ls -la /System/Volumes/Preboot/Cryptexes/App 2>&1
ls -la /System/Volumes/Preboot/Cryptexes/App/System 2>&1
echo "==== Safari locations ===="
ls -la /Applications/Safari.app 2>&1
ls -la /System/Volumes/Data/Applications/Safari.app 2>&1
ls -la /System/Library/Templates/Data/Applications/Safari.app 2>&1
echo "==== mounts/volumes ===="
mount | grep -i -E 'cryptex|Preboot|App'
df -h | grep -i -E 'cryptex|Preboot|Macintosh|Data'
echo "==== battery ===="
pmset -g batt
echo "==== sudo ===="
echo uke1234 | sudo -S -p '' id 2>&1
echo uke1234 | sudo -S -p '' dscl . -read /Users/uke AuthenticationAuthority 2>&1
echo "==== remote log tail ===="
tail -8 /Users/Shared/unixnu-remote-access.log 2>&1
