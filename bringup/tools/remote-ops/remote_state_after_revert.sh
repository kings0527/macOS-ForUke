#!/bin/bash
exec 2>&1
sleep 8
date; uptime
echo "--- boot args ---"
sysctl -n kern.bootargs | grep -o -E 'touch-hid=[0-9]+|vsync=[0-9]+|offline-hid-input=[0-9]+'
echo "--- display mode ---"
osascript -l JavaScript -e 'ObjC.import("CoreGraphics"); var m=$.CGDisplayCopyDisplayMode($.CGMainDisplayID()); JSON.stringify([$.CGDisplayModeGetWidth(m),$.CGDisplayModeGetHeight(m),$.CGDisplayModeGetPixelWidth(m),$.CGDisplayModeGetPixelHeight(m)]);' 2>&1
echo
plutil -p ~/Library/Preferences/ByHost/com.apple.windowserver.displays.*.plist 2>/dev/null | grep -E 'Wide|High|Scale' | head -3
echo "--- heatguard / disabled ---"
launchctl list | grep heatguard || echo 'heatguard not loaded'
launchctl print-disabled gui/$(id -u) 2>/dev/null | grep -c '=> disabled'
echo "--- wallpaper / hot agents ---"
ps -axo pid,%cpu,%mem,comm | grep -i -E 'WallpaperAerials|BackgroundShortcutRunner|VTDecoder|WebKit|Safari' | grep -v grep || echo 'none'
echo "--- top ---"
ps -axo pid,%cpu,%mem,comm -r | head -12
echo "--- WindowServer ---"
ps -axo pid,%cpu,%mem,comm | grep WindowServer | grep -v grep
echo "--- GPU/temp, swap, battery ---"
echo uke1234 | sudo -S -p '' sysctl kern.unixnu_gpu_dcvs 2>&1 | head -1
sysctl vm.swapusage
pmset -g batt
