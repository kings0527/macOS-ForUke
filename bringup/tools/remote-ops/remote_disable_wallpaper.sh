#!/bin/bash
exec 2>&1
launchctl disable "gui/$(id -u)/com.apple.wallpaper.agent" 2>&1
killall WallpaperAerialsExtension 2>/dev/null
sleep 4
echo "--- wallpaper processes after 4s ---"
ps -axo pid,%cpu,%mem,comm | grep -i -E 'Wallpaper|wallpaper' | grep -v grep || echo 'no wallpaper processes'
echo "--- disabled entry ---"
launchctl print-disabled "gui/$(id -u)" 2>/dev/null | grep -i wallpaper
echo "--- top ---"
ps -axo pid,%cpu,%mem,comm -r | head -8
echo "--- WindowServer ---"
ps -axo pid,%cpu,comm | grep WindowServer | grep -v grep
uptime
