#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
echo "--- sysctl registration ---"
sysctl -a 2>/dev/null | grep -i unixnu_cam
echo "--- probe run 1 (OV13B10 power + CCI chip ID + unwind) ---"
date
SUDO sysctl -w kern.unixnu_cam_run=1
echo "run_rc=$?"
date
echo "--- stats ---"
sysctl -n kern.unixnu_cam_stats
echo "--- uptime ---"
uptime
