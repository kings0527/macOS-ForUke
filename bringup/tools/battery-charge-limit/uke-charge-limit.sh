#!/bin/sh
# uke (SM7675) macOS 27.3 charge-limit helper — t1-scout 2026-12-31
#
# Reads LimitPct from /Library/Preferences/org.unixnu.charge-limit.plist:
#   0       = disable the limit (normal charging)
#   60..100 = stop charging / run on bypass once SOC >= LimitPct
#             (kernel: XM_PROP_NIGHT_CHARGING 0x37, 2% hysteresis; 100 = stop trickle at full)
# Anything else is clamped (1..59 -> 60, >100 -> 100).
#
# Waits (max 90 s) for a fresh ADSP battery snapshot, then writes
# kern.unixnu_charge_limit. It is safe to run every 120 s: besides boot-time
# application this re-applies the limit after an ADSP reconnect, because
# ShengBattery.cpp:846 drops an update while the channel is down and
# :823-831 does not re-apply the limit after a generation change.
#
# LaunchDaemon: org.unixnu.charge-limit (RunAtLoad + StartInterval=120).
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin
PREF=/Library/Preferences/org.unixnu.charge-limit.plist
LOG=/Users/Shared/uke-charge-limit.log
SYSCTL=/sbin/sysctl
IOREG=/usr/sbin/ioreg
PLISTBUDDY=/usr/libexec/PlistBuddy

log() { printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" >> "$LOG" 2>/dev/null; }

LIMIT=$("$PLISTBUDDY" -c 'Print :LimitPct' "$PREF" 2>/dev/null || true)
case "${LIMIT:-}" in
  ''|*[!0-9]*) LIMIT=0 ;;
esac
if [ "$LIMIT" -ne 0 ] && [ "$LIMIT" -lt 60 ]; then
  log "LimitPct=$LIMIT below 60 -> clamping to 60"
  LIMIT=60
fi
if [ "$LIMIT" -gt 100 ]; then
  log "LimitPct=$LIMIT above 100 -> clamping to 100"
  LIMIT=100
fi

# Wait for the ADSP battery channel to deliver a fresh snapshot.
i=0
STALE=1
while [ "$i" -lt 45 ]; do
  if ! "$IOREG" -c IOPMPowerSource -l 2>/dev/null | grep -q 'BatteryDataStale" = Yes'; then
    STALE=0
    break
  fi
  i=$((i + 1))
  /bin/sleep 2
done

if ! "$SYSCTL" -n kern.unixnu_charge_limit >/dev/null 2>&1; then
  log "kern.unixnu_charge_limit missing; abort"
  exit 0
fi

CUR=$("$SYSCTL" -n kern.unixnu_charge_limit 2>/dev/null || echo '?')

if [ "$STALE" -ne 0 ]; then
  # ADSP is down: ShengBattery.cpp:846 clears the dirty bit and drops the update.
  # Store the request anyway; the next run (or a kernel with the reconnect fix) applies it.
  "$SYSCTL" -w kern.unixnu_charge_limit="$LIMIT" >/dev/null 2>&1 || true
  log "ADSP battery snapshot still stale after 90s (cur=$CUR, want=$LIMIT); kernel will drop it until ADSP is fixed (use uke-sensors=0 or a sensor pack)"
  exit 0
fi

"$SYSCTL" -w kern.unixnu_charge_limit="$LIMIT" >> "$LOG" 2>&1
AFTER=$("$SYSCTL" -n kern.unixnu_charge_limit 2>/dev/null || echo '?')
LIMITPROP=$("$IOREG" -c ShengBattery -r 2>/dev/null | grep 'ChargeLimitPct' | head -n 1 | sed 's/.*= *//')
log "applied limit=$LIMIT (was=$CUR, sysctl=$AFTER, ioregChargeLimitPct=${LIMITPROP:-none}, stale=$STALE)"
