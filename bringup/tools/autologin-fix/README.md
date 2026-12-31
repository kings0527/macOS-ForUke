# Auto-login boot-progress fix (7035g)

Files installed by the GPU addon under Data `/Library/LaunchDaemons` and `/Library/Application Support/UniXNU/AutoLogin/`:

- org.unixnu.autologin-unlocked.plist -> unlock.sh: sets host `autoLoginUserScreenLocked=false`, clears lastLoginPanic/PanicReporter, writes the user's loginwindow last-login stamps (Build 54687072 / System 453181440 / strings 26C5035r, 27.3) and SetupAssistant DidSee*/LastSeen* keys, deletes user MiniBuddyLaunch* (never writes false), disables screensaver lock and sleep, restarts loginwindow if it read stale state.
- org.unixnu.dismiss-installer-progress.plist -> dismiss-installer-progress.sh: waits for WindowManager+WallpaperAgent (+Dock up to 45 s), logs ps/log-show to /Users/Shared/unixnu-autologin-fix.log, then kills "Installer Progress" to reveal the desktop.

Built on 7035f (daily args, seed f446d4d1) + these 4 files + `exec-log=1` (args 997 B), from t4-invert, verified boots to desktop on 2026-12-31 15:44 CST. Flash `vendor_boot_a` only (Data retained) or full `tools/flash-clean-addon-v2-7035g.ps1`.
