# t5-scout — root image / userland / install-path findings (2026-12-31 ~16:15 CST)

Scope: root image userland inventory, addon routing in the clean 12-30 kernel, why the upstream `wifi-userland`
launchd cache cannot be used as-is, root-image rebuild cost/blockers and Data preservation, Bluetooth userland
trust/kernel support, and remaining missing userland (SSH). Read-only; nothing flashed.

Companion artifacts in this directory:
- `wifi-upstream-15376153898/` — upstream `wifi-userland` artifact (run 46415350456) downloaded by t5.
- `official-uke/` — fetched `Allenwdk/UniXNU-uke@main` docs (`WIFI-WCN6750.md`, `MACOS-BUILD.md`,
  `BLUETOOTH-WCN6750.md`), scripts (`build-wifi-userspace.py`, `build-wifi-launchd-cache-macos.py`,
  `build-icon-service-cache.py`), and patches (`uke-icon-services-cache.patch`, `uke-wifi-launchd-cache.patch`,
  `uke-wifi-launch-facts.patch`, `uke-wifi-association-event.patch`).
- `fork-root/build-userdata-root-img.py`, `supplicant-diff/build-wifi-userland.raw.yml`.
- `t5_bt_trust.py`, `t5_validate_7035h.py`, `rootimg_probe*.sh`, `kern_scan.py`.

---

## 1. Root image (12-25) userland inventory — verified on mounted image

Mounted `D:\mipad\build\userdata\userdata-root.img` (APFS OS window) via fsapfsmount read-only in WSL:

| Check | Result |
| --- | --- |
| `/usr/libexec/unixnu-wpa_supplicant` | **absent**; no `*supplicant*` file anywhere (find maxdepth 5) |
| `*unixnu*` in root (maxdepth 6) | none |
| `/System/Library/xpc/launchd.plist` (2,663,127 B, sha256 `9cbf4c2c…0fe`) | 0 hits for `wifi.supplicant`, `wpa_supplicant`, `unixnu`, `absentd`, `ngpu`, `icon-cache`, `launchd_cache_loader` |
| `/System/Library/xpc/launchd.plist.sig` | sha256 `79777ce9…943f`, 21,133 B |
| `/Library` in root | empty dir; `/usr/local` absent |
| `/usr/libexec` Wi-Fi bits | `wifiFirmwareLoader`, `wifianalyticsd`, `wifip2pd`, `wifivelocityd`; **no `wifid`** (airportd runs and drives scans in 7035e log) |
| SSH stock binaries | `/usr/sbin/sshd` (958,480 B), `/usr/libexec/sshd-keygen-wrapper` (442,160 B), `sshd-auth`, `sshd-session` present |
| `/System/Library/LaunchDaemons/ssh.plist` | present, `Disabled=true`, Label `com.openssh.sshd`, Program `/usr/libexec/sshd-keygen-wrapper`; cache also carries `com.openssh.sshd` |
| `/etc` | symlink → `private/etc`; no `/private/etc` in root (Data-side/firmlink); no host keys |

So the 12-25 root is the stock 26C5035r OS with **no `unixnu-*` userland at all**. Every addon-delivered piece
(`unixnu-absentd`, GPU bundles, autologin daemons) lives on Data / `/private/var/ngpu`, not in the root.

## 2. Addon routing in the clean 12-30 kernel — source + binary evidence

Clean kernel: `artifacts/uke128-clean/extracted/kernel.macho` (146,833,408 B, baseline `f1c1674e14`,
core `daafee36`, device `9d1b7b3a`; run 52682415027).

- `UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch:93-100`:
  `GPUBundles/*` → `/Library/GPUBundles/*`; `Library/*` → Data `/Library/*` (kernel context);
  everything else → `/private/var/ngpu/*`.
- `.../macos-addon-sbin.patch:38`: union binds `{/private/var/ngpu/lib → /usr/lib}` and
  `{/private/var/ngpu/sbin → /usr/sbin}` when those dirs exist, called from
  `native_owner_macos_data_prepare` right after the GPU addon install; logs
  `owner Data: addon %s over %s: %d`.
