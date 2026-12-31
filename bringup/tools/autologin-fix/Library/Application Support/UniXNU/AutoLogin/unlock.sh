#!/bin/sh
# org.unixnu.autologin-unlocked (root LaunchDaemon, RunAtLoad; addon Library/ -> Data /Library/)
#
# Goal: make the seeded auto-login (uke) actually finish the loginwindow Boot
# phase so Installer Progress lets the desktop through. Four loginwindow-side
# blockades documented upstream, all cleared here before loginwindow reads them:
#  1. autoLoginUserScreenLocked: sticky lock key; once set, auto-login comes up
#     behind the lock screen (UniXNU PR #275 scripts/make-macos-autologin-addon.py;
#     docs/devices/sheng-mataht.md; anathema-bootfix.sh; cua #7573).
#  2. lastLoginPanic / /var/db/PanicReporter/current.panic: loginwindow thinks
#     the previous start was a panic, shows the TAL "restarted because of a
#     problem" window and aborts the progress handshake; Installer Progress then
#     hangs in the foreground (lost-porting.md 2026-10-29 entries; any forced
#     reboot sets it again).
#  3. macOS 27 offline account has no last-login record in
#     ~/Library/Preferences/loginwindow.plist -> UserAccountUpdater sees a new
#     user -> MiniBuddy reason 13 -> Setup Assistant iCloud flow (cua PR #4027;
#     iDroid fwprep; xnu-metal agent-log). Write the 4 stamps + SetupAssistant
#     DidSee* keys so the first login is an ordinary same-version login.
#     NOTE: MiniBuddyLaunch is checked for EXISTENCE, not value (cua
#     suppress-setup-assistant.sh): delete it, never write it false.
#  4. screensaver askForPassword=1/300 s in the user template relocks after
#     sleep/idle; set askForPassword=false, idleTime=0, pmset no sleep.
#
# Everything is logged to /Users/Shared/unixnu-autologin-fix.log for readback.
PATH=/usr/bin:/bin:/usr/sbin:/sbin
L=/Users/Shared/unixnu-autologin-fix.log
say() { echo "$(date -u '+%Y-%m-%dT%H:%M:%SZ') unlock: $*" >> "$L" 2>/dev/null; }
P=/Library/Preferences/com.apple.loginwindow
U=/Users/uke
UH="$U/Library/Preferences"
mkdir -p "$UH" "$UH/ByHost" 2>/dev/null
changed=0

say "start; host=$(defaults read "$P" 2>/dev/null | tr '\n' ' ') panic=$(ls -ld /var/db/PanicReporter/current.panic 2>/dev/null)"

# ---- 1. host loginwindow plist: autoLoginUser + unlocked auto-login ----
if [ "$(defaults read "$P" autoLoginUser 2>/dev/null)" != "uke" ]; then
  for n in 1 2 3 4 5; do defaults write "$P" autoLoginUser -string uke 2>/dev/null && break; sleep 1; done
  say "wrote autoLoginUser=uke"
fi
v=$(defaults read "$P" autoLoginUserScreenLocked 2>/dev/null)
if [ "$v" != "0" ] && [ "$v" != "false" ] && [ "$v" != "NO" ]; then
  for n in 1 2 3 4 5; do defaults write "$P" autoLoginUserScreenLocked -bool false 2>/dev/null && { changed=1; break; }; sleep 1; done
  say "wrote host autoLoginUserScreenLocked=false (was '${v:-missing}')"
else
  say "host autoLoginUserScreenLocked already false ('$v')"
fi
p=$(defaults read "$P" lastLoginPanic 2>/dev/null)
if [ -n "$p" ]; then defaults delete "$P" lastLoginPanic 2>/dev/null && { changed=1; say "deleted host lastLoginPanic (was '$p')"; }; fi
if [ -e /var/db/PanicReporter ]; then rm -rf /var/db/PanicReporter 2>/dev/null && { changed=1; say "removed /var/db/PanicReporter"; }; fi

