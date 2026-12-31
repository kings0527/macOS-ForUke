# t5-scout — seed-fix recipe for 7035g (auto-login → visible desktop)

Status: read-only research; **not run**. Everything below is a proposal for the lead to execute.
Basis: `t5-scout-report.md` in this directory. Short version:

- **PRIMARY (t3-seam's Decisive find, see `t3-seam-seed-login.md`):** offline account home has **no `~/Library/Preferences/loginwindow.plist` last-login stamp**. 7035e `clean-boot-7035e-only.log:1849` at 107.77 s: `AMFI … com.apple.ScreenTimeUAUTool` (UserAccountUpdater plugin); loginwindow waits on UAU, Dock/Finder never launch, Installer Progress bar stays. trycua/cua PR #4027: macOS 27 MacBuddyX treats the offline account as a new user → MiniBuddy reason 13 holds the session; stamp the four keys to prevent it. `.skipbuddy` suppresses visible MiniBuddy but not UAU.
- **ALSO REQUIRED:** 12-31 seed (`f446d4d1`) `/Library/Preferences/com.apple.loginwindow.plist` = `{'autoLoginUser': 'uke'}` → **no `autoLoginUserScreenLocked=false`** (upstream UniXNU PR #275: auto-login otherwise stays behind the lock screen; omxterm #797 macOS 27.0.1: flipping only this Boolean fixes unlocked Aqua; OmniWM #1135; flutter #166011).
- User template ships `~/Library/Preferences/com.apple.screensaver.plist` = `{askForPassword: 1, askForPasswordDelay: 300.0}` → after sleep/idle the session relocks (omxterm #797 comment). Set `askForPassword=false`, `idleTime=0`.
- Optional belt-and-braces: a root LaunchDaemon placed on Data **by the seed** (`/Library/LaunchDaemons/…`, written after `link_template_files`) that waits for the GUI session, dumps `ps`/console state to `/dev/console` and `/private/var/log`, disables sleep/screensaver as the user, and runs `pkill -9 -x "Installer Progress"` (HemantKArya/WSM #2 / PR #4: level-994 curtain; `pkill -9 -x "Installer Progress"` reveals the desktop; xhyper notes 2048/2066 show the same intermediate state).
- **Do not** try upstream `scripts/make-macos-autologin-addon.py` as-is: on uke macOS 27.3 the addon's `Library/LaunchDaemons` are **not mounted** (`macos-addon-sbin.patch`: “The iPadOS addon's launchd jobs and wallpapers are not mounted”; 7035c/e `UKE GPU3: M a5.0/0.ffffffff` = addon2 stage 0 / status -1). The seed is the only injection point.

---

## 1. Patch the seed build in the fork workflow (one edit, no core changes)

File: `kings0527/uke-macos-build` `.github/workflows/build-data-seed.yml`, step “Build the macOS Data seed”, **right before** the `sudo python3 scripts/make-macos-data-seed.py …` line (current SHA `1921de2` added the `EXTRA=(…)` block just above it). Insert:

```bash
          # --- 7035g experiment: unlocked auto-login + no MiniBuddy + no screensaver lock ---
          python3 - <<'PY'
          from pathlib import Path
          p = Path('scripts/make-macos-data-seed.py')
          s = p.read_text()

          # 1) autoLoginUserScreenLocked=false (UniXNU PR #275; omxterm #797 on macOS 27.0.1)
          old = "    prefs['autoLoginUser'] = name\n"
          new = ("    prefs['autoLoginUser'] = name\n"
                 "    prefs['autoLoginUserScreenLocked'] = False\n")
          assert old in s, 'autoLogin anchor missing'
          s = s.replace(old, new, 1)

          # 2) screensaver: no password after sleep/screensaver, no idle screensaver
          #    + 3) macOS 27 offline-account last-login stamp (trycua/cua PR #4027)
          old = "    (home / '.skipbuddy').touch()\n"
          new = (
              "    (home / '.skipbuddy').touch()\n"
              "    (home / 'Library/Preferences/com.apple.screensaver.plist').write_bytes(plistlib.dumps(\n"
              "        {'askForPassword': False, 'askForPasswordDelay': 0.0, 'tokenRemovalAction': 0, 'idleTime': 0},\n"
              "        fmt=plistlib.FMT_BINARY))\n"
              "    # Target OS: macOS 27.3, build 26C5035r. Stamps: build = major<<21|(train-'A')<<16|daily<<5,\n"
              "    # version = major<<24|minor<<16|patch<<8 (trycua/cua PR #4027, libs/lume MacOSOfflineSetupPatcher.swift).\n"
              "    (home / 'Library/Preferences/loginwindow.plist').write_bytes(plistlib.dumps({\n"
              "        'BuildVersionStampAsNumber': (26 << 21) | (2 << 16) | (5035 << 5),\n"
              "        'BuildVersionStampAsString': '26C5035r',\n"
              "        'SystemVersionStampAsNumber': (27 << 24) | (3 << 16) | (0 << 8),\n"
              "        'SystemVersionStampAsString': '27.3',\n"
              "    }, fmt=plistlib.FMT_BINARY))\n"
          )
          assert old in s, 'add_home anchor missing'
          s = s.replace(old, new, 1)
          p.write_text(s)
          print('patched: autoLoginUserScreenLocked=false, screensaver unlock, loginwindow last-login stamps')
          PY
```

Notes:
- Both anchors exist in the `TongHuaQWQ/UniXNU@macos` script the workflow checks out (local copy `gh-repos/UniXNU-core/scripts/make-macos-data-seed.py:247-252`, `:205-215`); the inserted writes happen **before** `chown -R uid:gid home` in `add_home`, so ownership is fixed automatically.
- Stamps are hard-coded for `27.3 (26C5035r)`: `SystemVersionStampAsNumber=453,181,440`, `BuildVersionStampAsNumber=54,818,144` (base). **Caveat:** `26C5035r` has trailing letter `r`; trycua/cua PR #4027 rejects trailing-letter builds as unverified. t3-seam suggests trial order `54,818,144 → 54,818,161 → 54,818,162` (low 5 spare bits may hold the suffix, `r`=17 or 18). If UAU still runs (`ScreenTimeUAUTool` still immediate? Dock/Finder absent), bump the number or have the boot-time root daemon (section 2) recompute it from `sw_vers`/`SystemVersion.plist` — and see t3-seam's `t3-seam-seed-login.md` §3 for the fuller stamp/didsee/LastSeen recipe.
- If you prefer not to touch `loginwindow.plist` stamps first, drop block 3; lock fix alone is the primary hypothesis. But stamping is 6 lines and addresses a second verified macOS 27 offline-account failure; keeping both in one CI round avoids a second 20-minute seed build.
- `MiniBuddyLaunch`: do **not** write `=false`. cua-suppress.sh: loginwindow checks key **existence** in the user's `com.apple.loginwindow` domain; `0` and `1` both arm MiniBuddy, absence is what disables it. Our seed has 0 occurrences and home+template `.skipbuddy`; keep it that way.

## 2. Optional: root LaunchDaemon from the seed (belt-and-braces + disambiguation + diagnostics)

Upstream PR #275 uses an addon LaunchDaemon; that does not run on uke (see above). The Data seed ships `/Library/LaunchDaemons` via the `/Library` firmlink; write real files **after** `link_template_files` — `add_auto_login()` runs after it, so appending this to the end of `add_auto_login()` works (in the same workflow patch, e.g. add a third replacement). This job runs as root at boot, **before** loginwindow finishes, and:

1. waits for the GUI session (`WindowManager` / `Dock` / `NotificationCenter`),
2. logs `ps`, `/dev/console` owner and loginwindow prefs,
3. `pmset -a displaysleep 0 sleep 0`, user `defaults -currentHost write com.apple.screensaver idleTime -int 0`,
4. `pkill -9 -x "Installer Progress"` (WSM #2 / PR #4), logs `ps` again.

```bash
          python3 - <<'PY'
          from pathlib import Path
          p = Path('scripts/make-macos-data-seed.py')
          s = p.read_text()

          DAEMON = r'''
          org.uke.autologin-fix = ''' + "'''" + r'''
          #!/bin/sh
          # root, RunAtLoad, from the Data seed's /Library/LaunchDaemons (macOS: addon LaunchDaemons are not mounted)
          LOG=/private/var/log/uke-autologin-fix.log
          exec >>"$LOG" 2>&1
          echo "=== uke-autologin-fix $(date) ==="
          USER_NAME=$(/usr/bin/defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>/dev/null)
          echo "user=$USER_NAME"
          i=0
          while [ $i -lt 120 ]; do
            if /usr/bin/pgrep -x WindowManager >/dev/null 2>&1 || /usr/bin/pgrep -x Dock >/dev/null 2>&1 || /usr/bin/pgrep -x NotificationCenter >/dev/null 2>&1; then break; fi
            /bin/sleep 2; i=$((i+1))
          done
          echo "wait loop ended i=$i"
          /bin/ps -axo pid,ppid,user,etime,comm | /usr/bin/grep -E 'loginwindow|WindowServer|Finder|Dock|Setup Assistant|Installer Progress|SecurityAgent|WindowManager|WallpaperAgent' | /usr/bin/grep -v grep
          echo "console: $(/usr/bin/stat -f '%Su %u' /dev/console 2>&1)"
          /usr/bin/defaults read /Library/Preferences/com.apple.loginwindow 2>&1
          /usr/bin/pmset -a displaysleep 0 sleep 0 2>&1
          uid=$(/usr/bin/id -u "$USER_NAME" 2>/dev/null)
          [ -n "$uid" ] && /bin/launchctl asuser "$uid" /usr/bin/defaults -currentHost write com.apple.screensaver idleTime -int 0 2>&1
          # WSM #2 / PR #4: Installer Progress sits at SkyLight level 994; kill it and see what is behind.
          /usr/bin/pkill -9 -x "Installer Progress"; echo "pkill Installer Progress rc=$?"
          /bin/sleep 8
          echo "--- after kill ---"
          /bin/ps -axo pid,ppid,user,etime,comm | /usr/bin/grep -E 'loginwindow|WindowServer|Finder|Dock|Setup Assistant|Installer Progress|SecurityAgent|WindowManager|WallpaperAgent' | /usr/bin/grep -v grep
          /usr/bin/stat -f '%Su %u' /dev/console 2>&1
          # best-effort mirror to the kernel text console (whether it lands in UKELLOG is unverified)
          /bin/echo "uke-autologin-fix done; see /private/var/log/uke-autologin-fix.log" >/dev/console 2>&1
          exit 0
          ''' + "'''" + r'''
          '''
          old = "    write_root(mount / KCPASSWORD, kcpassword(password), 0o600)\n"
          new = old + (
              "    ld = mount / 'Library/LaunchDaemons'; ld.mkdir(parents=True, exist_ok=True)\n"
              "    sh = mount / 'usr/local/libexec/uke-autologin-fix.sh'; sh.parent.mkdir(parents=True, exist_ok=True)\n"
              "    sh.write_text(DAEMON.split('org.uke.autologin-fix = ',1)[1].split(chr(39)*3,2)[1].lstrip(chr(10))); sh.chmod(0o755); os.chown(sh, 0, 0)\n"
              "    pl = ld / 'org.uke.autologin-fix.plist'\n"
              "    pl.write_bytes(plistlib.dumps({'Label': 'org.uke.autologin-fix', 'RunAtLoad': True,\n"
              "        'ProgramArguments': ['/bin/sh', '/usr/local/libexec/uke-autologin-fix.sh']}, fmt=plistlib.FMT_XML))\n"
              "    os.chown(pl, 0, 0); pl.chmod(0o644)\n"
          )
          ...
          PY
```

(That string-splitting is ugly; simpler and safer is to write two files directly with `write_text` in the workflow shell using `cat > /tmp/...` and patch `add_auto_login` to `shutil.copy` them — pick whichever you find less error-prone. What matters: put `org.uke.autologin-fix.plist` at seed `Library/LaunchDaemons/` and the script at seed `usr/local/libexec/` **after** linking, root-owned, and do not use `/dev/console` as launchd `StandardOutPath`.)

Why this daemon matters even if the plist fix works: if the screen still shows the bar after 7035g boots, `pkill` will reveal **which** state was behind the curtain — desktop (success), lock screen/password prompt (lock not actually cleared → need AKS/acm/sep or another key), or MiniBuddy Setup Assistant (stamp not honoured → adjust stamps). That turns 7035g into a disambiguation experiment, not just a fix.

## 3. Build, repack, flash, read back (exact commands)

1. Edit the fork workflow and push:
   ```bash
   # in kings0527/uke-macos-build clone:
   #   edit .github/workflows/build-data-seed.yml as in §1 (+ §2 if wanted)
   git add .github/workflows/build-data-seed.yml && git commit -m "ci(seed): unlocked auto-login (autoLoginUserScreenLocked=false) + screensaver unlock + macOS 27 last-login stamps" && git push
   ```
2. Dispatch (same inputs as run 52916542728):
   ```bash
   gh workflow run build-data-seed.yml -R kings0527/uke-macos-build \
     -f runner=macos-15 -f skip_setup=true -f user=uke:uke1234 -f auto_login=true \
     -f data_gib=87 -f volume_uuid=BB2462E2-040E-4F82-9C69-CACB7A872551
   gh run list -R kings0527/uke-macos-build --workflow build-data-seed.yml --limit 3
   ```
3. Download + verify:
   ```bash
   gh run download <RUN_ID> -R kings0527/uke-macos-build -n uke-macos-data-seed-87g -D artifacts/seed-7035g
   # unzip → data.dbr; sha256sum; check raw keys:
   #   autoLoginUserScreenLocked must be present; user loginwindow.plist / screensaver plist present
   ```
4. Repack with the **first-boot** args (`data-reset=1 data-fua=1`; `make_autologin_payload.py` defaults to `payload-clean-addon-7035c.img` which has them):
   ```bash
   python tools/make_autologin_payload.py --seed artifacts/seed-7035g/.../data.dbr --tag 7035g
   ```
5. Flash: copy `tools/flash-clean-addon-v2-7035e.ps1` → `tools/flash-clean-addon-v2-7035g.ps1`, replace tag `7035e`→`7035g` (and the log path), run with device in fastboot (battery ≥ 3.6 V, `battery-soc-ok: yes`). This wipes Data again (`data-reset=1` + `data-fua=1`).
6. Observe screen **without pressing power** for ≥ 5 min after loginwindow starts (~46 s boot + ~40 s auth). Then read back `ukelog` as usual.
7. Success criterion: the screen shows the macOS desktop (menu bar/Dock) and does not change back after 10+ min idle or a power-key sleep/wake. Then switch to the daily variant (`make_autologin_payload.py … --daily`, drops `data-reset=1 data-fua=1`) and re-verify persistence on the next boot.

## 4. Verification metrics in the readback

- `UKE GPU2: S` newest opener: after `InstalP0` should become a GUI client that was absent in 7035e (`LanguaP0`-like Setup Assistant, or loginwindow/Dock/Finder/WindowManager); in 7035e the only openers were WindowServer → Instal → iconse → mediaa → VTDeco, and `UKE GPU3: M … o` reached only **o5** (5 accelerator opens: WindowServer, Installer Progress, iconservicesagent, mediaanalysisd, VTDecoderXPCService). If the desktop comes up, expect `o` to grow beyond 5 and a new `S` tag.
- `UKE DISP: validateSwap #1..#16 acc=1 reason=0` at 83.40–83.64 in 7035e already proved `handOffConsole()` ran; handoff is **not** the regression. Do not chase `handOffConsole`.
- `UKE AKS: verify_password sep=0 … rc=kIOReturnUnsupported` (only auto-login boots) will still appear unless `sep=3`+sync is enabled; it is harmless if the lock is off.
- `UKE GPU3: M` heartbeat `d00:0/N` (adrenoprobed) is irrelevant here.
- If the screen still sticks but the seed daemon ran: the `ps` lines in `/private/var/log/uke-autologin-fix.log` and on `/dev/console` (best effort) will show whether `Installer Progress`, `Setup Assistant -MiniBuddyYes`, `SecurityAgent`, `Dock`, `Finder` were alive before/after `pkill`; the user's eyes after `pkill` are the primary signal.

## 5. What NOT to do (evidence-backed)

- Do not spend the next round on V2 7035cd1 → 9ab2d5af / 30-file → 19-file addon: 7035c and 7035e both show `o>0`, `K` markers, no WindowServer crash, `validateSwap` accepted; 12-19 doc's own notes say V2 version was never the first cause (WORKLOG 12-31 14:00). GPU is not the blocker.
- Do not drop `-v -uketextconsole`: 12-19 doc §1.4 says 4/4 instant reboots without it.
- Do not write `MiniBuddyLaunch=false`: existence arms MiniBuddy (cua-suppress.sh).
- Do not rely on addon LaunchDaemons/LaunchAgents/Applications/User Template: not mounted on macOS 27.3 uke (`macos-addon-sbin.patch`).
- Do not go back to Setup Assistant as the primary route unless auto-login cannot be fixed: touch selects language but the “no mouse or trackpad” pane needs a pointer, and GUI password verification depends on `acm=3` (+ `sep=3` with `uke-sep-tool` sync), which current args lack.
