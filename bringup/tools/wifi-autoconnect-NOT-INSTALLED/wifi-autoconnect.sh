#!/bin/sh
# Aqua-session LaunchAgent: unlock the login keychain after auto-login so that
# airportd/wifid can read the saved Wi-Fi password for iHangZhou.  A root helper
# (wifi-rejoin.sh) waits for the marker this script writes and restarts airportd,
# which then auto-joins using the now-unlocked keychain.
PATH=/usr/bin:/bin:/usr/sbin:/sbin
L=/Users/Shared/unixnu-wifi-autoconnect.log
say() { echo "$(date -u '+%Y-%m-%dT%H:%M:%SZ') wifi-agent: $*" >> "$L" 2>/dev/null; }
say "start uid=$(id -u) home=$HOME"
# Wait briefly for the login keychain to exist and the session to settle.
i=0
while [ $i -lt 30 ]; do
  [ -f "$HOME/Library/Keychains/login.keychain-db" ] && break
  sleep 1; i=$((i+1))
done
sleep 5
/usr/bin/security unlock-keychain -p uke1234 "$HOME/Library/Keychains/login.keychain-db" >>"$L" 2>&1
rc=$?
say "unlock-keychain rc=$rc"
if [ "$rc" = "0" ]; then
  /usr/bin/touch /Users/Shared/unixnu-wifi-keychain-unlocked
  say "marker written"
fi
j=0
while [ $j -lt 40 ]; do
  if /sbin/ifconfig en0 2>/dev/null | /usr/bin/grep -q 'inet 192\.168\.'; then break; fi
  sleep 1; j=$((j+1))
done
say "ip after ${j}s: $(/sbin/ifconfig en0 2>/dev/null | /usr/bin/grep 'inet ' | head -1)"
exit 0
