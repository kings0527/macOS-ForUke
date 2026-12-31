# t4-invert (Falsifier) — auto-login "stuck at boot progress bar" on uke macOS 27.3

Status: read-only research + a **candidate, not flashed** addon payload built under this
artifacts dir. Goal: get from auto-login to a visible, touchable desktop.

Artifacts produced here
- `out/payload-autofix-7035g.img` — 83,886,080 B, sha256 `ecaa9ed692af2ec880deb8af7a4aadd5ad15ea8373fa1ca55de7624624d9bff6`
- `out/vendor_boot-autofix-7035g.img` — 100,663,296 B (stock layout), sha256 `1872606e607fa9fd788ab640a974e38eacd43dfbb34b77430f59d20cef30eafc`
- `stage/Library/...` (2 LaunchDaemon plists + 2 scripts), `build_candidate.py` (reproducible build from `build/images-clean/payload-clean-addon-7035f.img`, stock `D:\uke-dump\stock\vendor_boot_a.img`; writes only under this dir)
- Prior-boot analysis: `D:\mipad\tools\t4_*.py`; xhyper notes: `../notes-xhyper/`.

---

## 1. Invert: the display/GPU handoff is NOT the failure

7035e vs 7035c, both with clean 12-30 kernel + 30-file addon + `gpu-bundle-system=0`:

| Observation | 7035c (plain 80 GiB seed) | 7035e (87 GiB auto-login seed) |
|---|---|---|
| `UKE DISP: validateSwap` first 16 | all `acc=1 reason=0`, 77.88–123.33 s | all `acc=1 reason=0`, 83.40–83.64 s |
| `kPEDisableScreen 1` (handOffConsole) | 77.88 s | 83.40 s (log 1209–1230) |
| `UKE GPU3: M` opens/closes | o1→o2→o4, never >4 | o1→o2→o4→o5; o>0 |
| `UKE GPU2: S` openers | Window, **Langua**, VTDeco | Window, **Instal**, iconse, mediaa, VTDeco |
| `IASInstallPhaseList` / `IASCurrentInstallPhase` NVRAM | **0 events** | `installd[305]` writes 82.44–83.35 s (log 1180–1232) |
| SecurityAgent / authorizationhost / AKS verify_password | absent | 82.91 s / 83.56 s / 84.61 s (`sep=0` → kIOReturnUnsupported; KeyStoreProbe.cpp:178) |
| Visible UI | Setup Assistant (Language Chooser) at 97.68 s | Apple logo + bar stuck; no Dock/Finder launch lines |

- `UKE DISP: validateSwap #N` prints only the first 16 calls (LegacyDisplayProbe.cpp:263-272);
  `size=0x0 surf=0x0` are the rejection-report fields, not a zero-size swap (same in 7035c).
- `UKE GPU3: M` decodes (GpuPowerProbe.cpp:1332-1338) as `a<addon stage>.<status>/<addon2 stage>.<status> k<kext> s<publish>/<status> r<registered> o<opens>/<busy>/<closes> n<name_reads> d<daemon>:<pid>/<procs>`.
  `a5.0/0.ffffffff` = addon stage 5/OK + addon2 0/-1 (iPadOS addon2 overlay unused on macOS, expected).
- `UKE GPU2: S <proc>P0 x<entries> c<calls> f<inflight+1> l<last sel>/<status> g<free stage> u<forced unmaps>` (GpuPowerProbe.cpp:1360-1372; NativeAdrenoPublish.cpp:74-83).
  `InstalP0 x185 c183` at 83.695 s, `x335 c332 f22` at 85.70 s (method 21 in flight), `x378` 87.89 s, `x380` 89.89 s, then silent.
  `PrelogP0` at the tail of the previous (7035d, plain-seed) boot after sleep/wake = the Prelogin/lock UI, confirming this tag mechanism.

So the screen after 83.4 s is a **userspace Installer Progress window** (the Apple-logo + bar app),
not a frozen kernel progress meter and not a stopped scanout.

## 2. Mechanism pinned from upstream logs

- The ordinary startup bar is drawn by `/System/Library/CoreServices/Installer Progress.app`:
  two-phase ladder `IOKit Boot` 5.46875 % + `loginwindow Boot` 94.53125 %; loginwindow logs
  `ISAP: Done with Phase "loginwindow Boot"`, then the progress app releases its boot windows.
  Source: https://www.ribbonmac.com/guides/mac-stuck-on-loading-screen (27.2.1 26B131, installer log).
