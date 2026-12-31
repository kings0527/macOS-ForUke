#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
bash /tmp/install_heatguard.sh >/tmp/heatguard3.log 2>&1
echo "--- heatguard ---"
launchctl list | grep heatguard
launchctl print-disabled gui/$(id -u) 2>/dev/null | grep -c '=> disabled'
echo "--- disable system wifivelocityd ---"
SUDO launchctl disable system/com.apple.wifivelocityd 2>&1
killall wifivelocityd 2>/dev/null
sleep 2
SUDO launchctl print-disabled system 2>/dev/null | grep -i wifivelocity
echo "--- top ---"
ps -axo pid,%cpu,%mem,comm -r | head -12
echo "--- running disabled names ---"
ps -axo pid,%cpu,comm | grep -i -E 'mediaanalysis|spotlightknow|siriaction|BiomeAgent|corepersonalization|wifivelocity|corespotlightd|Siri AI|WallpaperAerials|BackgroundShortcutRunner' | grep -v grep | head -15
uptime
