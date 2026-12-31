# candidate-7035h — Wi-Fi supplicant via addon + owner trust (no root rebuild)

Status: **built and offline-validated, unflashed** (2026-12-31 ~16:10 CST). Flash `vendor_boot_a` only.
Rollback: reflash `D:\mipad\build\images-clean\vendor_boot-clean-addon-7035g.img` (`rollback-7035g.ps1`).
Nothing under `D:\mipad\build`, `tools`, `userdata-root.img` or `boot_a` is modified.

## TL;DR

| item | value |
| --- | --- |
| flash image | `vendor_boot-clean-addon-7035h.img` (100,663,296 B, sha256 `b4e88a856e848175d74295b1d65acb15c6debbdc6056481d95f88f76a0e43bcc`) |
| payload | `payload-clean-addon-7035h.img` (83,886,080 B, sha256 `04047eb2c4e08aa898eef33a956878e1deed281c6a72da922569c02158ab51dd`) |
| base | 7035g payload `ecaa9ed6…` / vendor_boot `1872606e…`; args **997 B unchanged**, no `data-reset` |
| changes | addon **34 → 37** entries (+3) and trustcache **+1 owner entry**; every other payload byte identical |
| rollback | flash 7035g `vendor_boot_a` only (Data/root/boot_a untouched) |
| optional BT | `vendor_boot-clean-addon-7035i.img` = 7035h + ` bluetooth=1` (args 1009 B, sha256 `d342141c…`); rollback 7035h or 7035g |

