#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "--- mdutil before ---"
mdutil -s /System/Volumes/Data 2>&1 | head -4
echo "--- disable Spotlight indexing ---"
SUDO mdutil -i off /System/Volumes/Data 2>&1 | head -4
SUDO mdutil -i off / 2>&1 | head -4
echo "--- stop current indexing processes ---"
killall corespotlightd mds mds_stores mdworker_shared mdbulkimport 2>/dev/null
killall "Siri AI" 2>/dev/null
sleep 3
echo "--- mdutil after ---"
mdutil -s /System/Volumes/Data 2>&1 | head -4
echo "--- top ---"
ps -axo pid,%cpu,%mem,comm -r | head -12
uptime
