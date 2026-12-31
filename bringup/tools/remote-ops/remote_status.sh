#!/bin/bash
exec 2>&1
echo "==== time/uptime ===="
date
uptime
echo "==== battery ===="
pmset -g batt
echo "==== hostname ===="
scutil --get HostName 2>&1
scutil --get LocalHostName 2>&1
scutil --get ComputerName 2>&1
echo "==== python ===="
/usr/bin/python3 --version 2>&1
which python3 2>&1
echo "==== Safari ===="
ls -la /Applications/Safari.app 2>&1
pgrep -x Safari >/dev/null && echo "Safari running" || echo "Safari not running"
echo "==== SecureToken/Auth ===="
dscl . -read /Users/uke AuthenticationAuthority 2>&1 | tail -2
echo "==== network ===="
ifconfig en0 2>&1 | grep -E 'inet |ether ' | head -5
networksetup -getairportnetwork en0 2>&1
