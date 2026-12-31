#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "=== Safari/WebKit processes ==="
ps -axo pid,%cpu,%mem,rss,comm | grep -i -E 'Safari|WebKit|ReportCrash' | grep -v grep | head -20
echo "=== memory/swap ==="
vm_stat | head -6; sysctl vm.swapusage
echo "=== last 5m main-resource / failure logs ==="
SUDO log show --last 5m --style compact --predicate 'process CONTAINS "WebKit" OR process == "Safari"' 2>/dev/null | grep -i -E 'isMainResource=1|didFail|FailedToAcquireBufferSpan|WebProcessProxy|crash|terminated|error|NSError|unresponsive|load failed|cancelled' | tail -45
echo "=== crash reports last 10m ==="
ls -lt ~/Library/Logs/DiagnosticReports 2>/dev/null | head -8
echo "=== Safari windows/tabs titles (best effort) ==="
osascript -e 'tell application "Safari" to get {count of windows, count of tabs of window 1, URL of current tab of window 1}' 2>&1 | head -5
