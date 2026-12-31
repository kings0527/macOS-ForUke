#!/bin/bash
exec 2>&1
for p in mediaanalysisd photoanalysisd photolibraryd cloudphotod "Siri AI" spotlightknowledged.updater siriactionsd assistantd assistant_cdmd suggestd BackgroundShortcutRunner; do
  killall -STOP "$p" 2>/dev/null
done
sleep 2
echo "--- top ---"
ps -axo pid,%cpu,%mem,stat,comm -r | head -14
echo "--- suspended optional ---"
ps -axo pid,%cpu,stat,comm | grep -i -E 'mediaanalysis|photoanalysis|photolibrary|cloudphoto|Siri AI|spotlightknow|siriactions|assistant|suggestd|BackgroundShortcut' | grep -v grep | head -15
echo "--- Wallpaper / WindowServer ---"
ps -axo pid,%cpu,stat,comm | grep -i -E 'WallpaperAerials|WindowServer' | grep -v grep
uptime
