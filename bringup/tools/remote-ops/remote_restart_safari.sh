#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "--- before ---"
ps -axo pid,%cpu,%mem,comm | grep -E 'Safari|WebKit' | grep -v grep | wc -l
vm_stat | head -4; sysctl vm.swapusage
killall Safari 2>/dev/null
for p in com.apple.WebKit.WebContent com.apple.WebKit.GPU com.apple.WebKit.Networking; do killall "$p" 2>/dev/null; done
sleep 3
echo "--- after kill ---"
ps -axo pid,%cpu,%mem,comm | grep -E 'Safari|WebKit' | grep -v grep | head -8 || echo 'all Safari/WebKit gone'
sysctl vm.swapusage
open -a Safari "https://www.bilibili.com/" 2>&1
sleep 10
echo "--- after reopen Bilibili ---"
ps -axo pid,%cpu,%mem,rss,comm -r | head -12
echo "--- WebKit process count ---"
ps -axo pid,%cpu,%mem,comm | grep -E 'Safari|WebKit' | grep -v grep | wc -l
echo "--- WebKit buffer errors last 12s ---"
SUDO log show --last 12s --style compact --predicate 'process == "Safari"' 2>/dev/null | grep -c 'FailedToAcquireBufferSpan'
echo "--- Safari logs last 12s key lines ---"
SUDO log show --last 12s --style compact --predicate 'process == "Safari" OR process == "com.apple.WebKit.Networking"' 2>/dev/null | grep -i -E 'FailedToAcquireBufferSpan|didFail|error|cancelled|bilibili|httpStatusCode' | tail -12
uptime