> Revision (16:14 CST, after t3-seam's independent validation): the job's `ProgramArguments[0]`
> is now the **direct path** `/private/var/ngpu/sbin/unixnu-wpa_supplicant` (real file, same
> CDHash/trust) instead of `/usr/sbin/unixnu-wpa_supplicant`. t3-seam's initial review found no
> logged proof that the `/private/var/ngpu/sbin` → `/usr/sbin` union mounted; t3-seam then
> located **`logs/clean-boot-1255.log:457-460`** (and `clean-boot-union.log:485-486`), which do
> show `owner Data: GPU addon 30 files, 30 written, 0 failed` + `owner Data: addon
> /private/var/ngpu/lib over /usr/lib: 0` + `owner Data: addon /private/var/ngpu/sbin over
> /usr/sbin: 0` — so the union **does** work on this kernel. Direct path is still primary
> (needs no mount; one less dependency); `/usr/sbin/unixnu-wpa_supplicant` is a valid
> alternative. Hashes above are the rebuilt (direct-path) images. t6-spine's
> `candidate-7035h-spine` and t4-invert's `candidate-7035j-wifi-bt` were built from the earlier
> union-path variant — use this dir's 7035h/7035i (or t6/t4 rebuild with the direct path).

## Why this is the minimal fix for "Wi-Fi toggle on, zero networks"

Kernel-side root cause (t3-seam, verified against source + 7035e log): the 7035e log has
`wifi-net: scan queued source scan-request state 1 freqs 3` at 64.15 s but **zero**
`UKE WIFI AHB: control connect entry` / `UKE WIFI CTL:` lines, and stats stay
`scans=0 frames=0 beacons=0 bss=0`. In `nw_cfg80211_control.c:28-34`
`nw_cfg80211_event_send()` returns `NW_CONTROL_NOT_READY` unless `owner` is set, and
`owner` is set only by `controlConnect()` (`package/WifiAth11k.cpp:469-485`), i.e. when a
root client opens the kernel control `org.unixnu.wifi.control`. That client is
`unixnu-wpa_supplicant` (`userspace/nw_control_client.c`). No supplicant → no owner → no
scan events → `scans=0`. `UKE WIFI DIAG: open error 2` is only the kernel thread failing
to open `/var/log/unixnu-wifi-diag.txt`, not a driver error.

No boot-arg bypass exists: `uke-wifi=3` is the full cfg80211/mac80211/ath11k driver
(`1` = read-only survey, `2` = WPSS/QRTR survey, `0` = off; `WifiProbe.cpp:373,890,1100`);
`ethernet=1` only starts en0. The only auto-join arg is `sheng-wifi-aj` (`WifiNet.cpp:1157,1189`),
which merely starts an `autoJoin` thread that reads `join.txt`; `sheng_wifi_file()`
(`WifiAth11k.cpp:683-690`) says this device has no join.txt source, so it logs once and stops.
The supplicant is the intended control-session owner.

## Prebuilt supplicant provenance (TongHuaQWQ/UniXNU-uke-macOS)

The wifi build workflows are **not on `main`**; they live on old branches
`wifi-userland-ci`, `wifi-ci-supplicant`, `wifi-full-ci`, `wifi-module-ci`.
Artifacts downloaded to `artifacts/wifi-upstream/`:

| run | branch | artifact | content |
| --- | --- | --- | --- |
| **46415350456** (success, 2026-11-30) | `wifi-userland-ci` | **`wifi-userland` id 15376153898** (2,006,566 B) | `bin/unixnu-wpa_supplicant` **792,960 B, sha256 `25bb6aa3…`, cdhash `54313832c5dec7ecd33c58adaa7bfc96968abaae`** (macos27), `etc/wifi/wpa_supplicant.conf`, `daemons/org.unixnu.wifi.supplicant.plist`, `stock/`, `xpc/` |
| 46129251755 (success, 2026-11-28) | `ci-build-wifi-supplicant-macos` | `uke-wifi-supplicant-macos` id 15256683236 | same macos27 binary + entitlements + report |
| 46283301179 (success, 2026-11-29) | `wifi-ci-supplicant` | `uke-wifi-supplicant` id 15319375278 | **ios27** target, cdhash `357a2f7e…` — do **not** use on macOS |

Download: `gh run download 46415350456 -R TongHuaQWQ/UniXNU-uke-macOS -n wifi-userland -D <dir>`.
Entitlement: `com.apple.private.security.no-container`. The artifact report verifies every
embedded signature page (`embedded_signature_pages_verified: true`); our own CodeDirectory
hash matches `54313832…`. Wire ABI vs the 12-30 kernel: all `userspace/*` + `nw_control_wire.c`
sha256 match the artifact report; `include/nw_control.h` differs only by additive
`AUTH_*` attributes (t3-seam verified), so the Nov-28 binary is wire-compatible.

### Why not the artifact's launchd cache?

The artifact's `xpc/cache-report.json` says `original_sha256 9cbf4c2c…`, which is **exactly**
our root image's `/System/Library/xpc/launchd.plist` sha256 — the merged cache+sig would be
compatible. But installing it means replacing the sealed root's cache (root image rebuild +
VerifiedRoot/vroot re-signing), and its job runs `/usr/libexec/unixnu-wpa_supplicant`, which
does not exist in our clean root and cannot be mounted by the clean 12-30 kernel. The old
wifi branch solved that with a custom kernel patch (`artifacts/t1-scout/uke-wifi-mounts.patch`:
union `/private/var/ngpu/wifi-bin` → `/usr/libexec`, `/private/var/ngpu/xpc` →
`/System/Library/xpc`), which is **not** in the clean 12-30 kernel. Hence we bypass it.

## Install mechanism (what the 3 addon files + 1 trust entry do)

Clean 12-30 kernel `native_owner_macos_gpu_addon` (core `macos-gpu-bundles.patch`):
`GPUBundles/*` → `/Library/GPUBundles/*`, `Library/*` → Data `/Library/*`, everything else
→ `/private/var/ngpu/*`. `macos-addon-sbin.patch` unions `/private/var/ngpu/sbin` over
`/usr/sbin` and `/private/var/ngpu/lib` over `/usr/lib`; there is **no** `/usr/libexec`, no
`daemons/`→LaunchDaemons mount, and no xpc overlay in this kernel.