- 7035e's IAS writes are exactly this ladder: `IASCurrentInstallPhase` sizes 10 then 16 = `"IOKit Boot"` (10)
  and `"loginwindow Boot"` (16). Installer Progress opens its window at 83.695 s right after the phase switch.
- If loginwindow never stamps `loginwindow Boot` done, Installer Progress stays as a sky-high full-screen
  window. **WSM issue #2 / PR #4** (macOS Tahoe 26.3, 25D125): full-screen Installer Progress window at
  **SkyLight level 994** over the desktop; `pkill -9 -x "Installer Progress"` once the session is up
  reveals the desktop. https://github.com/HemantKArya/WSM/issues/2 , https://github.com/HemantKArya/WSM/pull/4
- **xhyper** (macOS 27 on ARM EL1) saw the identical intermediate state: Dock/Finder/SystemUIServer running,
  Dock `content_visible=false`, Installer Progress still visible, screenshot still Apple bar (doc 2048);
  at 18:50:07 Dock became visible and "Installer Progress 退出屏幕列表" (doc 2066). Notes downloaded to
  `../notes-xhyper/`. https://gitee.com/gueeos-lite/xhyper/blob/mac/doc/commit_doc/2066-2026-11-24-visible-dock-and-native-keyboard-interaction.md
- **Why does loginwindow not finish?** Four independent, documented blockades; the offline auto-login seed
  carries none of the cures:
  1. `autoLoginUserScreenLocked` — sticky lock key in `/Library/Preferences/com.apple.loginwindow`
     ("once the screen has been locked before a shutdown" auto-login comes up on the lock screen;
     "Setting it false brings the desktop back": anathema `PROGRESS.md`; UniXNU PR #275
     `scripts/make-macos-autologin-addon.py:54-58` — "clears autoLoginUserScreenLocked, which otherwise
     leaves an automatically logged-in account behind the lock screen", validated on sheng 180 s boot;
     sheng docs "autoLoginUserScreenLocked=false and MiniBuddyLaunch=false").
     Our seed's host plist = `{autoLoginUser: uke}` only (raw bplist at data.dbr offset 430236; t2-probe
     APFS unpack confirms).
  2. **macOS 27 offline account → MiniBuddy reason 13** (trycua/cua PR #4027): no last-login record in
     `~/Library/Preferences/loginwindow.plist` → UserAccountUpdater "previous version: none" → new user →
     MacBuddyX schedules Setup Assistant `-MiniBuddyYes` (Accessibility → Apple Account), and
     `MiniBuddyLaunch` stays set until clicked through. Fix: write the 4 stamps
     (`BuildVersionStampAsNumber/AsString`, `SystemVersionStampAsNumber/AsString`).
     Our 7035e shows its helper `ScreenTimeUAUTool` at 107.77 s (log 1849) and **no Dock/Finder** after.
     https://github.com/trycua/cua/pull/4027 (closed unmerged; root cause taken from a real 27.0 unified log).
     Numeric encoding: build `major<<21 | (train-'A')<<16 | daily<<5` (OR; 26A428 → 54,539,648);
     version `major<<24 | minor<<16 | patch<<8` (27.0 → 452,984,832; 27.3 → 453,181,440).
     26C5035r has a 4-digit daily + trailing `r`, which Lume refuses to guess:
     26<<21|2<<16|5035<<5 = **54,687,072** (OR, t5/t3 consistent); arithmetic sum = 54,818,144;
     suffix 17/18 candidates 54,687,089/90. Trial order after 54,687,072: 54,818,144 → 54,687,089 → 54,687,090.
     MiniBuddyLaunch: loginwindow checks key **existence**; `false` still arms it (cua
     `suppress-setup-assistant.sh`; `reims guest-minibuddy-off.sh`) → delete, never write false.
  3. **False panic**: `/var/db/PanicReporter/current.panic` or `lastLoginPanic` in the host loginwindow plist
     makes loginwindow think the last start was a panic: it shows the "restarted because of a problem" (TAL)
     window and aborts the progress handshake, leaving Installer Progress hung in the foreground
     (exrector/lost-porting `lost-porting.md` 2026-10-29 entries; any forced/button reboot sets it again).
     7035e had "一直重启" first and the user power-cycled at 142.56 s → plausible.
  4. Screensaver template `askForPassword=1 / 300 s` relocks after sleep/idle (user template per t5-scout).
- 12-19 doc discrepancy: the old 12-25 addon (18 files in `artifacts/addon/gpuaddon-macos27.bin`; 25 files in
  12-26 `images-macos-27.3-uke*.zip`) has no autologin daemon and `artifacts/seed/data.dbr` (6d75b124, 7035d)
  is a **plain** seed (no autoLoginUser/.AppleSetupDone/.skipbuddy/kcpassword; verified by raw scan). So
  12-19's 19-file addon/seed state cannot be reconstructed here; no evidence of a GPU/display regression.

## 3. Addon `Library/` → Data `/Library` dispute (resolved)

t5/t1/t3 argued addon launchd jobs are inert because of `macos-addon-sbin.patch:31-33` ("iPadOS addon's
launchd jobs and wallpapers are not mounted") and `UKE GPU3 M a5.0/0.ffffffff`. That reads the old comment
and the iPadOS addon2 counter. The clean 12-30 kernel actually writes addon `Library/` files into Data `/Library`:

- `gh-repos/UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch:93-100`:
  `bundle_file` → `"/Library/%s"`; `library_file` (name starts `Library/`) → `"/%s"` (= `/Library/...`);
  else `"/private/var/ngpu/%s"`; `file_ctx = vfs_context_kernel()` for Library files.
- Built kernel `artifacts/uke128-clean/extracted/kernel.macho` @2671082–2671140 string pool:
  `GPUBundles/` `Library/` `/Library/%s` `/%s` `/private/var/ngpu/%s` `UKE GPU addon: stage=%d files=%d bytes=%llu error=%d`;
  `/private/var/ngpu/addons` and `/private/var/ngpu/daemons` do not exist in the kernel (-1) — only the iPadOS
  addon2 overlay is absent. t6-spine independently confirmed (pulse #11).
- Corroboration: 7035e L143.51 `siriknowledged(498) deny(1) file-read-data /private/var/ngpu/Applications/Shader Cache.app`
  = Spotlight following the `/Applications/Shader Cache.app` symlink created by addon daemon
  `org.unixnu.shader-cache.install`.
- Upstream PR #275's validated sheng auto-login is itself an addon `Library/LaunchDaemons/org.unixnu.autologin.plist`
  + `Library/Application Support/UniXNU/AutoLogin/install.sh` on the same UniXNU macOS profile.
- Timing caveat: `build-boot-runtime.py:376` says a `/Library/LaunchDaemons` job "starts only when loginwindow
  has launched"; unlock.sh therefore restarts loginwindow when it changed host state while loginwindow is
  already running and Dock is not up. exec-log=1 in 7035g proves whether the daemons ran.

## 4. Candidate 7035g (not flashed)

Base: `build/images-clean/payload-clean-addon-7035f.img` (7035f daily args 986 B, seed f446d4d1, no data-reset).
Changes: addon 30→34 files; args + `exec-log=1` → 997 B (≤1000; kernel has macos-exec-log.patch).

- `Library/LaunchDaemons/org.unixnu.autologin-unlocked.plist` → `unlock.sh`
  1. host `/Library/Preferences/com.apple.loginwindow`: `autoLoginUser=uke`, `autoLoginUserScreenLocked=false`,
     delete `lastLoginPanic`; `rm -rf /var/db/PanicReporter`.
  2. user `~/Library/Preferences/loginwindow.plist`: `BuildVersionStampAsNumber=54687072`,
     `BuildVersionStampAsString=26C5035r`, `SystemVersionStampAsNumber=453181440`,
     `SystemVersionStampAsString=27.3`, `MiniBuddyLaunchedForBuild=26C5035r` (owner 501:20, 0600).
  3. user + system `com.apple.SetupAssistant.plist`: 18 `DidSee*=true`, `LastSeenBuddyBuildVersion=26C5035r`,
     `LastSeenCloudProductVersion=27.3`, `MiniBuddyShouldLaunchToResumeSetup=false`, `GestureMovieSeen=none`.
  4. delete `MiniBuddyLaunch`/`MiniBuddyLaunchReason`/`MiniBuddyLaunchCount` from user
     `com.apple.loginwindow.plist` + ByHost copies via `plutil -remove` (never write it false).
  5. user `com.apple.screensaver`: `askForPassword=false`, `askForPasswordDelay=0`, `idleTime=0`,
     `tokenRemovalAction=0`; ensure `~/.skipbuddy`; `pmset -a displaysleep 0 disksleep 0 sleep 0`.
  6. if host state changed and loginwindow already running and no Dock: `killall -TERM loginwindow`, sleep 1,
     re-apply 1–4. Logs pre/post state to `/Users/Shared/unixnu-autologin-fix.log`.
- `Library/LaunchDaemons/org.unixnu.dismiss-installer-progress.plist` → `dismiss-installer-progress.sh`
  waits for `WindowManager`+`WallpaperAgent` (102.0/102.9 s in 7035e), waits for `Dock` up to 45 s, +5 s;
  dumps `log show --last 4m` (UAU Session / MiniBuddy / ISAP / Done with Phase / Progress / screenWasLocked /
  panic / TAL) + `ps` + `/dev/console` owner to the same log; then `pkill -9 -x "Installer Progress"` +
  full-path/killall fallbacks, twice 6 s apart (WSM #2/PR #4).
- Not changed: kernel, boot_a, UEFI, seed, trustcache, GPU bundle, args other than `exec-log=1`.

## 5. Experiment (fast; ~3 min flash+boot vs 20 min seed CI)

```
fastboot flash vendor_boot_a "<artifacts>/t4-autologin-fix/out/vendor_boot-autofix-7035g.img"
fastboot set_active a && fastboot reboot
```
(keep 7035f boot_a and existing Data; do NOT pass data-reset; wait ≥5 min without pressing power).
Then read back ukelog as usual. Scoring:
- **Desktop (menu bar/Dock) visible, stays after idle/sleep** → fixed. Record whether it appeared before or at
  the dismiss kill (~150 s); read `/Users/Shared/unixnu-autologin-fix.log` if Data readable for which key was set.
- **Progress bar disappears but lock screen / password field** → host lock key cleared too late or not honored;
  check exec-log for unlock.sh and loginwindow restart; next try seed rebuild (below) / `Prelogin` UI.
- **Setup Assistant / MiniBuddy appears** → UAU still saw new user: stamps encoding wrong or MiniBuddyLaunch
  races; try next stamp numbers (54,818,144 → 54,687,089 → 54,687,090) or seed rebuild with stamps.
- **Still progress bar, log file absent** → addon daemons did not run; go seed injection (t5 recipe §1/§2).
- **Still progress bar, log file present with Installer Progress respawned** → adjust dismiss timing/second pass.

Readback indicators:
- `exec-log=1` lines: `/Library/LaunchDaemons/org.unixnu.autologin-unlocked.plist`/`unlock.sh`, `defaults`,
  `plutil`, `pkill`, `killall`, `dismiss-installer-progress.sh`; plus `ScreenTimeUAUTool`/`UserAccountUpdater`,
  `Setup Assistant -MiniBuddyYes`, `Installer Progress`, `Dock`, `Finder` execs/exits.
- `UKE GPU2: S` new tags (Dock/Finder/Prelogin) after ~150 s; `UKE GPU3: M` o/closes changes when Installer
  Progress connection dies; `UKE DISP: validateSwap` count is capped at 16 so not informative beyond.
- `log show` lines captured by dismiss.sh: `UAU Session: -(-)->...` vs `...->27.3(26C5035r)`;
  `MiniBuddyLaunch pref is set` vs `NOT set`; `ISAP: Done with Phase "loginwindow Boot"`.

## 6. Durable follow-up (seed 7035h, parallel CI)

Patch seed build `make-macos-data-seed.py` (fork `kings0527/uke-macos-build` workflow; t5-scout recipe has
the exact patch): `add_auto_login`: `prefs['autoLoginUserScreenLocked']=False`; `add_home`: screensaver
`askForPassword=False, askForPasswordDelay=0, idleTime=0`, user `loginwindow.plist` stamps; optionally seed
`/Library/LaunchDaemons/org.uke.autologin-fix.plist` + script (with same logic as unlock.sh+dismiss.sh) because
seed-written files at real Data `/Library/LaunchDaemons` are guaranteed loaded. Dispatch 87 GiB, same
`--skip-setup --user uke:uke1234 --auto-login`, flash with `data-reset=1 data-fua=1` once (`7035g`),
then daily. Keep `exec-log=1`.

Not recommended: GPU/bundle/addon version rollback or simplifying to 19 files (7035c/e both have o>0,
no WS crash, accepted swaps); removing `-v -uketextconsole` (12-19 doc §1.4: 4/4 instant reboots); writing
`MiniBuddyLaunch=false`.
