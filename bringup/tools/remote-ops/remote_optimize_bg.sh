#!/bin/bash
# Disable optional background media-analysis / Siri / Shortcuts / Spotlight-suggestion agents.
# Reversible: launchctl enable gui/501/<label> ; sudo pmset -a displaysleep 0
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
UID_N=$(id -u)
echo "=== before ==="
date; uptime; pmset -g batt
echo "--- before top ---"
ps -axo pid,%cpu,%mem,rss,comm -r 2>/dev/null | head -12

LABELS="com.apple.mediaanalysisd com.apple.photoanalysisd com.apple.photolibraryd com.apple.cloudphotod com.apple.assistantd com.apple.assistant_service com.apple.assistant_cdmd com.apple.siriactionsd com.apple.siriappintentsd com.apple.siriknowledged com.apple.siriinferenced com.apple.SiriTTSTrainingAgent com.apple.suggestd com.apple.spotlightknowledged com.apple.spotlightknowledged.importer com.apple.spotlightknowledged.updater com.apple.WorkflowKit.ShortcutsViewService"
echo "=== disabling launchd jobs (gui/$UID_N) ==="
for l in $LABELS; do
  SUDO launchctl disable gui/$UID_N/$l 2>/dev/null
  # bootout the gui domain session for this job where loaded
  SUDO launchctl bootout gui/$UID_N/$l 2>/dev/null
  echo "disabled $l"
done
echo "=== turn off Siri / Shortcuts suggestions defaults ==="
defaults write com.apple.assistant.support "Assistant Enabled" -bool false 2>&1 || true
defaults write com.apple.Siri StatusMenuVisible -bool false 2>&1 || true
defaults write com.apple.Siri "Siri Enabled" -bool false 2>&1 || true
defaults write com.apple.spotlight "SuggestionsEnabled" -bool false 2>&1 || true
echo "=== kill running processes ==="
killall mediaanalysisd photoanalysisd photolibraryd cloudphotod assistantd assistant_service assistant_cdmd siriactionsd siriappintentsd siriknowledged siriinferenced SiriTTSTrainingAgent suggestd spotlightknowledged 2>/dev/null
pkill -f 'BackgroundShortcutRunner' 2>/dev/null
pkill -f 'media-indexer' 2>/dev/null
pkill -f 'siri.context.service' 2>/dev/null
pkill -f 'SiriTTSTrainingAgent' 2>/dev/null
sleep 3
echo "=== displaysleep 10 min (keep sleep 0 / SSH alive) ==="
SUDO pmset -a displaysleep 10 2>&1
pmset -g | grep -E 'displaysleep|^ sleep|lowpowermode' | head -5
echo "=== verify disabled state ==="
SUDO launchctl print-disabled gui/$UID_N 2>/dev/null | grep -E 'mediaanalysis|photoanalysis|photolibrary|cloudphoto|assistant|siri|suggest|spotlightknow|WorkflowKit' | head -30
echo "=== remaining matching processes ==="
ps -axo pid,%cpu,%mem,rss,comm | grep -i -E 'mediaanalysis|photoanalysis|photolibrary|cloudphoto|assistant|siri|shortcut|suggest|spotlightknow|BackgroundShortcut|media-indexer' | grep -v grep | head -20
echo "=== after top (wait 8s) ==="
sleep 8
date; uptime
ps -axo pid,%cpu,%mem,rss,comm -r 2>/dev/null | head -16
pmset -g batt
