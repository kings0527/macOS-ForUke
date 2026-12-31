#!/bin/sh
# org.unixnu.dismiss-installer-progress (root LaunchDaemon, RunAtLoad)
#
# Why: the Apple boot progress bar is NOT the kernel console and NOT drawn by
# loginwindow: /System/Library/CoreServices/Installer Progress.app draws it
# (two-phase ladder "IOKit Boot" 5.46875% + "loginwindow Boot" 94.53125%).
# It only leaves the screen after loginwindow stamps
#   ISAP: Done with Phase "loginwindow Boot"
# (ribbonmac.com/guides/mac-stuck-on-loading-screen). When that handshake never
# happens (auto-login locked, or loginwindow restarted / boot-time install
# queue lingering) Installer Progress stays as a full-screen window at SkyLight
# level 994 above the already-running user session. WSM issue #2 / PR #4
# (macOS Tahoe 26.3, 25D125) verified that killing "Installer Progress" once
# the session is up immediately reveals the desktop. xhyper 2048->2066 saw the
# same: Dock/Finder live, Apple bar still on screen, until Installer Progress
# left the screen list.
#
# What: wait for the auto-login session markers (WindowManager + WallpaperAgent,
# then Dock/DockControls; ~102 s / ~137 s in the 7035e log), then kill Installer
# Progress. Harmless if loginwindow already dismissed it. Two passes so a
# second window / relaunch is covered.
PATH=/usr/bin:/bin:/usr/sbin:/sbin
L=/Users/Shared/unixnu-autologin-fix.log
say() { echo "$(date -u '+%Y-%m-%dT%H:%M:%SZ') dismiss: $*" >> "$L" 2>/dev/null; }
ps_snapshot() { /bin/ps -axo pid,user,args 2>/dev/null | grep -E 'Installer Progress|WindowManager|WallpaperAgent|Dock|Finder|SecurityAgent|Prelogin|loginwindow|Setup Assistant' | grep -v grep | cut -c1-150 | tr '\n' ';'; }
kill_curtain() {
  /usr/bin/pkill -9 -x "Installer Progress" 2>/dev/null
  /usr/bin/pkill -9 -f "/System/Library/CoreServices/Installer Progress.app/Contents/MacOS/Installer Progress" 2>/dev/null
  /usr/bin/pkill -9 -f "Installer Progress.app/Contents/MacOS/Installer Progress" 2>/dev/null
  /usr/bin/killall -9 "Installer Progress" 2>/dev/null
  return 0
}

say "start; waiting for WindowManager+WallpaperAgent"
i=0
while [ $i -lt 180 ]; do
  if pgrep -x WindowManager >/dev/null 2>&1 && pgrep -x WallpaperAgent >/dev/null 2>&1; then break; fi
  sleep 1; i=$((i+1))
done
say "session markers after ${i}s: $(ps_snapshot)"

# Dock/DockControls come up after WindowManager on this seed (DockControls 137 s
# in 7035e); give Dock up to 45 s, then dismiss regardless.
j=0
while [ $j -lt 45 ]; do pgrep -x Dock >/dev/null 2>&1 && break; sleep 1; j=$((j+1)); done
sleep 5

# Diagnostic: what loginwindow / UAU / MiniBuddy / Installer Progress logged
# (unified log; captured before the curtain is killed).
say "console user: $(/usr/bin/stat -f '%Su %u' /dev/console 2>&1)"
/usr/bin/log show --last 4m --style compact --predicate '(process == "loginwindow" OR process == "UserAccountUpdater" OR process == "MacBuddyX" OR process == "Setup Assistant" OR process == "Installer Progress" OR process == "ScreenTimeUAUTool")' 2>/dev/null | grep -E 'UAU Session|MiniBuddy|ISAP|Done with Phase|Progress UI|InstallPhase|screenWasLocked|loginUserIsAutoLoginUser|previous version|new user|panic|tearDown|TAL' | tail -40 | while IFS= read -r line; do say "log: $line"; done
say "pass1 before: $(ps_snapshot)"
kill_curtain
sleep 6
say "pass1 after: $(ps_snapshot)"
kill_curtain
sleep 2
say "pass2 after: $(ps_snapshot)"
exit 0
