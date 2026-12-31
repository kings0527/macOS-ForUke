#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "=== $(date) ==="; uptime
echo "--- top ---"
ps -axo pid,%cpu,%mem,comm -r | head -14
echo "--- VTDecoder/FigVideoQueue logs last 10s ---"
SUDO log show --last 10s --style compact --predicate 'process == "VTDecoderXPCService" OR process == "com.apple.WebKit.GPU" OR process == "Safari"' 2>/dev/null | grep -i -E 'FigVideoQueue|VTDecompression|VMC frames|enqueued|dropped|decoded|codec|error|VP9|AV1|H264|HEVC' | tail -20
echo "--- GPU ---"
SUDO sysctl kern.unixnu_gpu_dcvs 2>&1 | head -1
echo "--- en0 bytes 5s ---"
netstat -ib 2>/dev/null | grep '^en0' | head -1
sleep 5
netstat -ib 2>/dev/null | grep '^en0' | head -1
echo "--- top after 5s ---"
ps -axo pid,%cpu,%mem,comm -r | head -10
