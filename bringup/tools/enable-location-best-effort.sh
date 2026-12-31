#!/bin/bash
# BEST-EFFORT script to enable Location Services in the Data-backed macOS install.
# On 2026-12-31 a ByHost plist under Data was written and locationd was restarted by
# the remote session; the exact command was not saved. This script reconstructs the
# procedure. It is NOT verified across a reboot. Run as root on the tablet.
#
# What it does:
#   1. Finds (or creates) the root/locationd ByHost plist for com.apple.locationd
#   2. Sets LocationServicesEnabled = true
#   3. Restarts locationd
#   4. Reports the process and the plist value
set -u
exec 2>&1

if [ "$(id -u)" != "0" ]; then
  echo "must run as root (use sudo)"
  exit 1
fi

UUID=$(ioreg -rd1 -c IOPlatformExpertDevice 2>/dev/null | awk -F'"' '/IOPlatformUUID/{print $4}')
echo "platform UUID: ${UUID:-unknown}"

CANDIDATES=""
[ -n "${UUID:-}" ] && CANDIDATES="/var/db/locationd/Library/Preferences/ByHost/com.apple.locationd.$UUID.plist /var/root/Library/Preferences/ByHost/com.apple.locationd.$UUID.plist"
FOUND=""
for f in $CANDIDATES; do
  [ -f "$f" ] && FOUND="$FOUND $f"
done
# Fall back to any com.apple.locationd*.plist under the conventional ByHost directories.
if [ -z "$FOUND" ]; then
  FOUND=$(find /var/db/locationd/Library/Preferences/ByHost /var/root/Library/Preferences/ByHost \
      -maxdepth 1 -name 'com.apple.locationd*.plist' 2>/dev/null | head -n 5 | tr '\n' ' ')
fi

if [ -z "$FOUND" ]; then
  echo "no existing com.apple.locationd ByHost plist found; creating one"
  mkdir -p /var/db/locationd/Library/Preferences/ByHost
  if [ -n "${UUID:-}" ]; then
    FOUND="/var/db/locationd/Library/Preferences/ByHost/com.apple.locationd.$UUID.plist"
  else
    FOUND="/var/db/locationd/Library/Preferences/ByHost/com.apple.locationd.$(uuidgen).plist"
  fi
  /usr/libexec/PlistBuddy -c 'Add :LocationServicesEnabled bool true' "$FOUND" 2>/dev/null || true
fi

for f in $FOUND; do
  echo "setting LocationServicesEnabled=true in $f"
  /usr/libexec/PlistBuddy -c 'Delete :LocationServicesEnabled' "$f" 2>/dev/null || true
  /usr/libexec/PlistBuddy -c 'Add :LocationServicesEnabled bool true' "$f" 2>&1 || \
    /usr/libexec/PlistBuddy -c 'Set :LocationServicesEnabled true' "$f" 2>&1 || true
  /usr/libexec/PlistBuddy -c 'Print :LocationServicesEnabled' "$f" 2>&1 || true
done

# Record the intent globally as well (some builds read this in addition to ByHost).
/usr/bin/defaults write /Library/Preferences/com.apple.locationd LocationServicesEnabled -bool true 2>&1 || true

killall locationd 2>/dev/null || true
sleep 2
ps -axo pid,user,comm | grep locationd | grep -v grep || echo "locationd did not restart (launchd will relaunch it on demand)"
echo "done (best-effort, unverified after reboot)"
