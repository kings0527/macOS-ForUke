#!/bin/sh
# Root LaunchDaemon: after the Aqua session unlocks the login keychain, restart
# airportd so it re-reads the saved Wi-Fi password and auto-joins iHangZhou.
PATH=/usr/bin:/bin:/usr/sbin:/sbin
L=/Users/Shared/unixnu-wifi-autoconnect.log
M=/Users/Shared/unixnu-wifi-keychain-unlocked
say() { echo "$(date -u '+%Y-%m-%dT%H:%M:%SZ') wifi-root: $*" >> "$L" 2>/dev/null; }
rm -f "$M"
say "start; waiting for keychain-unlocked marker"
i=0
while [ $i -lt 180 ]; do
  [ -f "$M" ] && break
  sleep 1; i=$((i+1))
done
if [ ! -f "$M" ]; then
  say "no marker after ${i}s; not restarting airportd"
  exit 0
fi
say "marker after ${i}s; restarting airportd"
/usr/bin/killall airportd >>"$L" 2>&1
say "killall airportd rc=$?"
j=0
while [ $j -lt 45 ]; do
  if /sbin/ifconfig en0 2>/dev/null | /usr/bin/grep -q 'inet 192\.168\.'; then break; fi
  sleep 1; j=$((j+1))
done
say "ip after ${j}s: $(/sbin/ifconfig en0 2>/dev/null | /usr/bin/grep 'inet ' | head -1)"
exit 0