- Clean kernel strings confirm: `/Library/%s`, `/private/var/ngpu/%s`, `/private/var/ngpu/sbin`,
  `/private/var/ngpu/lib`, `owner Data: addon %s over %s: %d`, `_native_owner_addon_sbin_status`.
- **Absent** from the clean 12-30 kernel: `wifi-bin`, `/usr/libexec` overlay, `/System/Library/xpc`,
  `launchd_cache_loader`, `UKE WIFI BIN`, `UKE ICON CACHE`, `icon_xpc` (all 0 hits).
- Launch constraints: `no-lc=1` already in 7035g args; `zzyc-owner-skip-launch-constraints.patch`
  makes `mac_proc_check_launch_constraints()` return 0; clean kernel contains `no-lc` string. So the old
  iPadOS AMFI category/c8 blocker does not apply here — the remaining unknown for a `/Library/LaunchDaemons`
  job is only xpcproxy's program-path rule.

Consequence: an addon can deliver the supplicant and a Data LaunchDaemon without touching root:
- `sbin/unixnu-wpa_supplicant` → real file `/private/var/ngpu/sbin/unixnu-wpa_supplicant`
  (and `/usr/sbin/unixnu-wpa_supplicant` if the union mounts),
- `etc/wifi/wpa_supplicant.conf` → `/private/var/ngpu/etc/wifi/wpa_supplicant.conf`,
- `Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` → Data `/Library/LaunchDaemons/...`.

Evidence that Data `/Library/LaunchDaemons` jobs load: 7035g auto-login fix uses exactly this
(`Library/LaunchDaemons/org.unixnu.autologin-unlocked.plist`, `org.unixnu.dismiss-installer-progress.plist`,
`/bin/sh` + `/Library/Application Support/UniXNU/AutoLogin/*.sh`), and 7035g reached the desktop. Caveat from
the previous field's report (`t4-autologin-fix/REPORT.md:108-110`): those jobs start when loginwindow launches,
so the supplicant will come up with the desktop session, not at kernel boot; initial 64 s scan requests happen
before it, so the first user toggle/refresh after desktop is expected to produce the first successful scan.

## 3. Why the upstream `wifi-userland` launchd cache is NOT usable here

`wifi-userland` (run 46415350456, artifact 15376153898, 2,006,566 B; branch `wifi-userland-ci`) contains:
- `bin/unixnu-wpa_supplicant` 792,960 B sha256 `25bb6aa3…4166e`, CDHash
  `54313832c5dec7ecd33c58adaa7bfc96968abaae` (macos27, ad-hoc signed, identifier
  `org.unixnu.wifi.supplicant`, entitlement `com.apple.private.security.no-container`, pagesize 4096;
  signature pages verified by upstream report);
- `etc/wifi/wpa_supplicant.conf` (`ap_scan=1`), `daemons/org.unixnu.wifi.supplicant.plist`;
- `stock/launchd.plist{,.sig}` and `xpc/launchd.plist{,.sig}` + `cache-report.json`
  (`original_sha256 9cbf4c2c…` = **exactly our root cache**; merged 927 jobs; added
  `/System/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`; `hardware_accepted:false`).

The merged cache + upstream job would need `/usr/libexec/unixnu-wpa_supplicant` and a kernel that mounts
`/private/var/ngpu/xpc` over `/System/Library/xpc`. Those come from the **official-uke** kernel patches
(`uke-icon-services-cache.patch`, `uke-wifi-launchd-cache.patch`), which are **not in the clean 12-30 kernel**
and would require a kernel rebuild. The cache cannot simply be dropped into the root.

The branch `wifi-userland-ci` only ever produced a staging artifact; its tree has `wifi/stock`,
`wifi/unixnu-wpa_supplicant`, `wifi/supplicant-report.json` — no root-image workflow integration. Upstream
`main` has no `wifi/` directory, no `build-wifi-userspace.py`, and its `build-userdata-root`-equivalent does
not inject wifi. So upstream's "Wi-Fi hardware-verified" state is not reproducible from the public root-image
pipeline.

