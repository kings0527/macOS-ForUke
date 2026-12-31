#!/bin/bash
# Install MinimalAppleSEP password-sync userland (required when booting with acm=3 sep=3).
# Expects /tmp/uke-sep-tool and /tmp/com.uke.sep-sync.plist already uploaded.
# Run as uke over SSH; script uses the local account password for sudo -S.
exec 2>&1
PW=uke1234
echo "===== check uploaded files ====="
ls -la /tmp/uke-sep-tool /tmp/com.uke.sep-sync.plist 2>&1
shasum -a 256 /tmp/uke-sep-tool /tmp/com.uke.sep-sync.plist 2>&1
echo "===== install uke-sep-tool + LaunchDaemon ====="
echo "$PW" | sudo -S -p '' install -m 755 -o root -g wheel /tmp/uke-sep-tool /usr/local/bin/uke-sep-tool 2>&1
echo "$PW" | sudo -S -p '' install -m 644 -o root -g wheel /tmp/com.uke.sep-sync.plist /Library/LaunchDaemons/com.uke.sep-sync.plist 2>&1
echo "$PW" | sudo -S -p '' launchctl bootout system/com.uke.sep-sync 2>/dev/null
echo "$PW" | sudo -S -p '' launchctl bootstrap system /Library/LaunchDaemons/com.uke.sep-sync.plist 2>&1
echo "$PW" | sudo -S -p '' launchctl kickstart -k system/com.uke.sep-sync 2>&1
sleep 2
echo "===== status ====="
echo "$PW" | sudo -S -p '' /usr/local/bin/uke-sep-tool status 2>&1
echo "--- launchctl ---"
echo "$PW" | sudo -S -p '' launchctl print system/com.uke.sep-sync 2>&1 | head -12
echo "--- sep-sync log ---"
echo "$PW" | sudo -S -p '' tail -n 12 /var/log/uke_sep_sync.log 2>&1
echo "--- binary signature ---"
codesign -dv --verbose=2 /usr/local/bin/uke-sep-tool 2>&1 | head -10
