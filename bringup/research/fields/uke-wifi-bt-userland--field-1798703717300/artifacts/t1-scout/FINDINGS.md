# t1-scout findings — Wi-Fi/BT userland archaeology (2026-12-31 16:15 CST)

Read-only investigation. No device/files changed. All reusable outputs are in this directory
(`…\field-1798703717300\artifacts\t1-scout\`). Peer results (t2/t3/t4/t5/t6) are cited by artifact path.

## 0. Bottom line

1. **There is a ready-to-use macOS 27.3 supplicant userland artifact, but "latest" is the wrong one.**
   - Use **`wifi-userland` run 46415350456 (artifact 15376153898, 2,006,566 B, 2026-11-30 12:06 UTC,
     branch `wifi-userland-ci`, head 6b74569bf2fc)**. Its supplicant is **target macos27**, driver commit
     `384c899ce44b7cf204321810c96daf0e8788d85f`, 792,960 B, sha256
     `25bb6aa37d497f8c3bae2d88454800b406d3167d1b7a7418193724e4b864166e`,
     CDHash `54313832c5dec7ecd33c58adaa7bfc96968abaae` (same CDHash as the Nov-28 artifact t5 downloaded
     and as t4's appended trustcache entry).
   - Do **not** use run 46283301179 / artifact 15319375278 (`uke-wifi-supplicant`, Nov-29): its report says
     `target: ios27`, driver `28de7b91…`, 792,400 B, CDHash `357a2f7e67c24f9205e35df45abeb3a2d4e43430`
     — different binary, not the one matched by the macos27 trust/cache work.
   - Download (PowerShell `>` corrupts the zip; use `gh run download`):
     `gh run download 46415350456 -R TongHuaQWQ/UniXNU-uke-macOS -n wifi-userland -D <dir>`
   - Extracted copy here: `wifi-userland\` (bin, etc, daemons, xpc, stock, reports).

2. **Root cause link is proven (peer t3) and the root image matches the artifact's stock cache exactly.**
   - Root image `/System/Library/xpc/launchd.plist` sha256 = `9cbf4c2c…0430fe` (2,663,127 B),
     `.sig` = `79777ce9…1c943f` (21,133 B) — byte-identical to the artifact's `stock/launchd.plist(.sig)`.
     Root cache has **0** `org.unixnu` occurrences. Root image has **no** `unixnu-wpa_supplicant`, no
     `unixnu-*`, no `absentd`.
   - t3: clean 7035e log has zero `UKE WIFI AHB: control connect entry` / `UKE WIFI CTL:` lines;
     `nw_cfg80211_event_send()` returns `NW_CONTROL_NOT_READY` until a root client (`wpa_supplicant`) connects
     and sets `owner`; scan requests queue but never run → `scans=0`.
   - t3 also noted local current driver header (`nw_control.h` sha a76f9ecb, 5818 B) vs artifact's header
     (c895836c, 5610 B) differ only by additive AUTH attrs; wire compatibility is being checked by t3/t2.

3. **Do not rebuild root, do not rebuild the kernel for the minimal fix.** The current clean 12-30 kernel
   does *not* implement the old `wifi-bin`/`xpc`/`daemons` overmounts, so the official 46415350456 `xpc/`
   cache and `/usr/libexec` path cannot be installed as-is. But the *same* kernel already provides a simpler
   route that needs only addon entries + one trustcache CDHash:
   - addon `sbin/unixnu-wpa_supplicant` → `/private/var/ngpu/sbin/…` and union-mounted over `/usr/sbin`
   - addon `etc/wifi/wpa_supplicant.conf` → `/private/var/ngpu/etc/wifi/wpa_supplicant.conf`
   - addon `Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` → Data `/Library/LaunchDaemons/…`
   - job's `ProgramArguments[0]` must be **`/usr/sbin/unixnu-wpa_supplicant`** (not `/usr/libexec/...`).
   This is what t2/t6's candidates 7035h / 7035h-spine / 7035i / 7035i-spine already build; my evidence below
   confirms the `/usr/sbin` union is real and persistent on this clean kernel.

4. **Bluetooth: `bluetooth=1` is expected safe on the clean 12-30 kernel; the 7035g payload has no
   `bluetooth` token at all (not `bluetooth=0`).** Add `bluetooth=1` → 997+12 = 1009 B, fits
   `DarwinBoot.c` `CommandLine[1024]`. The fork board.toml CI has a stricter `kernel_args <= 1000` assert,
   so a board.toml-based rebuild must trim ≥9 B. BT addon files are already present; kernel contains the
   12-28 fix symbol `_qbt_geni_set_tx_cts` and waits for addon stage before powering WCN6750.

---

## 1. Workflow / artifact archaeology

Local `D:\mipad\gh-repos\UniXNU-uke-macOS` is a single-commit squash (`087311a`, `git rev-list --all --count` = 1),
so all history lives on GitHub. The Actions API still lists workflows whose files are gone from `main`.
Workflow YAMLs were fetched from their CI branches (saved here):

| Workflow | Actions id | File / branch | Runs | Result |
|---|---|---|---|---|
| build-wifi-full | 435620209 | `.github/workflows/build-wifi-full.yml` @ `wifi-full-ci` | 3 (#1–#3, Nov 30) | **all failure**; uploads `wifi-full-kernel` with `if: always` |
| build-wifi-module | 435619026 | `build-wifi-module.yml` @ `wifi-module-ci` | 5 (#1–#5, Nov 30) | **all failure** |
| build-uke-wifi-supplicant-macos | 433563821 | `build-wifi-supplicant-macos.yml` @ `wifi-ci-supplicant` | 4 | #1 success 46129251755 (Nov 28, `uke-wifi-supplicant-macos`, artifact 15256683236, 335,392 B zip); #2 fail 46281881892; #3 success 46282167392 (artifact 15318552557, 388,026 B); #4 success 46283301179 (artifact 15319375278, 332,556 B, **ios27 target**) |
| build-wifi-userland | 435619089 | `build-wifi-userland.yml` @ `wifi-userland-ci` | 2 | #1 fail 46414856947; **#2 success 46415350456** (artifact **15376153898**, 2,006,566 B) |

Branches (all in `TongHuaQWQ/UniXNU-uke-macOS` and mirrored in fork `kings0527/macOS-ForUke`):
`wifi-full-ci`, `wifi-module-ci`, `wifi-userland-ci`, `wifi-ci-supplicant`.

### What each workflow does (from the YAMLs saved here)
- `build-wifi-userland.yml`: checks out `TongHuaQWQ/UniXNU@macos`, `Allenwdk/UniXNU-uke@55909f42…`,
  copies `build-wifi-userspace.py`, `build-icon-service-cache.py`, `build-wifi-launchd-cache-macos.py` from
  official uke, patches `choices=('ios27',)` → `('ios27','macos27')`, runs
  `build-wifi-userspace.py wifi macos27 --binary wifi/unixnu-wpa_supplicant --expect-cdhash 54313832…`,
  then `build-wifi-launchd-cache-macos.py --source wifi/stock/launchd.plist --signature wifi/stock/launchd.plist.sig
  --daemons wifi/daemons --output wifi/xpc`, uploads `macOS-ForUke/wifi` as **`wifi-userland`**.
- `build-wifi-supplicant-macos.yml`: builds Ath12kWifi `userspace/` on macOS (`--target ios` in the
  workflow; the `macos27` target is what run 46129251755's report shows — workflow dispatch/rev differences),
  codesigns ad-hoc with `--pagesize 4096 --identifier org.unixnu.wifi.supplicant`, entitlements
  `com.apple.private.security.no-container`, uploads `uke-wifi-supplicant` (+ `entitlements.plist`,
  `supplicant-report.json`). Its report records the exact driver commit and adapter file hashes.
- `build-wifi-full.yml` (all fail): old-branch full kernel with official driver + local Wi-Fi mounts;
  `build-wifi-module.yml` (all fail): driver archive build on macOS. Neither produced a usable artifact;
  do not wait on them.

### `wifi-userland` artifact contents (verified locally)
```
bin/unixnu-wpa_supplicant                 792960 B  sha256 25bb6aa3…4166e  cdhash 54313832…abaae  (0755)
etc/wifi/wpa_supplicant.conf                  67 B  "# Networks arrive ...\nap_scan=1\n"
daemons/org.unixnu.wifi.supplicant.plist     891 B  Label org.unixnu.wifi.supplicant,
                                                     ProgramArguments [/usr/libexec/unixnu-wpa_supplicant,-Dsheng,-ien0,
                                                     -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf,-q],
                                                     RunAtLoad, KeepAlive, root, Interactive,
                                                     logs /var/log/unixnu-wifi.log
xpc/launchd.plist                        1593481 B  sha256 2b188022…39ef25  cdhash ea563933…e590
                                                     (927 jobs; original 926; added key
                                                     /System/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist)
xpc/launchd.plist.sig                      12714 B  sha256 73176651…395fdd  (ad-hoc detached codesign, id org.unixnu.wifi.launchd-cache)
stock/launchd.plist                      2663127 B  sha256 9cbf4c2c…0430fe  == root image cache
stock/launchd.plist.sig                    21133 B  sha256 79777ce9…1c943f  == root image sig
report.json, supplicant-report.json, xpc/cache-report.json
```
`report.json`: `built:true target:macos27 cdhash:54313832… bytes:792960 sha256:25bb6aa3… launch_method:"direct system service (upstream)"`.
The supplicant is `arm64e-apple-macos27.0` (SDK MacOSX26.5, Xcode 26.6; see `supplicant-report.json`),
built from driver `384c899c…`; `authentication_algorithms_modified:false`.

Official build scripts fetched for reference: `official-build-wifi-userspace.py`,
`official-build-wifi-launchd-cache-macos.py`, `official-build-icon-service-cache.py`.

### The `wifi-full-ci` branch kernel patches (not in `main`)
`patches/xnu/series` on `wifi-full-ci` includes (main series has **none** of these):
- `uke-wifi-mounts.patch`: adds optional `wifi-only=1`; union-mounts
  `/private/var/ngpu/addons`→`/System/Library/Extensions`,
  `/private/var/ngpu/daemons`→`/System/Library/LaunchDaemons` (always),
  `/private/var/ngpu/wifi-bin`→`/usr/libexec`,
  `/private/var/ngpu/xpc`→`/System/Library/xpc`.
- `uke-wifi-launch-facts.patch`: prints `UKE WIFI LAUNCH: name=… cdhash=… mount=… fs=… on=…` for
  `unixnu-wpa_supplicant`, `launchd_cache_loader`, WebKit, Safari, Preferences, iconservicesagent.
- `uke-wifi-association-event.patch`: allows 540-byte 24A446 association vendor events (mcluster mbufs).
These are from Nov 30 (old base) and the branch's full-kernel CI never passed. **Current clean 12-30 kernel
binary has 0 hits for `UKE WIFI BIN`, `UKE WIFI XPC`, `wifi-bin`, `wifi-only`, `unixnu-wpa_supplicant`,
`/System/Library/xpc`, `/private/var/ngpu/xpc`, `/private/var/ngpu/daemons`, `launchd_cache_loader`**, so
the official overmount design is not present. (Clean kernel *does* have `UKE WIFI NET/DIAG/STATS` and
`/private/var/ngpu` addon strings.)

---

## 2. What the clean 12-30 kernel actually supports (addon route)

From `D:\mipad\tmp-wifisrc` (TongHuaQWQ/UniXNU@macos, matching package manifest core `daafee36…`) patches:
`profiles/os/macos-27.3-uke/patches/xnu-12377/macos-addon-sbin.patch` adds
`native_owner_macos_addon_sbin()`, called from `native_owner_macos_data_prepare()` **after** Data is mounted
at `/System/Volumes/Data` and firmlinks are set. It does:
- `native_cryptex_os_bind(..., "/private/var/ngpu/lib", "/usr/lib", MNT_UNION)`
- `native_cryptex_os_bind(..., "/private/var/ngpu/sbin", "/usr/sbin", MNT_UNION)`
and prints `owner Data: addon %s over %s: %d`.

`zzy-native-gpu-addon-mount.patch` writes every addon entry to `/private/var/ngpu/<name>` (preserving mode);
`macos-gpu-bundles.patch` special-cases `Library/…`→`/Library/…` and `GPUBundles/…`; the `macos-addon-sbin`
bind is what exposes `sbin/`/`lib/` under `/usr/sbin` and `/usr/lib`.

Runtime proof from clean boots (not 7035e-only, whose log is filtered):
```
clean-boot-union.log:  41.378953 owner Data: addon /private/var/ngpu/lib over /usr/lib: 0
                       41.388111 owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0
                       41.369200 owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0
clean-boot-1255.log:   40.009531 / 40.009603 same two lines, status 0
```
So t6's "preboot union gets covered by real /usr" concern applies to the old `wifi-bin`→`/usr/libexec` overlay,
not to the current `sbin`→`/usr/sbin` union: the latter is installed at Data-prepare, after the real root
and firmlinks exist, and no later code rebinds `/usr`. **`/usr/sbin/unixnu-wpa_supplicant` is therefore the
correct `ProgramArguments[0]` for an addon `sbin/unixnu-wpa_supplicant` entry.** Do not point at `/usr/libexec`.

Current addon routing (strings + kernel source):
- `Library/<x>` → Data `/Library/<x>` (autologin LaunchAgents/LaunchDaemons already execute on 7035g)
- `GPUBundles/<x>` → `/Library/GPUBundles/<x>`
- everything else → `/private/var/ngpu/<x>`
- then `lib`→`/usr/lib`, `sbin`→`/usr/sbin` union (status 0 above)
- `gpu-addon=1` required; current 7035g args have it. `Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`
  is loaded from Data `/Library/LaunchDaemons` by launchd, like the autologin daemons.

### Trust / launch constraints
- Supplicant CDHash `54313832c5dec7ecd33c58adaa7bfc96968abaae` added by t4 to the owner trustcache
  (`kernel.macho.trustcache.with-supplicant`, 451,580 B, sha256 382de5f6…, segment 3, 12 entries,
  flags `02000000`, valid-like-loader true). t2/t6 candidates include this trustcache.
- 7035g args already include `no-lc=1 cs-lazy=1` (no launch-constraint rejection; `cs-lazy` is lazy signature
  validation). Official docs (`official-uke/docs__WIFI-WCN6750.md` Nov-19 entry) show AMFI launch-constraint
  rejections only when the executable did not match the accepted trust/cache pair; the exact macos27
  executable CDHash 54313832 + `no-lc=1` + trustcache entry is the right pairing.
- The ad-hoc signed `xpc/launchd.plist` (cdhash ea563933…) is **not needed** on the addon-only route; no need
  to touch `/System/Library/xpc` or rebuild the root image. If one ever wants the cached `/usr/libexec` job,
  that is the kernel-rebuild/root-rebuild fallback, not minimal.

---

## 3. Minimal executable path (matches t2/t6 candidates)

**FINAL candidate (t2, rebuilt 16:14 CST after t3 review, direct program path):**
- `artifacts\candidate-7035h\vendor_boot-clean-addon-7035h.img` (Wi-Fi only): 100,663,296 B,
  sha256 **`b4e88a856e848175d74295b1d65acb15c6debbdc6056481d95f88f76a0e43bcc`**; payload 83,886,080 B,
  sha256 `04047eb2c4e08aa898eef33a956878e1deed281c6a72da922569c02158ab51dd`. Addon 34→37 entries
  (+`Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` 901 B mode 0644,
  `sbin/unixnu-wpa_supplicant` 792,960 B mode 0755, `etc/wifi/wpa_supplicant.conf` 67 B mode 0644),
  trustcache +1 owner entry, args unchanged 997 B. Plist `ProgramArguments[0]` =
  **`/private/var/ngpu/sbin/unixnu-wpa_supplicant`** (direct real file; no union dependency).
- `artifacts\candidate-7035h\vendor_boot-clean-addon-7035i.img` (Wi-Fi + BT) = same + ` bluetooth=1`
  (args 1009 B, sha256 `d342141c9b4c085582c1d568f11c96b3167c2ea96a8855cc8fd5ee337ae944c9`); payload
  sha256 `ce2bd8b2…`.
- t6-spine's `candidate-7035h-spine` / `candidate-7035i-spine` and t4's `candidate-7035j-wifi-bt` are the
  earlier **union-path** variant (`/usr/sbin/...`). Use t2's final 7035h/7035i (or rebuild t6/t4 with the
  direct path). **Only one Wi-Fi/BT image should be flashed.**
- Both are **vendor_boot_a only**; payload is embedded in vendor_boot; userdata/Data untouched.
  Rollback = reflash `build\images-clean\vendor_boot-clean-addon-7035g.img` (or 7035h to drop BT and keep Wi-Fi).
- Note: the union path *is* supported by the kernel — earlier clean boots logged
  `owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0` (clean-boot-union.log / clean-boot-1255.log),
  so `/usr/sbin/unixnu-wpa_supplicant` would also resolve. Direct path is nevertheless the robust default
  (works even if that union did not run).

If re-building from scratch (for the fork/CI, not needed for the immediate flash):
1. In addon: `bin`→`sbin/unixnu-wpa_supplicant` (0755; or add it as `sbin/…` directly),
   `etc/wifi/wpa_supplicant.conf` from `wifi-userland\etc\wifi\wpa_supplicant.conf`,
   plist = `wifi-userland\daemons\org.unixnu.wifi.supplicant.plist` with only `ProgramArguments[0]`
   changed `/usr/libexec/unixnu-wpa_supplicant` → `/usr/sbin/unixnu-wpa_supplicant`. Keep `-Dsheng -ien0
   -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf -q`, root, KeepAlive, RunAtLoad, ThrottleInterval 3,
   Umask 63 (077), logs `/var/log/unixnu-wifi.log`.
2. Append supplicant CDHash `54313832c5dec7ecd33c58adaa7bfc96968abaae` to owner trustcache (flags 0x02000000),
   as t4's `t4_tc_append.py` did; do **not** add the xpc cache CDHash (not used).
3. Pack payload + vendor_boot (t2/t6 builders: `candidate-7035h\build_candidate.py`,
   `build_candidate_t6.py`; or addon-add-dir + make_vendor_boot.py).
4. Flash `vendor_boot_a` only, keep slot a; rollback image ready.
5. Optionally add `bluetooth=1` (see §4).

Verification criteria after boot (from log/UI; read via UKELLOG / `clean-boot-*.log` capture):
- kernel: `UKE GPU addon: stage=… files=37 … error=0` and `owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0`
  (the 7035e-only filtered log may omit these; capture full log/ukelog).
- `UKE WIFI AHB: control connect entry` and `UKE WIFI CTL: receive|send` appear (absent in 7035e);
  `UKE WIFI STATS: … scans>0 … beacons>0 bss>0`; `UKE WIFI NET: scan result …` / association lines;
  `/var/log/unixnu-wifi.log` non-empty; Settings Wi-Fi list shows SSIDs and can join (open/WPA2-PSK).
- `ps`/log: launchd starts `org.unixnu.wifi.supplicant`; process name `unixnu-wpa_supplicant`.
- BT (if `bluetooth=1`): kernel `[bluetooth] power=… state=… error=0 baud=3000000 soc=…` and
  `[bluetooth proc] bluetoothd=<pid> starts=… BlueTool=<pid> starts=…` (needs `log-bluetooth>=2` for the
  process-watch; see §4), Settings Bluetooth toggle becomes usable/blue, can discover devices.

Risk/rollback:
- The only new failure surface is launchd/AMFI refusing the Data `/Library/LaunchDaemons` job or the
  `/usr/sbin` union binary; `no-lc=1` + trustcache CDHash are the mitigations. Failure should not affect the
  desktop (job just doesn't start; `UKE GPU addon` still stage 0); if boot is abnormal, reflash 7035g
  vendor_boot (same payload; no userdata write).
- If addon route fails at AMFI/mount, fallback A = rebuild kernel with `wifi-full-ci`'s three patches ported to
  the current clean base + addon entries `wifi-bin/unixnu-wpa_supplicant`, `etc/wifi/…`, `xpc/launchd.plist(.sig)`,
  `daemons/org.unixnu.wifi.supplicant.plist` + trustcache both CDHashes; requires kernel CI (~8 min Linux
  engine, or macOS) and a new payload, more boot risk. Fallback B = root image rebuild (not recommended, §5).

---

## 4. Bluetooth — minimal enable + safety evidence

- **Actual 7035g args (verified)**: 997 B and contain **no `bluetooth=` token**, no `unixnu-driver-args`,
  no `log-bluetooth` in the payload (scanned `payload-autofix-7035g.img`; `bluetooth=` count 0). Default
  is off because `uke_bluetooth_probe()` does `PE_parse_boot_argn("bluetooth",&enabled,…)` and returns when
  absent/0 (`package/BluetoothProbe.cpp:654-657` in fork main). The lead's `bluetooth=0` was a misreading.
- **Add `bluetooth=1`** (12 bytes incl. space): 997→1009 B. `DarwinBoot.c:1093` declares
  `CHAR8 CommandLine[1024]`, so 1009 + NUL fits. The fork's CI `assert joined_len <= 1000` in
  `build-kernel-linux.yml:123` / `build-kernel-min.yml:194` is a board.toml contract only; a local payload
  TOML edit is not subject to it. **If editing fork board.toml, trim ≥9 B** (e.g. `exec-log=1` 11 B or
  `debug=0x14a` 11 B).
- **Kernel already contains the 12-28 fixes**: clean kernel strings have `_qbt_geni_set_tx_cts` (twice);
  fork `drivers/QcaBluetooth/src/qbt_geni.c` has `skip_rx_break` and `qbt_geni_set_tx_cts`;
  `WCN6750`, `msbtfw12.mbn/tlv`, `msnv12.bin`, `/private/var/ngpu/firmware/qca`, `BlueTool`, `uke-bluetooth-procs`
  are all in the clean kernel. `BluetoothProbe.cpp` worker waits `while(native_gpu_addon_stage<1)` (only
  powers WCN6750 after the addon's firmware/qca is staged -> early boot unaffected vs the 12-19 hard hang),
  then waits for Wi-Fi's WPSS stage to settle (breaks out when `stage<0 || stage>=13`; 7035e's `stage=14`
  is terminal -> proceeds). This is structurally different from the 12-19 image.
- **Addon already has the BT files** (34-file 7035g addon): `sbin/{BlueTool,QcaBluetooth.runtime,bluetoothd}`,
  `lib/QcaBTType0.dylib`, `firmware/qca/{msbtfw12.mbn,msbtfw12.tlv,msnv12.bin}`. With the addon sbin/lib
  union (status 0), `/usr/sbin/bluetoothd`, `/usr/sbin/BlueTool` and `/usr/lib/QcaBTType0.dylib` resolve.
  Official `docs/BLUETOOTH-WCN6750.md`: device default off, paired package turns it on with `bluetooth=1`;
  native Bluetooth jobs then pass launch constraints; owner confirmed enable/discovery/pairing/audio on the
  matched image. No extra userland file is needed for BT on the current addon.
- **Diagnostics**: `bluetooth=1` alone prints `[bluetooth] power=… state=… error=… baud=… soc=… rom=… firmware=…`
  on power results (unconditional in `powerResult`). `[bluetooth proc] bluetoothd=… BlueTool=…` is only
  printed when `log-bluetooth>=2` (the process-watch thread starts at `bt.log>=2`); adding `log-bluetooth=2`
  (+17 B) would make 1026 B > 1024, so trim ≥3 B first (e.g. drop `-v` 3 B → 1023; or `exec-log=1` 11 B → 1015).
  Suggested if BT evidence needs userland starts: `-v` removed, add `bluetooth=1 log-bluetooth=2` → 1023 B.
- **Rollback**: flash `vendor_boot-clean-addon-7035h.img` (Wi-Fi only, 997 B) or 7035g vendor_boot. If the
  12-28 fixes are somehow insufficient, kernel panic symptom would be `[bluetooth]`/WcnPower lines; this
  addon-enabled candidate is the safe first test because BT power-on is gated on `native_gpu_addon_stage>=1`.

---

## 5. Other missing userland / SSH / root rebuild

Root image (`D:\mipad\build\userdata\userdata-root.img`, 17,603,493,888 B, APFS mounted at `/mnt/rootimg`):
- **Absent**: any `unixnu-*` binary; `unixnu-wpa_supplicant`; `absentd`; `/usr/libexec` has `wifiFirmwareLoader`,
  `wifianalyticsd`, `wifip2pd`, `wifivelocityd`, no `wifid`, no supplicant. `/private/etc/ssh` absent in the
  mounted root view (Data firmlink).
- **Present for SSH**: `/usr/sbin/sshd` (958,480 B), `/usr/libexec/sshd-auth`, `sshd-keygen-wrapper`,
  `sshd-session`, `/System/Library/LaunchDaemons/ssh.plist` (1100 B), and the launchd cache contains
  `com.openssh.sshd` + `/usr/libexec/sshd-keygen-wrapper`. So SSH is **not** a missing userland; it's a
  disabled/config/host-key state. It can be enabled without root rebuild via an addon `Library/LaunchDaemons`
  job (or Data seed) that runs `/usr/sbin/sshd` with a `sshd_config` under `/private/var/ngpu/...` and
  generated host keys + an `authorized_keys` for `uke` — separate small follow-up; do it after Wi-Fi/BT.
- `unixnu-absentd` is in addon `bin/` → `/private/var/ngpu/bin/unixnu-absentd`; unrelated to Wi-Fi/BT.
- **Root rebuild** (`kings0527/uke-macos-build` run 51759333113 success; artifact `uke-userdata-root` id
  17840525246, 14.3 GB gz / 17.6 GB raw, created 2026-12-25T09:33:32Z, 7-day retention → already expired;
  local copy is the only one). The workflow (`build-userdata-root.yml` on fork main, `kings0527/macOS-ForUke`)
  only takes a `runner` input and assembles OS/SystemOS/App windows + vroot tables from the IPSW; it has **no
  Wi-Fi userland input** and would not add the supplicant as-is. Adding files means editing the OS/SystemOS
  images before table generation (macOS hdiutil/APFS) + recomputing/revalidating vroot tables, then flashing
  the 17.6 GB userdata (wipes the 87 GiB Data seed / auto-login state; requires re-seeding and auto-login
  setup again). Cost/risk not justified when addon-only works. Do not update the core pin for this; the
  current clean 12-30 kernel + root image already match, and the root cache is byte-identical to the
  artifact's stock input.

---

## 6. Suggested order for the lead

1. Flash **candidate 7035h** (Wi-Fi only; addon + trustcache; `vendor_boot_a` only) and check logs:
   `UKE GPU addon … files=37 … error=0`, `owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0`,
   `UKE WIFI AHB: control connect entry`, `UKE WIFI CTL: …`, `UKE WIFI STATS: scans>0`, Settings list.
2. If Wi-Fi OK, flash **7035i** (same + `bluetooth=1`, 1009 B) or just edit args; check `[bluetooth] power=`
   and `[bluetooth proc]` (with `log-bluetooth=2` variant if needed), Settings Bluetooth toggle/discovery.
3. Keep 7035g vendor_boot as rollback; do not touch userdata or root. If addon-only fails at AMFI, fall back
   to kernel rebuild with `wifi-full-ci` patches (more invasive) before considering root rebuild.
4. SSH as a separate addon-only follow-up using root `/usr/sbin/sshd` + `ssh.plist` (already in cache).

## 7. Open items / uncertainty
- t3/t2's wire-ABI check (current driver header 5818 B vs artifact 5610 B, additive AUTH attrs) — if the
  current kernel expects new attrs the Nov-30 supplicant may need a rebuild from current Ath12kWifi;
  artifact build script exists (`build-wifi-supplicant-macos.yml` + `tools/build-supplicant.py`).
- AMFI launch-constraint behavior for a Data `/Library/LaunchDaemons` job and union `/usr/sbin` binary is
  inferred from `no-lc=1`, trustcache flags and official launch facts; not yet device-verified.
- `xpc/launchd.plist` cache is only relevant to the kernel-overlay/root path.
