#!/bin/bash
exec 2>&1
UID_NUM=$(id -u)
for l in com.apple.corepersonalizationd com.apple.BiomeAgent com.apple.corespotlightd com.apple.managedcorespotlightd; do
  launchctl enable "gui/$UID_NUM/$l" 2>/dev/null
done
bash /tmp/install_heatguard.sh >/tmp/heatguard4.log 2>&1
echo "--- disabled count ---"
launchctl print-disabled "gui/$UID_NUM" 2>/dev/null | grep -c '=> disabled'
echo "--- top ---"
ps -axo pid,%cpu,%mem,comm -r | head -12
echo "--- Safari XPC/spotlight errors last 10s ---"
echo uke1234 | sudo -S -p '' log show --last 10s --style compact --predicate 'process == "Safari"' 2>/dev/null | grep -c 'XPC_ERROR_CONNECTION_INTERRUPTED'
uptime
