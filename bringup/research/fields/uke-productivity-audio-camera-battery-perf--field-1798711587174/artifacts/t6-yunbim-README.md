# UniXNU-uke-macos

**Native macOS 27.3 on Xiaomi Pad 7 / POCO Pad X1 (`uke`)**

[English](README.md) | [简体中文](README.zh-CN.md)

The Xiaomi Pad 7 and POCO Pad X1 (codename `uke`; regional builds also use codenames such as `uke_p` and `uke_eea_global`) can run macOS directly on the Snapdragon 7+ Gen 3 (SM7675) platform. Native multi-touch, Metal graphics acceleration, Wi-Fi, Bluetooth, quad-speaker audio and UFS storage are all usable on the built-in 3.2K display.

This is not a virtual machine, remote desktop or emulator: the XNU kernel runs directly on the tablet hardware.

The project is a device port built on [UniXNU](https://github.com/UniXNU/UniXNU) and the [UniXNU-uke](https://github.com/Allenwdk/UniXNU-uke) board support. The hardware target and validation configuration is **Xiaomi Pad 7, 8 GiB RAM + 128 GiB storage**.

[Highlights](#highlights) · [Status](#status) · [Installation](#installation) · [Troubleshooting](#troubleshooting) · [FAQ](#faq) · [Button shortcuts](#button-shortcuts) · [Build from source](#build-from-source-and-repacking) · [License](#license)

---

## Highlights

- **Native execution**: XNU drives the hardware directly with all eight CPU cores enabled; no VM or emulator.
- **Touch-first macOS**: 3.2K built-in touchscreen with native multi-touch and an on-screen keyboard, usable without an external keyboard or mouse.
- **Hardware acceleration**: Adreno 732 provides native Metal acceleration through NativeMetal.
- **Daily-use hardware support**: Wi-Fi, Bluetooth, 108 GiB built-in storage, quad speakers and microphone, battery charging, sleep/wake, shutdown and restart.
- **Physical button shortcuts**: power and volume button combinations control screenshots, mute, the on-screen keyboard, sleep and the power menu.
- **Open source**: kernel and driver patches, image packaging tools and button-shortcut app sources are included in this repository.

### Supported device names

| Device | Model / regional codename |
| --- | --- |
| Xiaomi Pad 7 (小米平板 7) | `uke`; China `2410CRP4CC`, global `2410CRP4CG` |
| POCO Pad X1 | `uke` / `uke_p` / `uke_eea_global` (regional firmware) |

All of these are the same `uke` device family. The release images target the Xiaomi Pad 7 8 GiB + 128 GiB configuration; other capacities and POCO Pad X1 are untested and may need a repacked `vendor_boot` or a regenerated Data seed.

---

## Status

✅ Working　🟡 Partial　❌ Not available

### System and performance

| Status | Feature | Notes |
| :---: | --- | --- |
| ✅ | OS | macOS 27.3 (`26C5035r`, `arm64e`); boots to the desktop and runs arm64 applications |
| ✅ | Boot chain | UEFI → UniXNU menu → XNU; 3-second default timeout; menu navigable with volume and power buttons |
| ✅ | Performance | All eight Snapdragon 7+ Gen 3 cores enabled; about 6 GiB usable on 8 GiB models |
| ✅ | Storage | Native UFS; 108 GiB APFS Data volume created automatically on first boot and preserved across restarts |
| ✅ | Graphics | Adreno 732 native Metal acceleration (NativeMetal); desktop, browser and Metal applications render normally |
| 🟡 | Application compatibility | Flutter / Metal applications and WeChat/QQ work (upstream-verified) |
| ❌ | System OTA updates, FileVault | Not supported |
| ❌ | x86 applications | arm64 only |

### Display and input

| Status | Feature | Notes |
| :---: | --- | --- |
| ✅ | Built-in display | 3200×2136 at 120 Hz; manual backlight brightness control |
| ✅ | Touchscreen | Native multi-touch with taps, drags and scrolling |
| 🟡 | On-screen keyboard | Opens and closes normally; the first open takes several seconds |
| 🟡 | Stylus | Focus Pen Pro writing and pressure sensitivity (upstream-verified; not re-tested in this configuration) |
| 🟡 | Keyboard cover | Typing, backlight, trackpad and close-to-sleep (upstream-verified; not re-tested in this configuration) |
| 🟡 | External display | DisplayPort over USB-C, extended or mirrored (upstream-verified; not re-tested in this configuration) |
| ❌ | Auto brightness | Ambient light sensor is not adapted |

### Networking and peripherals

| Status | Feature | Notes |
| :---: | --- | --- |
| ✅ | Wi-Fi | Connect to Wi-Fi, obtain an address automatically, join saved networks automatically and reconnect after sleep/wake |
| ❌ | AirDrop, Continuity | AWDL is disabled by default; AirDrop, Handoff, iPhone Mirroring and related features are unavailable |
| ✅ | Bluetooth | Pair Bluetooth keyboards, mice and audio devices |
| ✅ | USB-C | Charging and data transfer |
| 🟡 | USB-C peripherals | Docks, USB keyboards/mice, flash drives and USB audio devices (upstream-verified; not re-tested in this configuration) |

### Power

| Status | Feature | Notes |
| :---: | --- | --- |
| ✅ | Battery and charging | Battery percentage and charging state; charge level increases while charging |
| ✅ | Sleep and wake | Power-button sleep and wake; display turns off after locking |
| ✅ | Shutdown and restart | Shutdown and restart work from both the UniXNU menu and the macOS power menu |

### Audio and video

| Status | Feature | Notes |
| :---: | --- | --- |
| ✅ | Audio | Stereo playback through four speakers and recording through the built-in microphone |
| 🟡 | Video playback | H.264 / HEVC hardware decoding; some web videos and long playback still need work |
| ❌ | Cameras | Not adapted |

### Other

| Status | Feature | Notes |
| :---: | --- | --- |
| ✅ | Time and time zone | System time and network time zone synchronize automatically |
| ❌ | Some Apple services | Applications relying on DRM or private Apple services (e.g. Apple Music) may not work |

### Known limitations

- The supplied images target the Xiaomi Pad 7 `uke` 8 GiB + 128 GiB configuration. Other storage capacities need a Data seed generated for that capacity; POCO Pad X1 and other regional builds are untested and may require repacking with your own stock `vendor_boot.img`.
- The supplied `vendor_boot_uke.img` uses the stock DTB, bootconfig and vbmeta from HyperOS 4.0.5.0 (`XOZCNXM`). Bootloader must be unlocked.
- The on-screen keyboard takes several seconds to open for the first time.
- Auto brightness, cameras and parts of video playback are not ready yet.
- This repository does not include Apple IPSW files, macOS installers or complete stock firmware.

---

## Installation

> **Installation erases all data on the tablet.** The first boot recreates the macOS Data volume; Android / HyperOS data is not preserved. Back up anything important first.

### Before you start

- Xiaomi Pad 7 (`uke`) or POCO Pad X1; the release images target 8 GiB + 128 GiB
- Bootloader unlocked (Xiaomi Mi Unlock; unlocking erases user data)
- A computer with Android [Platform-Tools](https://developer.android.com/tools/releases/platform-tools) (`adb` / `fastboot`) on Windows, macOS or Linux
- A USB-C data cable and at least 50% battery
- A backup of the current `boot_a` / `boot_b` and `vendor_boot_a` / `vendor_boot_b` partitions, or the matching official HyperOS Fastboot ROM, for rollback
- HyperOS 4.0.5.0 (`XOZCNXM`) stock firmware is the reference base for the supplied `vendor_boot_uke.img`. If your tablet runs a different regional build, repack the payload with your own stock `vendor_boot.img` (see below).

Check the device before flashing:

```bash
adb reboot bootloader          # or hold Volume Down + Power while off
fastboot devices
fastboot getvar product        # must report: product: uke
fastboot getvar unlocked       # must report: unlocked: yes
fastboot getvar current-slot   # a or b
```

If `product` is not `uke`, stop — the images are for a different device. If your bootloader supports `fastboot fetch`, back up the stock boot partitions now; otherwise keep the official Fastboot ROM for your region.

```bash
# Optional; requires bootloader support for `fastboot fetch`
fastboot fetch boot_a boot_a-stock.img
fastboot fetch boot_b boot_b-stock.img
fastboot fetch vendor_boot_a vendor_boot_a-stock.img
fastboot fetch vendor_boot_b vendor_boot_b-stock.img
```

### Using your own stock `vendor_boot.img` (other regional builds)

The supplied `vendor_boot_uke.img` keeps the DTB, bootconfig and vbmeta from HyperOS 4.0.5.0 `XOZCNXM`. On another regional build (for example `uke_eea_global`), extract `vendor_boot.img` from the matching official Fastboot ROM and rebuild the image around the release payload:

```bash
python3 tools/repack-payload.py \
  --vendor-boot vendor_boot_uke.img \
  --base-vendor-boot /path/to/stock/vendor_boot.img \
  --tiano /path/to/TianoCompress \
  --output vendor_boot_uke_local.img
```

Use `vendor_boot_uke_local.img` in place of `vendor_boot_uke.img` below. The tool needs Python 3, `mtools` and EDK II `TianoCompress`; see [`tools/README.md`](tools/README.md). If your tablet has a different storage capacity, generate a matching Data seed first (see [`docs/source-build.md`](docs/source-build.md) §3.1) and add `--seed data-seed-<capacity>.dbr`.

### Download and verify

Download `boot_uke.img`, `vendor_boot_uke.img`, `UKEButtons.zip` and `SHA256SUMS` from the [Releases](https://github.com/yunbim/UniXNU-uke-macos/releases) page.

| File | Size | Purpose |
| --- | ---: | --- |
| `boot_uke.img` | 2,428,928 bytes | UEFI image; flash to `boot_a` / `boot_b` |
| `vendor_boot_uke.img` | 100,663,296 bytes (96 MiB) | vendor_boot v4 with the macOS 27.3 kernel and 108 GiB Data seed; flash to `vendor_boot_a` / `vendor_boot_b` |
| `UKEButtons.zip` | 380,373 bytes | Optional physical button-shortcut app (arm64) |

```text
6ca68b0f9dc261969d648af66a81779a5ddcac28fcb23db247fc5883ab1f5fe8  boot_uke.img
e378d817c49e3622cfa71e99981dd19de03ab85faade8ff94c315b4ba7e8af2f  vendor_boot_uke.img
417212bacdb3f065289a114074470da91ae7658175de560e5901e5b3d8e5cc49  UKEButtons.zip
```

```bash
# macOS / Linux
shasum -a 256 -c SHA256SUMS

# Windows PowerShell
Get-FileHash .\boot_uke.img, .\vendor_boot_uke.img, .\UKEButtons.zip -Algorithm SHA256
```

### Flash

> The commands below work from either slot; check `fastboot getvar current-slot` first.

1. Confirm the tablet is detected:

   ```bash
   fastboot devices
   ```

2. Flash `boot` and `vendor_boot` to both slots:

   ```bash
   fastboot flash boot_a boot_uke.img
   fastboot flash boot_b boot_uke.img
   fastboot flash vendor_boot_a vendor_boot_uke.img    # or vendor_boot_uke_local.img
   fastboot flash vendor_boot_b vendor_boot_uke.img    # or vendor_boot_uke_local.img
   fastboot --set-active=a
   fastboot reboot
   ```

   Flash only these four partitions. Do not flash `vbmeta`, `super`, `userdata`, `dtbo`, `modem` or other partitions. Stop immediately if any command reports an error.

3. First boot:
   - After the `Project Silicium for Xiaomi Pad 7` splash screen, the UniXNU menu appears.
   - `macOS 27.3` is selected by default and starts automatically after 3 seconds. Use the volume buttons to move and the power button to confirm; the menu also offers `Restart` and `Power off`.
   - On first boot macOS initializes the 108 GiB Data volume. This can take a while; do not power off the tablet.
   - Default local account: **`uke` / `uke`**. Change the password after the first login.

4. If changing the password hits AKS / `ODErrorCredentialsOperationFailed`, run this from Terminal with the default account, then change the password in System Settings or with `passwd`:

   ```bash
   sudo dscl . -append /Users/uke AuthenticationAuthority ";DisabledTags;SecureToken"
   ```

### Rollback

- Flash the backed-up `boot_a` / `boot_b` and `vendor_boot_a` / `vendor_boot_b` images, or
- Flash the complete official Xiaomi HyperOS Fastboot ROM for your region.
- Do not run `fastboot flashing lock` / `flash_all_lock` while the custom system is installed or bootable.

---

## Troubleshooting

- **Any fastboot command fails**: stop and do not continue to the next command. Reconnect the cable/USB port, check `fastboot devices`, and confirm `fastboot getvar product` reports `uke`.
- **Stuck on the splash screen or boot loop**: confirm both `boot_a`/`boot_b` and both `vendor_boot_a`/`vendor_boot_b` were flashed successfully. If the tablet was not on HyperOS 4.0.5.0 `XOZCNXM`, repack `vendor_boot_uke.img` with your own stock `vendor_boot.img` as shown above. To recover, flash the backed-up stock partitions or the official HyperOS Fastboot ROM.
- **Free space is smaller than expected**: the Data seed does not match your storage capacity. Generate a seed with the matching `--gib` value (see [`docs/source-build.md`](docs/source-build.md) §3.1) and pass it to `tools/repack-payload.py --seed`.
- **On-screen keyboard is slow the first time**: the first popup takes a few seconds on the current build; this is expected. Later opens and closes are faster.
- **Screenshots do nothing**: grant Screen & System Audio Recording permission to `UKEButtonsDaemon`; see [Button shortcuts](#button-shortcuts).

---

## FAQ

- **Which models are supported?** Xiaomi Pad 7 (2410CRP4CC / 2410CRP4CG) and POCO Pad X1, all using the `uke` platform (regional builds include `uke_p` and `uke_eea_global`). The release images target Xiaomi Pad 7 8 GiB + 128 GiB; other capacities and POCO Pad X1 are untested.
- **Will installation erase my data?** Yes. The first boot recreates the Data volume and Android / HyperOS data is not kept. Back up first and keep the official Fastboot ROM for rollback.
- **What is the default account?** Username `uke`, password `uke`; change it after the first login.
- **Why does the Release not include a macOS installer?** Apple IPSW files, macOS system images and complete stock firmware are not redistributed here. The prebuilt `vendor_boot_uke.img` already contains a bootable macOS 27.3 payload; source builds require your own Apple IPSW and device-specific inputs.
- **Can I keep a HyperOS dual boot?** The supplied images replace the boot chain on both slots; there is no dual-boot menu. Restore stock partitions or flash the official Fastboot ROM to return to HyperOS.
- **Why is AirDrop unavailable?** AWDL is disabled by default to keep Wi-Fi stable. AirDrop, Handoff, Continuity and iPhone Mirroring are therefore unavailable.
- **Does it work on a 256 GiB unit or POCO Pad X1?** The platform support targets `uke`, but this release's Data seed is sized for 128 GiB and its `vendor_boot` base comes from `XOZCNXM`. Regenerate the Data seed for another capacity and repack with your own stock `vendor_boot.img`; expect to verify hardware behavior yourself.

---

## Button shortcuts

Physical button shortcuts are provided by the optional `UKEButtons` companion app. It consists of a background daemon, `UKEButtonsDaemon`, and an on-demand usage window. The app is not bundled in the system image; install it after the first boot into macOS:

1. Unzip `UKEButtons.zip` to obtain `UKEButtons.app`.
2. Put the repository's `uke-buttons/` directory and `UKEButtons.app` anywhere on the tablet.
3. Run the installer:

   ```bash
   sudo /path/to/uke-buttons/install.sh /path/to/UKEButtons.app
   ```

   The script installs the app to `/Applications/UKEButtons.app` and installs/loads the LaunchAgent `org.unixnu.uke-buttons`. Only `UKEButtonsDaemon` runs in the background; open the app manually to see the shortcut help window.

4. The first time you use full-screen screenshot (Power + Volume Down), allow `UKEButtonsDaemon` in **System Settings → Privacy & Security → Screen & System Audio Recording**. If it is not listed, click `+` and add `/Applications/UKEButtons.app/Contents/MacOS/UKEButtonsDaemon`.

| Button action | Result |
| --- | --- |
| Double-press Power | Open the system screenshot tool (Shift-Command-5) |
| Triple-press Power | Toggle mute / restore volume |
| Power + Volume Down | Full-screen screenshot (equivalent to Shift-Command-3; follows the system's save/clipboard settings) |
| Power + Volume Up | Toggle the on-screen keyboard |
| Single-press Power | Sleep (about 0.3 s delay to detect double/triple presses) |
| Long-press Power | System power menu |
| Single-press Volume | Normal volume adjustment (about 0.1 s debounce) |

Sources live in [`uke-buttons/`](uke-buttons/). On macOS, `cd uke-buttons && ./build.sh` rebuilds the app (Xcode Command Line Tools required).

---

## Build from source and repacking

Repository layout:

| Path | Contents |
| --- | --- |
| `patches/` | Source patches against the pinned UniXNU upstream revisions |
| `tools/` | `vendor_boot` repacking/packing tools and payload helpers |
| `uke-buttons/` | Button-shortcut app and daemon sources, installer and build script |
| `docs/source-build.md` | Full build and repack notes (Chinese) |
| `release/` | Release manifest and checksums |

End-to-end reproduction checklist:

1. **Prepare the upstream trees** at the commits pinned in [`patches/README.md`](patches/README.md), then apply all four patches:
   `UniXNU-core.patch`, `UniXNU-m-uefi.patch`, `UniXNU-uke.patch`, `uefi-uke.patch`.
2. **Build UEFI** (`boot_uke.img`) with `uefi-uke` in `RELEASE` mode; follow [`docs/source-build.md`](docs/source-build.md) §2.
3. **Build the macOS 27.3 XNU payload** with UniXNU's build flow using your own decrypted Apple IPSW for build `26C5035r`, device-specific unique chip ID, trust cache, GPU addon and ADT inputs; follow [`docs/source-build.md`](docs/source-build.md) §3 and the [UniXNU build documentation](https://unixnu.com/building).
4. **Generate the 108 GiB APFS Data seed** with `UniXNU/scripts/make-macos-data-seed.py` (default local user `uke` / `uke`), or use a `--gib` value matching your tablet's capacity; see [`docs/source-build.md`](docs/source-build.md) §3.1.
5. **Build `vendor_boot_uke.img`** using a stock `vendor_boot.img` matching your firmware:
   - From the prebuilt Release payload plus your own stock image:
     `tools/repack-payload.py --vendor-boot vendor_boot_uke.img --base-vendor-boot stock/vendor_boot.img --seed data-seed-generic.dbr --tiano /path/to/TianoCompress --output vendor_boot_uke_local.img`
   - Or from your own built `payload.uefi`:
     `tools/pack-vendor-boot.py --stock stock/vendor_boot.img --payload payload.uefi --output vendor_boot_uke.img`

   The reference stock `vendor_boot.img` from HyperOS 4.0.5.0 `XOZCNXM` has SHA-256 `6bdb2587a67edfc010e6394b5412d140f120b3f27256390af5c33baf43635ea2`.
6. **Build the physical button-shortcut app**: `cd uke-buttons && ./build.sh`; the output is `uke-buttons/build/UKEButtons.app`.
7. **Flash and verify** following [Installation](#installation).

`tools/repack-payload.py` decodes the release payload, optionally replaces `scratch-data.img`, strips diagnostic kernel args (`-v`, `-uketextconsole`, `debug=0x14a`) and the `Tools` menu entry, updates the title to `macOS 27.3`, and writes a 96 MiB `vendor_boot` image. `--base-vendor-boot` lets you keep the DTB/bootconfig/vbmeta from your own stock `vendor_boot.img` while reusing the release payload.

Full notes, commands and the seed generation step are in [`docs/source-build.md`](docs/source-build.md) and [`patches/README.md`](patches/README.md).

---

## License

This project builds on the following UniXNU upstream work, retaining its copyrights and licenses:

- [UniXNU](https://github.com/UniXNU/UniXNU) ([unixnu.com](https://unixnu.com)) — UEFI boot framework, boot menu, DarwinBoot, XNU patches and driver framework
- [UniXNU-uke](https://github.com/Allenwdk/UniXNU-uke) — Xiaomi Pad 7 (`uke`) board support and driver adaptation
- [Allenwdk/UniXNU](https://github.com/Allenwdk/UniXNU) — UKE boot menu and board configuration
- [Allenwdk/uefi-uke](https://github.com/Allenwdk/uefi-uke) — Xiaomi Pad 7 UEFI firmware
- [TongHuaQWQ/UniXNU](https://github.com/TongHuaQWQ/UniXNU) — `UniXNU-core.patch` baseline
- [TongHuaQWQ/macOS-ForUke](https://github.com/TongHuaQWQ/macOS-ForUke) — macOS For UKE documentation and board reference
- EDK II / Mu Basecore and Apple XNU open-source patches

This project's patches, tools and button-shortcut app are released under the **BSD-2-Clause-Patent** license; see [`LICENSE`](LICENSE). Third-party components remain under their own licenses.

`vendor_boot_uke.img` retains the stock DTB, bootconfig and vbmeta header from Xiaomi HyperOS 4.0.5.0 `vendor_boot` and only replaces the boot payload. If redistribution of stock firmware fragments is restricted in your region, use `tools/repack-payload.py` / `tools/pack-vendor-boot.py` with your own stock image.

## Disclaimer

This is an unofficial project, not affiliated with Xiaomi, Qualcomm or Apple, and comes with no warranty. Flashing can erase data, prevent booting or damage hardware; proceed at your own risk and flash only the `boot` and `vendor_boot` partitions described here.

Apple, macOS, Xiaomi, Xiaomi Pad, Qualcomm and Snapdragon are trademarks of their respective owners.
