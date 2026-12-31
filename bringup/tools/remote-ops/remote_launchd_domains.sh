#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "=== launch plists ==="
ls /System/Library/LaunchAgents /System/Library/LaunchDaemons /Library/LaunchAgents /Library/LaunchDaemons 2>/dev/null | grep -i -E 'media|spotlightknow|siriactions|suggest|assistant|wifivelocity|corepersonalization|biome|corespotlight' | head -30
echo "=== gui/501 disabled media-ish ==="
launchctl print-disabled gui/$(id -u) 2>/dev/null | grep -i -E 'media|spotlightknow|siriaction|suggest|assistant|wifivelocity|corepersonalization|biome|corespotlight' | head -20
echo "=== user/501 disabled ==="
launchctl print-disabled user/$(id -u) 2>/dev/null | grep -i -E 'media|spotlightknow|siriaction|suggest|assistant|wifivelocity|corepersonalization|biome|corespotlight' | head -20
echo "=== system disabled ==="
SUDO launchctl print-disabled system 2>/dev/null | grep -i -E 'media|spotlightknow|siriaction|suggest|assistant|wifivelocity|corepersonalization|biome|corespotlight' | head -20
echo "=== parent/process info for live ones ==="
for p in mediaanalysisd spotlightknowledged.updater corepersonalizationd wifivelocityd BiomeAgent corespotlightd; do
  pid=$(pgrep -x "$p" 2>/dev/null | head -1)
  if [ -n "$pid" ]; then echo "--- $p pid=$pid ---"; ps -o pid,ppid,%cpu,comm -p "$pid" 2>/dev/null; launchctl procinfo "$pid" 2>/dev/null | grep -i -E 'domain|label|path|program' | head -6; fi
done
echo "=== running names ==="
ps -axo pid,%cpu,comm | grep -i -E 'mediaanalysis|spotlightknow|siriaction|suggest|assistant|wifivelocity|corepersonalization|biome|corespotlight' | grep -v grep | head -15
