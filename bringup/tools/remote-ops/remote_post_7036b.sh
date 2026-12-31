#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
sleep 15
date; uptime
echo "--- boot args touch-hid/vsync ---"
SUDO sysctl -n kern.bootargs 2>/dev/null | grep -o -E 'touch-hid=[0-9]+|vsync=[0-9]+|offline-hid-input=[0-9]+'
echo "--- display current mode ---"
osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); var m=$.CGDisplayCopyDisplayMode($.CGMainDisplayID()); JSON.stringify([$.CGDisplayModeGetWidth(m),$.CGDisplayModeGetHeight(m),$.CGDisplayModeGetPixelWidth(m),$.CGDisplayModeGetPixelHeight(m)]);' 2>&1
echo
plutil -p ~/Library/Preferences/ByHost/com.apple.windowserver.displays.*.plist 2>/dev/null | grep -E 'Wide|High|Scale' | head -3
echo "--- top ---"
ps -axo pid,%cpu,%mem,rss,comm -r | head -14
echo "--- WindowServer / touch events 5s ---"
n=$(SUDO log show --last 5s --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "Invalid event type"' 2>/dev/null | grep -c 'Invalid event type')
g=$(SUDO log show --last 5s --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "GestureEventCollector"' 2>/dev/null | grep -c 'GestureEventCollector')
echo "invalid=$n gesture_lines=$g"
ps -axo pid,%cpu,%mem,comm | grep WindowServer | grep -v grep
echo "--- GPU / swap ---"
SUDO sysctl kern.unixnu_gpu_dcvs 2>&1 | head -2
sysctl vm.swapusage
echo "--- user active assertions ---"
pmset -g assertions 2>/dev/null | grep -i -E 'UserIsActive' | head -3
echo "--- battery ---"
pmset -g batt