# ---- 2. user loginwindow planner: stamps + delete MiniBuddyLaunch ----
# Numeric stamps (cua PR #4027): build = major<<21 | (train-'A')<<16 | daily<<5
# (Lume's OR form; 26C5035r has a 4-digit daily + trailing 'r' that Lume refuses
# to encode: 26<<21|2<<16|5035<<5 = 54687072; fallback values if UAU still says
# new user: 54818144 (arithmetic sum), 54687089/54687090 (+suffix 17/18)).
declare_stamps() {
  LW="$UH/loginwindow"
  defaults write "$LW" BuildVersionStampAsNumber -int 54687072 2>/dev/null
  defaults write "$LW" BuildVersionStampAsString -string "26C5035r" 2>/dev/null
  defaults write "$LW" SystemVersionStampAsNumber -int 453181440 2>/dev/null
  defaults write "$LW" SystemVersionStampAsString -string "27.3" 2>/dev/null
  defaults write "$LW" MiniBuddyLaunchedForBuild -string "26C5035r" 2>/dev/null
  chown 501:20 "$UH/loginwindow.plist" 2>/dev/null
  chmod 600 "$UH/loginwindow.plist" 2>/dev/null
  say "stamps: $(defaults read "$LW" 2>/dev/null | tr '\n' ' ')"
}
declare_stamps
declare_setupassistant() {
  for D in "$UH/com.apple.SetupAssistant" "/Library/Preferences/com.apple.SetupAssistant"; do
    for k in DidSeeAccessibility DidSeeActivationLock DidSeeAppStore DidSeeAppearance DidSeeAppearanceSetup DidSeeApplePaySetup DidSeeAutoUpdatePrompt DidSeeCloudSetup DidSeeLockdownMode DidSeePrivacy DidSeeScreenTime DidSeeSiriSetup DidSeeSyncSetup DidSeeSyncSetup2 DidSeeTermsOfAddress DidSeeTouchIDSetup DidSeeTrueToneSetup DidSeeiCloudLoginForStorageServices; do
      defaults write "$D" "$k" -bool true 2>/dev/null
    done
    defaults write "$D" LastSeenBuddyBuildVersion -string "26C5035r" 2>/dev/null
    defaults write "$D" LastSeenCloudProductVersion -string "27.3" 2>/dev/null
    defaults write "$D" MiniBuddyShouldLaunchToResumeSetup -bool false 2>/dev/null
    defaults write "$D" GestureMovieSeen -string "none" 2>/dev/null
  done
  chown 501:20 "$UH/com.apple.SetupAssistant.plist" 2>/dev/null
  chmod 600 "$UH/com.apple.SetupAssistant.plist" 2>/dev/null
  chown 0:0 "/Library/Preferences/com.apple.SetupAssistant.plist" 2>/dev/null
  chmod 644 "/Library/Preferences/com.apple.SetupAssistant.plist" 2>/dev/null
  say "SetupAssistant user keys: $(defaults read "$UH/com.apple.SetupAssistant" 2>/dev/null | tr '\n' ' ')"
}
declare_setupassistant
drop_minibuddy() {
  for f in "$UH/com.apple.loginwindow.plist" "$UH"/ByHost/com.apple.loginwindow.*.plist; do
    [ -f "$f" ] || continue
    for k in MiniBuddyLaunch MiniBuddyLaunchReason MiniBuddyLaunchCount; do
      /usr/bin/plutil -remove "$k" "$f" >/dev/null 2>&1
    done
    chown 501:20 "$f" 2>/dev/null
  done
  say "MiniBuddyLaunch after delete: $(defaults read "$U/Library/Preferences/com.apple.loginwindow" MiniBuddyLaunch 2>&1 | head -1)"
}
drop_minibuddy

# ---- 3. user screensaver: no password after sleep/idle ----
SS="$UH/com.apple.screensaver"
defaults write "$SS" askForPassword -bool false 2>/dev/null
defaults write "$SS" askForPasswordDelay -float 0 2>/dev/null
defaults write "$SS" idleTime -int 0 2>/dev/null
defaults write "$SS" tokenRemovalAction -int 0 2>/dev/null
chown 501:20 "$UH/com.apple.screensaver.plist" 2>/dev/null
say "screensaver: $(defaults read "$SS" 2>/dev/null | tr '\n' ' ')"

# ---- 4. ensure .skipbuddy, keep panel awake ----
if id uke >/dev/null 2>&1; then
  touch "$U/.skipbuddy" 2>/dev/null; chown 501:20 "$U/.skipbuddy" 2>/dev/null; chmod 644 "$U/.skipbuddy" 2>/dev/null
  say "skipbuddy=$(ls -l "$U/.skipbuddy" 2>/dev/null)"
fi
pmset -a displaysleep 0 disksleep 0 sleep 0 >/dev/null 2>&1
say "pmset rc=$?"

# ---- 5. restart loginwindow if it already read stale host state ----
if [ "$changed" = "1" ]; then
  if pgrep -x loginwindow >/dev/null 2>&1 && ! pgrep -x Dock >/dev/null 2>&1; then
    killall -TERM loginwindow 2>/dev/null
    say "sent SIGTERM to loginwindow; re-applying host keys + stamps + MiniBuddy delete"
    sleep 1
    defaults write "$P" autoLoginUserScreenLocked -bool false 2>/dev/null
    defaults delete "$P" lastLoginPanic 2>/dev/null
    rm -rf /var/db/PanicReporter 2>/dev/null
    declare_stamps
    declare_setupassistant
    drop_minibuddy
    say "re-applied; lastLoginPanic=$(defaults read "$P" lastLoginPanic 2>/dev/null)"
  else
    say "loginwindow not up yet or session already up; no restart needed"
  fi
fi

say "done; host=$(defaults read "$P" 2>/dev/null | tr '\n' ' ')"
exit 0