Other supplicant artifacts (for the record): run 46129251755 → `uke-wifi-supplicant-macos` id 15256683236
(same macos27 binary); run 46283301179 → `uke-wifi-supplicant` id 15319375278 is **ios27** (CDHash
`357a2f7e…`, do not use). Wire ABI: all `userspace/*` + `nw_control_wire.c` hashes match current main; only
`include/nw_control.h` differs by additive `AUTH_DATA`/`WPA_VERSIONS` attrs (t3-seam verified) — the Nov-28
binary is compatible for WPA2-PSK/open.

## 4. Root-image rebuild: blocked and unnecessary

- Fork workflow `kings0527/uke-macos-build` `.github/workflows/build-userdata-root.yml` (workflow id
  467823060), runs: 51756041451 failure, 51757640458 cancelled, **51759333113 success** (2026-12-25
  08:59:57Z → 09:33:46Z ≈ 34 min), artifact `uke-userdata-root` id 17840525246 (14.3 GB gz), 7-day
  retention, raw image 17,603,493,888 B. It pins core `1b9e53a2`, `Allenwdk/uefi-uke`, fetches IPSW
  `OS Cryptex1,SystemOS Cryptex1,AppOS`, runs `scripts/build-userdata-root-img.py` (computes `<window>.vroot`
  tables, **checks them against committed signed `scripts/policies/26C5035r/*/manifest.header.bin`**) and
  assembles SHNGROOT v2. No wifi/userland step.
- Root policies are signed (2026-11-15) against the **stock** images (`original_image_modified: false`);
  owner private key is kept outside every repo (`docs/ROOT-POLICY.md`). Adding `/usr/libexec/unixnu-wpa_supplicant`
  or swapping the launchd cache changes the OS window → new vroot table → no valid signed header. The
  `offline-owner-root-auth-bypass.patch` on `wifi-userland-ci` only touches `#elif !XNU_TARGET_OS_OSX`
  (not this macOS target), so it does not help.
- Updating the fork's core pin alone would reproduce the same stock OS with no wifi userland. A real root
  rebuild would require: modify OS APFS image (add binary + cache/sig) → regenerate vroot → re-sign policy
  with the owner key (unavailable) or change kernel trust config; ~34–45 min CI + 14.3 GB download +
  ~6 min flash, with desktop at risk. **Not recommended / not needed for the goal.**

