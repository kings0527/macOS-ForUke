#!/bin/bash
exec 2>&1
SUDO() { echo uke1234 | sudo -S -p '' "$@"; }
date; echo "UTC: $(date -u)"; uptime
echo "=== proxy ==="
scutil --proxy 2>&1 | head -20
echo "=== /etc/hosts ==="
grep -v '^#' /etc/hosts 2>/dev/null | head -12
for h in www.bilibili.com www.douyin.com; do
  echo "=== $h DNS ==="
  dscacheutil -q host -a name "$h" 2>&1 | head -10
  echo "=== $h ping ==="
  ping -c 2 -W 2000 "$h" 2>&1 | tail -3
  echo "=== $h curl auto ==="
  curl -sS -o /dev/null --max-time 15 -w 'code=%{http_code} ip=%{remote_ip} dns=%{time_namelookup} conn=%{time_connect} tls=%{time_appconnect} total=%{time_total} err=%{errormsg}\n' "https://$h/" 2>&1
  echo "=== $h curl -4 ==="
  curl -4 -sS -o /dev/null --max-time 15 -w 'code=%{http_code} ip=%{remote_ip} dns=%{time_namelookup} conn=%{time_connect} tls=%{time_appconnect} total=%{time_total} err=%{errormsg}\n' "https://$h/" 2>&1
  echo "=== $h curl -6 ==="
  curl -6 -sS -o /dev/null --max-time 8 -w 'code=%{http_code} ip=%{remote_ip} dns=%{time_namelookup} conn=%{time_connect} tls=%{time_appconnect} total=%{time_total} err=%{errormsg}\n' "https://$h/" 2>&1
done
echo "=== Safari/WebKit Network errors last 2m ==="
SUDO log show --last 2m --style compact --predicate 'process == "com.apple.WebKit.Networking" OR process == "Safari" OR process == "com.apple.WebKit.WebContent"' 2>/dev/null | grep -i -E 'bilibili|douyin|NSURL|TLS|SSL|certificate|error|failed|cancel|timeout|blocked|proxy' | tail -35