| addon entry (appended) | runtime path | why |
| --- | --- | --- |
| `Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` (0644, 901 B) | Data `/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` | launchd loads `/Library/LaunchDaemons` from Data; **7035g's auto-login jobs are proof**: the 7035g seed contains **0** occurrences of `org.unixnu.autologin`, `AutoLogin`, `unlock.sh`, `dismiss-installer`, while the 7035g addon carries those 4 files under `Library/` and the desktop booted on 2026-12-31 15:44. Upstream's own `make-macos-autologin-addon.py` uses the same `Library/LaunchDaemons` addon pattern. |
| `sbin/unixnu-wpa_supplicant` (0755) | `/private/var/ngpu/sbin/unixnu-wpa_supplicant` (the job runs this **direct path**) | real file, independent of any union mount; same CDHash/trust. The `/usr/sbin` union (`macos-addon-sbin.patch` binds `/private/var/ngpu/sbin` over `/usr/sbin`) is proven to mount: `logs/clean-boot-1255.log:459-460` → `owner Data: addon /private/var/ngpu/lib over /usr/lib: 0`, `owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0`; `/usr/sbin/unixnu-wpa_supplicant` is therefore a valid alternative, but direct path avoids the dependency. |
| `etc/wifi/wpa_supplicant.conf` (0644, 67 B) | `/private/var/ngpu/etc/wifi/wpa_supplicant.conf` | content `ap_scan=1`; networks come from the native control channel |
| trustcache: supplicant CDHash `54313832…` appended to **seg3** (`02000000`, sorted, 11 → 12 entries) | `kernel.macho.trustcache` | AMFI hashes are global, not path-based. Proof the owner module is honored: the 11 seg3 hashes are **exactly** the 11 Mach-O executables in the 7035g addon (V1 plugin, libvulkan, 3× ShaderCache, apfs_boot_util, BlueTool, bluetoothd, QcaBTType0.dylib, unixnu-absentd, V2 plugin); `unixnu-absentd` executes from `/private/var/ngpu/bin`. |

Plist keeps upstream values (`RunAtLoad`, `KeepAlive`, `ThrottleInterval 3`, `UserName root`,
`ProcessType Interactive`, `Umask 63`, stdout/stderr `/var/log/unixnu-wifi.log`); only
`ProgramArguments[0]` changes from `/usr/libexec/unixnu-wpa_supplicant` to
`/private/var/ngpu/sbin/unixnu-wpa_supplicant` (args `-Dsheng -ien0 -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf -q`).
Alternative (union proven in `logs/clean-boot-1255.log:459-460`): change
`ProgramArguments[0]` to `/usr/sbin/unixnu-wpa_supplicant` and rebuild the payload. The direct
path avoids the mount dependency, so it remains the default.

## Offline validation performed

- `build_candidate.py` (in this dir) asserts: base addon 34 entries byte-identical + 3 new;
  addon parser constraints (name length/no `..`/modes/size/total); kernel base entries
  unchanged; trustcache loader structure (`ValidTrustCaches`: module v2, strict ascending,
  flags 1..4, lengths), segs 0–2 byte-identical, seg3 = sorted(old 11 + new record
  `54313832…02000000`); payload only addon+trustcache differ; seed/ADT/kernel.lzma/vroot/
  crypto-hmac/TOML unchanged; vendor_boot dtb/table/bootconfig/vbmeta/footer identical to
  7035g and payload at 0x1000; rebuilding 7035g from stock reproduces the flashed 7035g
  vendor_boot byte-for-byte. Report: `candidate-report.json`.
- t3-seam's independent `artifacts/t3-validate-7035h.py` on the earlier union-path build of
  this candidate: file set
  identical, only addon+trustcache differ, addon 37/18,188,896 B, trustcache valid
  (seg0 18,568 / seg1 144 / seg2 87 / seg3 12; supp in seg3), args 997, vendor_boot sha
  `7213682b…`, `tc == t4 tc: True`.
- After t3-seam's review the plist program was changed to the direct path and the images
  rebuilt: addon 37 entries / 18,188,888 B / sha256 `d68b7197…`; payload sha256
  `04047eb2…`; vendor_boot sha256 `b4e88a85…`. Only the plist string differs from the
  union-path build; `build_candidate.py`'s own assertions passed again, and the BT variant
  was rebuilt from it (`d342141c…`).
- t6-spine independently built the same design (`candidate-7035h-spine/`), t4-invert built
  `candidate-7035j-wifi-bt` = this Wi-Fi candidate + `bluetooth=1`.

## Flash, readback, rollback

```powershell
# tablet in fastboot
powershell -ExecutionPolicy Bypass -File <this dir>\flash-candidate-7035h.ps1
# manual equivalent:
fastboot flash vendor_boot_a <this dir>\vendor_boot-clean-addon-7035h.img
fastboot set_active a
fastboot reboot
```

Expected kernel log (msgbuf→ukelog; `exec-log=1` already on):
1. `owner Data: GPU addon 37 files, 37 written, 0 same, 0 failed ...` (or `same` count)
   and `owner Data: addon /private/var/ngpu/lib over /usr/lib: 0`,
   `owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0`.
