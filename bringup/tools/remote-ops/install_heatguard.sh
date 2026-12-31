#!/bin/bash
exec 2>&1
UID_NUM=$(id -u)
cat > /tmp/uke-heatguard.sh <<'EOF'
#!/bin/bash
UID_NUM=$(id -u)
LABELS="com.apple.mediaanalysisd com.apple.photoanalysisd com.apple.photolibraryd com.apple.cloudphotod com.apple.assistantd com.apple.assistant_service com.apple.assistant_cdmd com.apple.siriactionsd com.apple.siriappintentsd com.apple.siriknowledged com.apple.siriinferenced com.apple.SiriTTSTrainingAgent com.apple.suggestd com.apple.spotlightknowledged com.apple.spotlightknowledged.importer com.apple.spotlightknowledged.updater com.apple.WorkflowKit.ShortcutsViewService com.apple.campo com.apple.wallpaper.agent"
for l in $LABELS; do launchctl disable "gui/$UID_NUM/$l" 2>/dev/null; done
killall WallpaperAerialsExtension 2>/dev/null
for p in BackgroundShortcutRunner spotlightknowledged.updater corepersonalizationd wifivelocityd corespotlightd siriactionsd assistantd assistant_cdmd suggestd mediaanalysisd photoanalysisd photolibraryd cloudphotod; do killall "$p" 2>/dev/null; done
killall "Siri AI" 2>/dev/null
EOF
chmod 755 /tmp/uke-heatguard.sh
mkdir -p ~/Library/LaunchAgents
cp /tmp/uke-heatguard.sh ~/Library/LaunchAgents/uke-heatguard.sh
cat > ~/Library/LaunchAgents/com.uke.heatguard.plist <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.uke.heatguard</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>/Users/uke/Library/LaunchAgents/uke-heatguard.sh</string></array>
  <key>RunAtLoad</key><true/>
  <key>StartInterval</key><integer>60</integer>
  <key>ProcessType</key><string>Background</string>
  <key>LowPriorityIO</key><true/>
  <key>Nice</key><integer>10</integer>
</dict>
</plist>
EOF
launchctl bootout "gui/$UID_NUM/com.uke.heatguard" 2>/dev/null || true
launchctl bootstrap "gui/$UID_NUM" ~/Library/LaunchAgents/com.uke.heatguard.plist 2>&1
launchctl enable "gui/$UID_NUM/com.uke.heatguard" 2>/dev/null
bash ~/Library/LaunchAgents/uke-heatguard.sh
sleep 3
echo "--- heatguard loaded ---"
launchctl list | grep heatguard
echo "--- disabled count ---"
launchctl print-disabled "gui/$UID_NUM" 2>/dev/null | grep -c '=> disabled'
echo "--- wallpaper processes ---"
ps -axo pid,%cpu,comm | grep -i -E 'WallpaperAerials|BackgroundShortcutRunner' | grep -v grep || echo 'none'
echo "--- top ---"
ps -axo pid,%cpu,comm -r | head -8
