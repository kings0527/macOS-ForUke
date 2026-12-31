#!/bin/bash
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
echo "== Compiling uke-rotationsync =="
clang -O2 -fobjc-arc "$DIR/uke-rotationsync.m" \
  -framework Foundation -framework CoreGraphics -framework IOKit \
  -o /tmp/uke-rotationsync.new
codesign -s - -f --pagesize 16384 /tmp/uke-rotationsync.new

echo "== Installing /usr/local/bin/uke-rotationsync and LaunchDaemon =="
sudo mkdir -p /usr/local/bin
sudo mv /tmp/uke-rotationsync.new /usr/local/bin/uke-rotationsync
sudo chmod 755 /usr/local/bin/uke-rotationsync
sudo cp "$DIR/com.uke.rotationsync.plist" /Library/LaunchDaemons/com.uke.rotationsync.plist
sudo chown root:wheel /Library/LaunchDaemons/com.uke.rotationsync.plist
sudo chmod 644 /Library/LaunchDaemons/com.uke.rotationsync.plist

sudo launchctl bootout system/com.uke.rotationsync 2>/dev/null || true
sudo launchctl bootstrap system /Library/LaunchDaemons/com.uke.rotationsync.plist
sudo launchctl kickstart -k system/com.uke.rotationsync
echo "== Done! Current status: =="
/usr/local/bin/uke-rotationsync --status