2. `UKE WIFI AHB: control connect entry unit …` then `control connect unit … session …`
   (supplicant opened `org.unixnu.wifi.control`).
3. `UKE WIFI CTL: receive session …` / `UKE WIFI CTL: send session …` around scans.
4. Within a scan cycle: `UKE WIFI STATS: ... scans>0 ... bss>0 ...` and
   `wifi-net: scan result N: <MHz>, <dBm>` lines; `frames>0` once data flows; screen Wi-Fi
   menu lists SSIDs (toggle off/on once if the first list is empty; upstream notes cold-boot
   firmware timing can need it). **`beacons=` stays 0 even on success**: `nw_wifi_stats.beacons`
   is only incremented in the retired `nw_sta.c`; active `nw_mainline.c` never increments it.
   **`UKE WIFI DIAG: open error 2` persists**: it reads `/var/log/unixnu-wifi-diag.txt`,
   which neither prebuilt supplicant contains. Judge by `control connect entry` /
   `UKE WIFI CTL` / `scans>0` / `bss>0` / `scan result` lines / UI, not `beacons` or DIAG.
5. Connect to an SSID → DHCP → traffic; `/var/log/unixnu-wifi.log` and
   `launchctl print system/org.unixnu.wifi.supplicant` become inspectable once SSH/serial is in.

Failure triage:
- No `control connect entry`: job not started. Check `exec:` lines around launchd for
  `/usr/sbin/unixnu-wpa_supplicant`, and the `owner Data: addon … over /usr/sbin:` status.
  → the job already uses the direct `/private/var/ngpu/sbin/...` path; check the plist was
  written (37 files), its mode/owner in Data, and `exec:` lines for launchd's spawn.
- `control connect entry` but `attach failed`: report the exact `UKE WIFI AHB: control …`
  and `UKE WIFI CTL:` lines (would indicate an entitlement/ABI issue, not launchd).
- Boot regression/panic: `rollback-7035g.ps1` (vendor_boot_a only; root/Data/boot_a untouched).

## Optional Bluetooth (7035i)

`vendor_boot-clean-addon-7035i.img` (sha256 `d342141c9b4c085582c1d568f11c96b3167c2ea96a8855cc8fd5ee337ae944c9`)
= 7035h + ` bluetooth=1` appended to args (997 → **1009 B** ≤ 1023;
`candidate-7035i-report.json`). Only TOML arg differs.
- BT userland is already in the addon (`sbin/{BlueTool,bluetoothd,QcaBluetooth.runtime}`,
  `lib/QcaBTType0.dylib`, `firmware/qca/{msbtfw12.mbn,msbtfw12.tlv,msnv12.bin}`), and the
  CDHashes of BlueTool/bluetoothd/QcaBTType0 are in seg3. The overlay is proven on this
  kernel: `logs/clean-boot-1255.log:459-460` shows `/private/var/ngpu/lib over /usr/lib: 0`
  and `/private/var/ngpu/sbin over /usr/sbin: 0` (30-file addon booted with those unions),
  so Apple's `/usr/sbin/bluetoothd` path resolves to the addon's bluetoothd and
  `/usr/lib/QcaBTType0.dylib` to the addon library.
- Clean 12-30 kernel contains the 12-28 fix: symbol `qbt_geni_set_tx_cts` present in
  `kernel.macho`, and the baseline is device commit `f1c1674e14` / 2026-12-30 (after
  `3a36fdf896`, 2026-12-28). The 12-19 hard-hang (5/5 at `BluetoothProbe::resources()`)
  predates that fix. Upstream README claims BT audio hardware-verified on 12-30.
- Addon BT daemon is the native root copy: `bluetoothd` CDHash `82e244d5…` equals the root
  26C5035r arm64e thin-slice native hash and `sbin/QcaBluetooth.runtime`'s
  `native_macos27.ORIGINAL_SHA256` (t4-invert verified; matches `tc` seg3).
- Still unverified on this exact payload/seed: flash 7035h first; only if desktop/Wi-Fi is
  clean, flash 7035i as a separate A/B (rollback = 7035h to drop BT, 7035g to baseline).
  `bluetooth=` is absent from 7035g args (default off); `log-bluetooth=2` would exceed 1023 B
  (1009+16=1025), so it is not included (if diagnostics are needed, drop `-v ` (3 B) →
  1022 B and add ` log-bluetooth=2`).
