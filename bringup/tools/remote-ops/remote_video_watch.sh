#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
for i in 1 2 3 4 5 6; do
  echo "=== sample $i $(date +%H:%M:%S) ==="
  uptime
  ps -axo pid,%cpu,%mem,comm -r | head -7
  ps -axo pid,%cpu,comm | grep -i -E 'VTDecoder|WebKit.GPU|WebKit.WebContent|Safari|WindowServer' | grep -v grep | head -8
  echo uke1234 | sudo -S -p '' sysctl kern.unixnu_gpu_dcvs 2>&1 | head -1
  netstat -ib 2>/dev/null | grep '^en0' | head -1
  SUDO log show --last 5s --style compact --predicate 'process == "VTDecoderXPCService" OR process == "com.apple.WebKit.GPU"' 2>/dev/null | grep -i -E 'FigVideoQueue|VTDecompression|VMC frames|enqueued|decoded|dropped|fps|error' | tail -4
  sleep 4
done
