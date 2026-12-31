#!/bin/bash
exec 2>&1
sleep 5
echo "=== CG current ==="
osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); var m=$.CGDisplayCopyDisplayMode($.CGMainDisplayID()); JSON.stringify([$.CGDisplayModeGetWidth(m),$.CGDisplayModeGetHeight(m),$.CGDisplayModeGetPixelWidth(m),$.CGDisplayModeGetPixelHeight(m)]);' 2>&1
echo
echo "=== ByHost plist ==="
plutil -p ~/Library/Preferences/ByHost/com.apple.windowserver.displays.*.plist 2>/dev/null | grep -E 'Wide|High|Scale' | head -6
echo "=== system plist ==="
plutil -p /Library/Preferences/com.apple.windowserver.displays.plist 2>/dev/null | grep -E 'Wide|High|Scale' | head -6
echo "=== WS recent mode changes ==="
echo uke1234 | sudo -S -p '' log show --last 2m --style compact --predicate 'process == "WindowServer" AND (eventMessage CONTAINS "desired mode change" OR eventMessage CONTAINS "setting mode" OR eventMessage CONTAINS "Saving configuration")' 2>/dev/null | tail -12
echo "=== top ==="
ps -axo pid,%cpu,%mem,comm -r | head -6
uptime