- **BT readback strings** (kernel prints `[bluetooth …]`, there is **no `UKE BT` marker**):
  `[bluetooth] SW_CTRL=… (low=…)`, then `[bluetooth] power=1 state=… error=0 baud=3000000
  soc=… rom=… firmware=…` = controller powered + firmware downloaded (field is `firmware=`,
  not `fw=`; `error=0` is the pass criterion). `[bluetooth proc] bluetoothd=… starts=…
  BlueTool=… starts=…` prints **only with `log-bluetooth>=2`**. Failures show
  `[bluetooth uart] error=…` / `[bluetooth] drop …` / `BT_EN write failed …`.
- Cross-check (t4-invert): its rebuilt `candidate-7035j-wifi-bt` (vb `36b35bf5…`) has
  byte-identical FAT parts + TOML to this 7035i (verified: addon `d68b7197…`, trustcache
  `382de5f6…`, TOML `0c1e6a5d…`, args 1009) — only FAT metadata/allocation differs, so both
  are the same logical Wi-Fi+BT image; **use 7035i as the one Wi-Fi+BT image**. For a
  BT-only isolation test t4 built `candidate-7035g-bt` (7035g + ` bluetooth=1`, addon 34/tc
  11 untouched; vb `13bc5041…`, payload `c2826db7…`). Details in
  `artifacts/t4-invert-bt-and-wifi-addon-notes.md`.

## Root-image rebuild route (not recommended; for completeness)

- Source root image: `D:\mipad\build\userdata\userdata-root.img` 17,603,493,888 B (SHNGROOT v2,
  OS/SystemOS/App windows + OS.vroot/SystemOS.vroot/App.vroot), built by workflow
  `build-uke-userdata-root` (file `build-userdata-root.yml`, core pinned `1b9e53a2`,
  artifact `uke-userdata-root` id 17840525246, run 51759333113; ~45 min on macos-26;
  raw image is ~14.3 GB gz).
- That workflow builds the root from the IPSW + signed policy headers and has **no Wi-Fi
  userland step**; re-running it as-is would reproduce the same missing supplicant. To get
  the upstream cache/supplicant layout you would have to modify the OS image (add
  `/usr/libexec/unixnu-wpa_supplicant`, `/private/var/ngpu/etc/wifi/`, replace
  `/System/Library/xpc/launchd.plist{,.sig}` with the artifact's cache) **before** vroot
  tables + signed `manifest.header.bin` are derived, i.e. change `build-userdata-root-img.py`
  and the fork workflow, then rebuild.
- Flashing `userdata` (17.6 GB, ~6.3 min, 57 sparse chunks, measured 377–384 s) overwrites
  the whole userdata partition → root + Data; with 7035g args having **no `data-reset=1`**
  the 87 GiB auto-login Data is not reseeded automatically, so you would also need to reflash
  a payload with `data-reset=1` (7035e-style, 1010 B) or rebuild the seed. This is why the
  addon route (vendor_boot only, ~seconds, Data retained) is preferred.

## Other missing userland / SSH (separate, optional)

- Root image lacks `unixnu-wpa_supplicant` (fixed here), `unixnu-absentd` is in the addon
  (hash in seg3, runs), `wifid` is absent from `/usr/libexec` but `airportd` runs and drives
  scans/Apple80211 in the 7035e log; no `wifid` is needed for the supplicant path.
- SSH: root image has `/usr/sbin/sshd` + `/System/Library/LaunchDaemons/ssh.plist`, but the
  job is `Disabled=true`; there is no `/etc/ssh` in root (host keys must be generated), no
  `authorized_keys` or `ssh-ed25519/ssh-rsa` in the 7035g seed, and the 7035g AutoLogin
  scripts do not enable SSH. Upstream's `make-macos-autologin-addon.py` enables it with an
  addon job: `launchctl enable system/com.openssh.sshd; launchctl bootstrap system
  /System/Library/LaunchDaemons/ssh.plist`, plus a `--ssh-public-key` written to
  `~/.ssh/authorized_keys`. A later addon job + script can do the same without root rebuild
  (shell scripts need no trustcache entry) — do this after Wi-Fi works, and generate a
  dedicated keypair for the tablet.