Data preservation (for completeness; corrects t6 README's "overwrites whole userdata"): Data is written at
the **end** of userdata on first boot (`data-reset=1`; AGENTS.md §3.6). 128 GB unit: userdata 113,657,229,312 B;
87 GiB Data = 93,415,292,928 B → Data region starts at 20,241,936,384 B; root image ends at 17,603,493,888 B,
2,638,442,496 B before that. `fastboot flash userdata` writes only the image length, so a 17.6 GB root-only
flash with **no `data-reset=1`** would leave the Data store intact (no seed reflash needed). The blocker is
producing a policy-valid modified root, not Data loss.

## 5. Bluetooth — all userland is already present and trusted; only the boot arg is off

Clean kernel (`artifacts/uke128-clean/extracted/kernel.macho`) contains `BluetoothProbe.cpp`, `QcaBluetooth`,
`qbt_boot_controller`, `qbt_geni_set_tx_cts`, `uke-bt-gate`, `log-bluetooth` — i.e. the 12-28
`3a36fdf896` fix (sync QcaBluetooth WCN6750, skip_rx_break, qbt_geni_set_tx_cts) is compiled in; the 12-19
hard-hang (5/5 at BluetoothProbe::resources()) predates it. `package/BluetoothProbe.cpp:654-665`:
`uke_bluetooth_probe()` returns unless `bluetooth` boot arg is non-zero; else spawns a kernel worker
(worker waits up to 15 s for `uke-wifi` settle first, then runs QcaBluetooth). `log-bluetooth=2` adds pin/RX
diagnostics and a process watcher (`[bluetooth proc] bluetoothd=… starts=… BlueTool=…`).

Trustcache membership (t5 `t5_bt_trust.py`, 7035g payload, seg3 has 11 entries; with-supplicant = 12):
- IN `sbin/bluetoothd` → CDHash `0a15e3a72da18bc7b2443a7e676e30a72a09d028`
- IN `sbin/BlueTool` → `96c854da201a57006dff1d73919bdca935947146`
- IN `lib/QcaBTType0.dylib` → `67c03a58c7f9884be9d700eaf10e50ad3f479add`
- IN `bin/unixnu-absentd` → `0cef40d0596e9367adb00dfbae1b78389be58d7e` (runs from `/private/var/ngpu/bin`)
- IN `bootshim/apfs_boot_util` → `60f17d89f11e23963543d9ca10de23b802e314ad`
- IN ShaderCache ×3, NativeAdrenoMetalV2 (`cfa6cee8…`), and (new) supplicant `54313832…`
- `sbin/QcaBluetooth.runtime` is a script (no CDHash).
`firmware/qca/{msbtfw12.mbn,msbtfw12.tlv,msnv12.bin}` is in the addon → `/private/var/ngpu/firmware/qca/`
(the kernel references exactly `/private/var/ngpu/firmware/qca`). So **no addon or trustcache change is needed
for BT**; flip `bluetooth=0` → `bluetooth=1` only.

Args budget: r16 `BootArgs.h:21` has `CHAR8 CommandLine[1024]` (offset 0x6c) → max 1023 chars + NUL.
7035g args 997 B; `bluetooth=1` appended → **1009 B**, 14 B headroom. `log-bluetooth=2` would need +16 B →
1025 > 1023, so it cannot be added without removing another arg.

Sequence/risk: flash **7035h (Wi-Fi only, args 997)** first; verify desktop + WiFi. Only then flash **7035i
(+ bluetooth=1, args 1009)** as a separate trial; rollback = 7035h (drop BT only) or 7035g (baseline). Risk of
`bluetooth=1` is now low (12-28 fix in kernel, userland/trust verified) but it has not been tested on this
exact payload/seed; the BT worker runs after boot and should not block the desktop.

## 6. Remaining missing userland (beyond Wi-Fi/BT)

Upstream `userland-components.json` lists rotation, `sep-sync` (required when `acm=3 sep=3`), gunyah,
dynamic-island, NPU/ANE, AppleAuthStore, Turnip, gunyah-extra, sep-enroll. None are present in the stock root
or 7035g addon; none are required for Wi-Fi/BT or the working desktop (auto-login uses no password prompt).
`unixnu-absentd` is already in the addon and trusted. `wifid` is absent but `airportd` does not need it for
the supplicant path (7035e has scan requests).

SSH (optional, not required for Wi-Fi): stock `/usr/sbin/sshd` + cache job `com.openssh.sshd` exist, but
`/System/Library/LaunchDaemons/ssh.plist` is `Disabled=true`, root has no `/etc/ssh` host keys, and the seed
has no `authorized_keys`. Enabling it does **not** need a root rebuild: an addon `/Library/LaunchDaemons` job
running `/bin/sh` (same pattern as autologin) can generate host keys (`ssh-keygen -A` / `sshd-keygen-wrapper`),
`launchctl enable system/com.openssh.sshd`, `launchctl bootstrap system /System/Library/LaunchDaemons/ssh.plist`
(or run `/usr/sbin/sshd` directly), create `/private/etc/ssh` / `~/.ssh/authorized_keys` on Data, and write a
dedicated public key. Treat as a separate follow-up after Wi-Fi is confirmed; not included in 7035h/7035i.

## 7. Candidate state (snapshot 16:12–16:15 CST; t2-probe owns final files)

Current `artifacts/candidate-7035h/` (t2-probe rebuilt, direct program path; validated independently by t5):
- `vendor_boot-clean-addon-7035h.img` 100,663,296 B sha256 `b4e88a856e848175d74295b1d65acb15c6debbdc6056481d95f88f76a0e43bcc`
  (payload `04047eb2c4e08aa898eef33a956878e1deed281c6a72da922569c02158ab51dd`), args **997 B**.
- `vendor_boot-clean-addon-7035i.img` 100,663,296 B sha256 `d342141c9b4c085582c1d568f11c96b3167c2ea96a8855cc8fd5ee337ae944c9`
  (payload `ce2bd8b22cb2f9d9ac173feec83ee04190e13ca1d31851d60cf6c1a6f315b5e2`), args **1009 B** (`bluetooth=1`).
- Both: addon 37 entries (base 34 byte-identical): `sbin/unixnu-wpa_supplicant` 0755 792,960 B
  sha256 `25bb6aa3…4166e`; `etc/wifi/wpa_supplicant.conf` 0644 67 B; `Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`
  0644 888 B. Trustcache seg3 11→12, strict ascending, supplicant `54313832…` present.
  Plist: `Label org.unixnu.wifi.supplicant`, `ProgramArguments [/private/var/ngpu/sbin/unixnu-wpa_supplicant,
  -Dsheng, -ien0, -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf, -q]`, RunAtLoad/KeepAlive=true, root,
  Umask 63, ThrottleInterval 3, stdout/stderr `/var/log/unixnu-wifi.log`.
- Stale variants: `candidate-7035j-wifi-bt` (t4) and `candidate-7035h-spine` (t6) were built from the earlier
  union-path 7035h payload (c2690d20…); do not mix them. Use t2-probe's current 7035h/7035i only.

Flash/rollback (vendor_boot_a only; boot_a/userdata/Data untouched):
```
fastboot flash vendor_boot_a <artifacts>\candidate-7035h\vendor_boot-clean-addon-7035h.img
fastboot set_active a ; fastboot reboot
# rollback:
fastboot flash vendor_boot_a D:\mipad\build\images-clean\vendor_boot-clean-addon-7035g.img
```

Readback criteria (per t3-seam/t2-probe): `UKE WIFI AHB: control connect entry` / `control connect unit …`
(the supplicant opened `org.unixnu.wifi.control`), `UKE WIFI CTL: receive|send`, `UKE WIFI STATS: stage=14
scans>0 … bss>0` and `wifi-net:` scan-result lines, UI SSID list. **`beacons=` stays 0 even on success** and
`UKE WIFI DIAG: open error 2` persists (log-open failure only). Toggle Wi-Fi off/on once after the desktop is
up if the first list is empty (supplicant starts with loginwindow; initial 64 s scan precedes it).
`owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0` may appear; the 7035e readback has no addon
lines at all, so their absence is not evidence the mapping/union failed.

## 8. Only open risk and offline fallback (no root/CI)

If the supplicant job does not start because launchd/xpcproxy rejects a non-system program path
(`/private/var/ngpu/sbin/...`; the official-uke comment says xpcproxy restricts jobs to system paths), rebuild
the plist only (same payload/vendor_boot process, ~1 min offline, no root) in one of two ways:
1. `/bin/sh -c 'exec /private/var/ngpu/sbin/unixnu-wpa_supplicant -Dsheng -ien0 -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf -q'`
   — `/bin/sh` is proven launchable (autologin jobs), `no-lc=1` removes the old AMFI launch-constraint block,
   and the binary CDHash is in trustcache; the old iPadOS "shell trampoline did not establish a control
   session" note predates `no-lc=1`.
2. ProgramArguments[0] = `/usr/sbin/unixnu-wpa_supplicant` (relies on the `ngpu/sbin → /usr/sbin` union,
   whose code is present in the kernel and profile).
Check `exec-log=1`/launchd lines for `/private/var/ngpu/sbin/unixnu-wpa_supplicant` or the job label; if no
`control connect entry` appears after desktop, try (1) before changing anything else.
