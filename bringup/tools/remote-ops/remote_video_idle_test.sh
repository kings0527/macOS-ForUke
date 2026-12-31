#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
for i in 1 2 3 4; do
  echo "=== sample $i $(date +%H:%M:%S) ==="
  uptime
  ps -axo pid,%cpu,%mem,comm | grep -E 'Safari|WebKit|WindowServer|VTDecoder' | grep -v grep | head -10
  echo "WindowServer=$(ps -axo pid,%cpu,comm | grep WindowServer | grep -v grep | awk '{print $2}')"
  inv=$(SUDO log show --last 5s --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "Invalid event type"' 2>/dev/null | grep -c 'Invalid event type')
  ges=$(SUDO log show --last 5s --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "GestureEventCollector"' 2>/dev/null | grep -c 'GestureEventCollector')
  echo "invalid=$inv gesture_lines=$ges"
  SUDO log show --last 6s --style compact --predicate 'process == "com.apple.WebKit.GPU"' 2>/dev/null | grep -E 'FigVideoQueueGMStats|VMC frames|Failed to copy currently displayed|codec hvc1|FailedToAcquireBufferSpan' | tail -4
  echo uke1234 | sudo -S -p '' sysctl kern.unixnu_gpu_dcvs 2>&1 | head -1
  netstat -ib 2>/dev/null | grep '^en0' | head -1
  sleep 4
done
