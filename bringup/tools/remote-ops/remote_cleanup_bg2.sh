#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "=== kill remaining optional XPC/UI helpers ==="
for pat in '/mediaanalysisd' '/photoanalysisd' '/photolibraryd' '/cloudphotod' '/assistant_cdmd' '/assistantd' '/siriactionsd' '/siriappintentsd' '/siriknowledged' '/siriinferenced' '/suggestd' '/spotlightknowledged' '/media-indexer' '/ShortcutsViewService' '/SiriPreferenceExtension' '/SiriAUSP' '/SiriSetupSettingsIntents' '/Siri AI.app' '/Assistive Control.app' '/WallpaperAerialsExtension'; do
  pids=$(pgrep -f "$pat" 2>/dev/null | tr '\n' ' ')
  if [ -n "$pids" ]; then echo "kill -9 $pat -> $pids"; kill -9 $pids 2>/dev/null; fi
done
sleep 5
echo "=== remaining matching processes ==="
ps -axo pid,%cpu,%mem,rss,comm | grep -i -E 'mediaanalysis|photoanalysis|photolibrary|cloudphoto|assistant|siri|shortcut|suggest|spotlightknow|BackgroundShortcut|media-indexer|WallpaperAerials|Assistive Control' | grep -v grep | head -25
echo "=== top after cleanup ==="
date; uptime; pmset -g batt
ps -axo pid,%cpu,%mem,rss,comm -r 2>/dev/null | head -18
echo "=== memory ==="
vm_stat | head -8
sysctl vm.swapusage 2>&1
echo "=== WindowServer invalid events last 2m / 5m ==="
SUDO log show --last 2m --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "Invalid event type"' 2>/dev/null | grep -c 'Invalid event type'
SUDO log show --last 5m --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "Invalid event type"' 2>/dev/null | grep -c 'Invalid event type'
echo "=== custom/charged services still up ==="
SUDO launchctl list 2>/dev/null | grep -i -E 'unixnu|uke|charge|sep' | head -12
pmset -g | grep -E 'displaysleep|^ sleep'
