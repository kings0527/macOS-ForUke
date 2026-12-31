# UniXNU-uke-macOS

> **Primary Recommended Target: Native 16 KiB Pages (2026-12-29 · 8-Min Zero-Queue Linux CI Hardware-Verified)** — Bare-metal native **macOS 27.3 ("Golden Gate", `26C5035r`)** on **Xiaomi Pad 7 / POCO Pad X1 (`uke`, Qualcomm SM7675 / Snapdragon 7+ Gen 3, Adreno 732, 8 GB & 12 GB RAM SKUs)** via UEFI & [UniXNU](https://github.com/UniXNU/UniXNU). **Not an emulator or remote desktop** — macOS boots and runs natively on Snapdragon silicon with **16 KiB ARM64 pages (`hw.pagesize = 16384`)**.
>
> Companion Updater: [**UniXNU-Updater**](https://github.com/TongHuaQWQ/UniXNU-Updater) (free & open-source, 8G/12G auto-detect, personal Fork CI builds & rollback) · AI Coding Assistant Guide: [**AGENTS.md**](AGENTS.md)
>
> **Special Thanks:** Deep thanks to [**@Allenwdk**](https://github.com/Allenwdk) for pioneering and maintaining [`Allenwdk/UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke), [`Allenwdk/UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common), and [`Allenwdk/uefi-uke`](https://github.com/Allenwdk/uefi-uke), as well as the upstream [**UniXNU**](https://github.com/UniXNU/UniXNU) project.

[中文文档 (README.zh-CN.md)](README.zh-CN.md) · [AI Agent Guide (AGENTS.md)](AGENTS.md) · [🌟 Cloud Linux CI Guide](docs/BUILD-GITHUB-ACTIONS.md) · [WSL2 Guide](docs/BUILD-WSL.md) · [macOS Local Guide](docs/BUILD-MACOS-LOCAL.md) · [UniXNU Building Guide](https://unixnu.com/building)

> [!IMPORTANT]
> **No Proprietary Assets Distributed:** This repository contains **only** board configuration, device trees, open-source drivers/probes, build scripts, and patches. Apple IPSW / KDK / trust cache / Data seed and Qualcomm signed firmware binaries (`gen71100`, modem, ADSP, WCN6750, sensors) must be supplied locally from your own device/Apple downloads and are never committed to any repository.

### Daily-Driver Feature Highlights
- **Official Xiaomi Magnetic Keyboard & Native Multitouch Trackpad**: Full support for the stock Xiaomi Pad 7 Pogo keyboard cover (`WN8030` + CN QTEE `devauth` zero-disconnect, keyboard backlight, magnetic lid sleep/wake) and 120 Hz native `AppleMultitouchDriver` trackpad (multi-finger gestures, inertia scrolling, pinch-to-zoom)
- **True Tone, Night Shift & Auto-Brightness**: Native macOS `CoreBrightness` integration with dual-half hardware PCC 4.0 **True Tone** & Night Shift, **boot-independent Auto-Brightness** (works with or without the keyboard cover), and 800-nit linear backlight
- **144 Hz Display & 4-Way Auto-Rotation**: SM7675 DPU 9.x 3-layer hardware composition + hardware cursor + `DMA2+DMA3` MPO direct scanout + real hardware VSync + QSEED4 scaling + accelerometer-driven 4-way auto-rotation
- **Complete Media & Connectivity**: Built-in quad speakers (4×FS19xx), built-in mic (WCD939x), SM7675 Iris 3.0 4K HW video decode (H.264/HEVC), WCN6750 Wi-Fi & Bluetooth audio, USB OTG, fast charging & deep sleep
- **Native 16 KiB Performance & Zero-Queue Cloud Builds**: Geekbench 6 CPU `1,302 / 3,925`, Metal `10,561`, UFS 4.0 `3.22 GB/s`; **~8-minute pure Linux** GitHub Actions CI builds + wireless OTA via [`UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater)

---

## 1. Hardware-Verified Status (2026-12-29 · Native 16 KiB `exp16k-r82t` & Linux CI Run `52504140963`)

| Area | Status | Hardware Evidence (`exp16k-r1`–`r82t` & Linux CI) |
| --- | --- | --- |
| **Native 16 KiB Kernel, 3-Cluster AMP & HW Crypto** | ✅ **CPU `1,302` / `3,925`** | Native ARM64 **16 KiB** pages (`hw.pagesize=16384`, 32 KiB kernel stacks) + native **`1P (Cortex-X4 2.8 GHz) + 4M (A720) + 3E (A520)`** 3-cluster scheduling (`csw_needed` / `thread_select` dual-gate X4 up-migration) + official EL0 `SSBS=1` + ARMv8 `AES/SHA1/SHA256/PMULL` crypto + **7.19 GiB RAM** (8/12 GB universal single kernel) & encrypted UFS swap policy. Geekbench 6.7.3: **Single-Core `1,302` (+56.5%), Multi-Core `3,925` (+54.1%, ~80.9% of stock Android)** |
| **Adreno 732 GPU, `NativeMetal V2` V3b + PR #102 & `Adreno740` 16K SMMU Slab** | ✅ **Metal `10,561`** | Adreno 732 (`0x43030b00`) running **`TongHuaQWQ/NativeMetal@7035cd1`** (A732 V3b: 8 MiB HW-VSC, Binning VS, Empty-Tile Skip, Per-Draw SDS, Bpp-aware 768 KiB CCU, persistent `air-v3+pso-v1` cache + **PR #102 Mesa `ir3_spill` fix for Safari/WebKit >2 GiB OOM**) + **`Adreno740` 16K 4×4K SMMU Page-Table Slab** (-75% GPU page-table wired RAM) + **3.2 MiB GPU LLCC** + 9-step DCVS + **`TurnipDarwinWSI` v13 Vulkan 1.4**. Geekbench 6 Metal: **`10,561`** (`3-MRT +65.3%`, `UKE GPU1: F0`) |
| **SM7675 DPU 9.x `DMA2+DMA3` MPO, 3-Layer, HW VSync, True Tone & Independent Auto-Brightness** | ✅ **`5.58 µs/flip`** | Official `GopFramebuffer@379eaa8` + `#30` **3-layer hardware composition** (`VIG0/VIG1` UBWC 4.0 + `DMA0` 1:1 cursor) + **`DMA2+DMA3` hardware MPO direct scanout** (`UkeDpu9Overlay`, **`5.58 µs/flip`**) + **QSEED4 v3.2 12-register HW scaling & 4-way auto-rotation** + **INTID 115 HW VSync IRQ** (`disp_rej rej=0`, `ubwc_diag errs=0`) + native `CoreBrightness` dual-half `DSPP0/1` PCC 4.0 True Tone & Night Shift + **boot-independent `UkeAlsHidService` auto-brightness** (no keyboard required) + 800-nit linear backlight + 144 Hz |
| **SM7675 Iris 3.0 VPU (`QcomIris@3944d59`)** | ✅ **444 MHz VPU** | Hardware-verified `UKE Iris: PAS and HFI startup and shutdown passed (mvs0=444 MHz)`, `kern.vt_paravirt=2`, `VTIsHardwareDecodeSupported(avc1=True, hvc1=True, av01=False)` — strictly clamped to SM7675 specs (`4096×4096` / `34,560 MB`, `UBWC_HBB=15`, 10-bit `256`-byte alignment) |
| **Storage (UFSHCI 4.0 MCQ / 3.1 Auto)** | ✅ **3.22 GB/s read** | Primary 256/512 GB UFS 4.0 runs native 8-queue lock-free MCQ (`ShengUfs#21` 16 KiB alignment: `SEQ 1M QD=24` read **3215.5 MB/s**, `QD=16` write **2845.7 MB/s**, 4K random read **80,298 IOPS**); 8+128 GB UFS 3.1 auto-detects `bSpecVersion < 0x0400` and stays in Legacy single-doorbell mode without affecting 256 GB units |
| **Audio, Mic, Wi-Fi, AWDL & BT** | ✅ **Hardware-verified** | 4×FS19xx quad speakers (`LPAIF_VA` 4ch TDM) + WCD939x SoundWire mic (`48 kHz`, ~30 ms latency) + WCN6750 (`ath11k` AHB WB-IS coherent DMA, `awdl0` active, native Wi-Fi DHCP without `DHCP-en0` hijack) + `QcaBluetooth` (3 Mbaud BT audio) |
| **Keyboard Cover, Trackpad & Power** | ✅ **Hardware-verified** | `nanosic,803` / `WN8030` (`MCU_Upgrade.bin` `82,740 B` + CN `devauth` TA `147,544 B` in `__UNIXNU_RO,__firmware`, zero 60 s disconnects) + `UkeMagicTrackpad` (`120.0 Hz` native `AppleMultitouchDriver`) + true deep sleep, magnetic lid sleep/wake, clean reboot, power-off & fast charging |
| **GUI Auth, SEP AppVault & Gunyah EL2 VMM** | ✅ **Hardware-verified** | Fail-Closed `MinimalAppleACM` (`acm=3`) + `MinimalAppleSEP` (`sep=3`, QTEE + UFS RPMB + UID-isolated AppVault `UXP3`) + `AppleKeyStoreState@2051df3` + `UkeGunyahService` ABI v2 (`gunyah-probe=1`, 2 GiB on-demand CMA, 16K host → 4K ARM64 Linux SMP / Docker / `Gunyah-VK`) |
| **8-Min Zero-Queue Linux CI + Streaming CN Firmware + OTA** | ✅ **Run `52504140963`** | **`build-kernel-linux.yml`** (`ubuntu-latest` + `iig.cpp` `OSMemberFunctionCast` PAC re-sign + automated `arm64e ptrauth` gate + mandatory 16K gate + Ed25519 signing, **~8 min zero queue**) + `fetch-xiaomi-firmware.yml` streaming CN ROM `OS2.0.8.0.VOZCNXM` (`v3-cn`) + standalone `build-nativemetal-v2.yml` / `build-apple-auth-store.yml` + [`UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) |

---

## 2. Build & Packaging Guide (Cloud Linux CI / WSL2 / macOS Local)

> **Step-by-step anti-skip guides (mandatory latest pull, Actions-style Qualcomm firmware extraction, skip Setup Assistant + locale/timezone/password prompt, mandatory userland check)**:
> - 🌟 **[GitHub Actions Pure Linux Cloud Build (Recommended — ~8 min, zero queue)](docs/BUILD-GITHUB-ACTIONS.md)**
> - **[Windows WSL2 (Ubuntu) Local Build Guide](docs/BUILD-WSL.md)**
> - **[macOS (Xcode) Local Build Guide](docs/BUILD-MACOS-LOCAL.md)**

This repository decouples the **16 KiB XNU kernel** and **`NativeAdrenoMetalV2` GPU plugin** into independent workflows so either can be built or updated without rebuilding the other.

### 2.1 Option A: GitHub Actions Cloud Build (Recommended — 8-Min Zero-Queue Linux CI, No Local Mac Required)

Fork this repository and enable **Actions** to build both components (stock Xiaomi firmware is streamed automatically from Xiaomi CDN CN ROM `OS2.0.8.0.VOZCNXM`):

1. **Build Native 16 KiB Kernel**:
   - **Linux Engine (Default & Recommended, ~8 min zero macOS queue, hardware-verified Run `52504140963`)**: Actions → **`build-uke-kernel-linux`** → Run workflow → downloads **`uke-kernel-min-linux`** (`kernel.macho`, `kernel.macho.sha256`, optional Ed25519 `kernel.macho.sig`, `native/native.macho`, `kernel.json`).
   - **macOS Engine (Alternative)**: Actions → **`build-uke-kernel-min`** → Run workflow → downloads **`uke-kernel-min`** with the same artifact layout.
   - Defaults: `defconfig=uke-macos_defconfig`, `core_repository=TongHuaQWQ/UniXNU`, `core_ref=macos`, `skip_prelink=false`, `ram_sku=auto` (universal 8/12 GB 16K kernel), `include_apple_auth_store=false`.
   - **8+128 GB Units**: Use the exact same universal 16K kernel & UEFI (UFS 3.1 auto-falls back to Legacy single-doorbell mode without touching 256 GB UFS 4.0); for first-time Data setup, dispatch Actions → **`build-uke-data-seed`** with **`data_gib=80`** instead of `192` (see [`AGENTS.md §3.6`](AGENTS.md#36-storage-architecture-256-gb-ufs-40-primary-8128-gb-ufs-31-auto-compatible)).
2. **Build `NativeAdrenoMetalV2` GPU Plugin** (Actions → **`build-nativemetal-v2`** → Run workflow):
   - Leave inputs blank to build the `feeds.toml`-pinned **`TongHuaQWQ/NativeMetal@7035cd1`** (Adreno 732 V3b HW-VSC + PR #102 Mesa `ir3_spill` fix) + pinned Mesa `85fda3b36405`.
   - Downloads artifact **`uke-nativemetal-v2`** (`NativeAdrenoMetalV2.bundle` + SHA-256) in a few minutes without rebuilding XNU.
3. **On-Device Updates & Rollback**:
   - Use the free open-source companion app [**UniXNU-Updater**](https://github.com/TongHuaQWQ/UniXNU-Updater) (defaults to zero-queue `build-kernel-linux.yml`, independent `NativeAdrenoMetalV2` updates, 8/12 GB auto-detection, persistent `trust-registry.json` CDHash management & rollback).

---

### 2.2 Option B: Build with an AI Agent (Antigravity / Claude Code / Codex / Cursor)

This repo ships a comprehensive agent handbook in [**AGENTS.md**](AGENTS.md) covering repository layout, GitHub CI dispatch, local macOS/Linux builds, validation scripts, and Apple `ld64` / Mesa pitfalls. Point your AI assistant at this repo and prompt:

> Read `AGENTS.md`, `board.toml`, `feeds.toml`, and `proprietary-files.txt` first, then help me build the native 16K macOS 27.3 kernel and `NativeAdrenoMetalV2` for Xiaomi Pad 7 (`uke`) via GitHub Actions CI or local build (never commit any proprietary firmware or secrets).

---

### 2.3 Option C: Local Build (macOS / Linux)

Follows the official [UniXNU Building Guide](https://unixnu.com/building).

#### Prerequisites & Sibling Checkouts

```sh
mkdir -p ~/unixnu-work && cd ~/unixnu-work
git clone -b macos https://github.com/TongHuaQWQ/UniXNU.git
git clone https://github.com/TongHuaQWQ/UniXNU-uke-macOS.git
git clone https://github.com/Allenwdk/UniXNU-sm7675-common.git
git clone -b uke https://github.com/TongHuaQWQ/uefi-uke.git
```

1. Extract stock `uke` firmware per [`proprietary-files.txt`](proprietary-files.txt) into `UniXNU-uke-macOS/.cache/firmware/` (and copy `uke-gpu/` to `UniXNU/.cache/firmware/uke-gpu`).
2. Fetch locked Linux driver sources (`Ath12kWifi` & `QcomIris`):
   ```sh
   cd ~/unixnu-work/UniXNU-uke-macOS
   python3 drivers/Ath12kWifi/tools/fetch-sources.py
   python3 drivers/QcomIris/tools/fetch-sources.py
   ```
3. Build the 16 KiB XNU kernel & prelink:
   ```sh
   cd ~/unixnu-work/UniXNU
   cp ../UniXNU-uke-macOS/local.toml.example ../UniXNU-uke-macOS/local.toml
   ./unixnu fetch xnu libplatform libdispatch AvailabilityVersions libpthread \
                  corecrypto-2023 IOStorageFamily -D ../UniXNU-uke-macOS
   ./unixnu ipsw fetch -D ../UniXNU-uke-macOS
   ./unixnu defconfig bootstrap_defconfig -D ../UniXNU-uke-macOS
   ./unixnu build kernel --skip-prelink -D ../UniXNU-uke-macOS
   ./unixnu defconfig uke-macos_defconfig -D ../UniXNU-uke-macOS
   ./unixnu tree -D ../UniXNU-uke-macOS
   ./unixnu build kernel -D ../UniXNU-uke-macOS
   ```
4. Build `NativeAdrenoMetalV2.bundle` independently on macOS:
   ```sh
   python3 ~/unixnu-work/UniXNU-uke-macOS/scripts/build-nativemetal-v2.py \
     --source /path/to/NativeMetal \
     --mesa /path/to/mesa \
     --mesa-build /tmp/build-mesa \
     --output /tmp/out-nmv2
   ```
   > `NativeAdrenoMetalV2` is a userspace bundle, **not** linked into XNU. Under native AMFI, updating it only requires repacking `gpuaddon` + appending its CDHash to `owner-trust.bundle` inside `vendor_boot`.

### 2.4 Build Paired UEFI `boot.img` (32 MiB-Aligned for 16K)

```sh
cd ~/unixnu-work/UniXNU

# Build DEBUG SILICIUM_UEFI.fd (keep TARGET=DEBUG and PcdUkeUsbHandoff=1)
./unixnu build firmware -D ../UniXNU-uke-macOS --uefi ../uefi-uke

# Pack boot.img (empty ramdisk; payload lives in vendor_boot)
./unixnu bootimg -D ../UniXNU-uke-macOS \
  --uefi ../uefi-uke \
  --ramdisk none \
  -o out/boot-uke-16k.img
```

### 2.7 Flash & Return to Android

Always flash **paired** `boot` (UEFI) and `vendor_boot` (payload). **Do not wipe `userdata`** unless initializing the macOS root/Data image for the first time:

```sh
# Flash macOS 16K (paired boot + vendor_boot)
fastboot flash boot_a out/boot-uke-16k.img
fastboot flash vendor_boot_a out/vendor_boot-uke-16k.img
fastboot set_active a
fastboot reboot
```

**Return to stock Android** (restore stock `boot_a` & `vendor_boot_a` from your backup):
```sh
fastboot flash boot_a /path/to/stock/boot_a.img
fastboot flash vendor_boot_a /path/to/stock/vendor_boot_a.img
fastboot reboot
```

---

## 3. Post-Install Setup & Troubleshooting

### 3.1 Changing Login Password / Fixing `AKS Code: 0xe00002c7`

On macOS 27.3, a freshly provisioned admin user (`unixnu`) has no SecureToken yet. Run once on the tablet so **System Settings → Change Password** and `passwd` update ShadowHash directly:

```sh
sudo dscl . -append /Users/unixnu AuthenticationAuthority ";DisabledTags;SecureToken"
```

### 3.2 `MinimalAppleACM` + `MinimalAppleSEP` Password Auto-Sync (`acm=3 sep=3`)

```sh
clang -O2 -Wall -Wextra -Ipackage/minimal-applesep \
  -framework IOKit -framework CoreFoundation \
  tools/sep/uke_sep_tool.c -o /usr/local/bin/uke-sep-tool
sudo codesign -s - -f /usr/local/bin/uke-sep-tool

sudo cp tools/sep/com.uke.sep-sync.plist /Library/LaunchDaemons/
sudo chown root:wheel /Library/LaunchDaemons/com.uke.sep-sync.plist
sudo chmod 644 /Library/LaunchDaemons/com.uke.sep-sync.plist
sudo launchctl bootstrap system /Library/LaunchDaemons/com.uke.sep-sync.plist
sudo /usr/local/bin/uke-sep-tool status
```

### 3.3 4-Way Auto-Rotation (`uke-rotationsync`) & Gunyah EL2 Linux (`uke-vmm`)

```sh
# Auto-rotation daemon
clang -O2 -fobjc-arc -framework Foundation -framework IOKit -framework CoreGraphics \
  tools/rotationsync/uke-rotationsync.m -o /usr/local/bin/uke-rotationsync
sudo codesign -s - -f /usr/local/bin/uke-rotationsync

# Gunyah EL2 4K ARM64 Linux VMM
clang -O2 -Wall -Wextra -pthread -framework IOKit -framework CoreFoundation \
  -Ipackage tools/gunyah/uke-vmm.c -o /usr/local/bin/uke-vmm
sudo codesign -s - -f /usr/local/bin/uke-vmm
/usr/local/bin/uke-vmm info && /usr/local/bin/uke-vmm selftest
```

### 3.3.1 Userland Component Health Check (Mandatory for AI Agents)

Flashing `boot.img` / `vendor_boot.img` does not install rotation, Dynamic Island,
NPU/ANE, AppleAuthStore and other userland components. This repository ships a
machine-readable registry (`userland-components.json`) and a checker:

```sh
python3 scripts/check-userland-components.py            # human readable
python3 scripts/check-userland-components.py --strict   # non-zero if required/recommended missing
python3 scripts/check-userland-components.py --json     # for AI agents
```

Each component lists its files, launchd services, source/build location and a
`repair` command. Run the repair for every MISSING component until `--strict`
returns 0. Full details:

One-shot first install/repair (hot, no reboot): `sudo python3 scripts/install-userland-components.py --apply`.
The signed OTA list lives in `ota-changelog.json` `userland_updates` (raw files +
SHA-256 + Ed25519, no GitHub Release needed). [docs/USERLAND-COMPONENTS.md](docs/USERLAND-COMPONENTS.md).

### 3.4 Live Kernel Diagnostics & Charge Limit (`sysctl`)

```sh
sysctl hw.pagesize hw.memsize \
       hw.unixnu_dpu_ubwc_scanout kern.unixnu_dpu9_ubwc_diag \
       kern.unixnu_disp_rej kern.unixnu_dpu9_dma_diag \
       kern.unixnu_gpu_dcvs kern.unixnu_cpu_sched kern.vt_paravirt \
       kern.unixnu_charge_limit vm.swapusage vm.swapin_iotier_boost

# Hardware stop-charging / direct wall-power bypass (stock XM_PROP_NIGHT_CHARGING 0x37):
sudo sysctl -w kern.unixnu_charge_limit=80    # Stop charging at 80% and run on bypass power
sudo sysctl -w kern.unixnu_charge_limit=100   # Stop trickle charging at 100% (full bypass)
sudo sysctl -w kern.unixnu_charge_limit=0     # Disable limit (normal charging)
```

### 3.5 Reading the Persistent `userdata` Tail Kernel Log (32 MiB Ring in TWRP)

`board.toml` enables `log=1` (`UkeLastLog.c` + `ShengUfs`) by default: every 2 seconds the kernel writes a 16 KiB `UKELLOG1` record into the last **32 MiB** (8192 × 4 KiB blocks, ~68 min ring) of `userdata`, safely isolated from the macOS root/Data volumes.

If macOS fails to boot or SSH is unreachable, dump the tail log from **TWRP / Recovery**:

1. **Flash stock `boot_a` + `vendor_boot_a` as a pair to enter TWRP** (UniXNU `boot_a`/`vendor_boot_a` cannot boot Recovery):
   ```sh
   fastboot flash boot_a stock_boot_a.img
   fastboot flash vendor_boot_a stock_vendor_boot_a.img
   fastboot reboot recovery
   ```
2. **Pull the last 32 MiB of `userdata` via `adb`** (use `skip=` when reading):
   ```sh
   adb shell 'size=$(blockdev --getsz /dev/block/by-name/userdata); \
              skip=$((size/8-8192)); \
              echo "size=$size skip=$skip"; \
              dd if=/dev/block/by-name/userdata bs=4096 skip=$skip count=8192 of=/tmp/ukelog.bin'
   adb pull /tmp/ukelog.bin ukelog-latest.bin
   ```
3. **Decode and deduplicate with the bundled tool**:
   ```sh
   python3 tools/decode-ukelog.py ukelog-latest.bin -o boot-latest.log
   awk '!seen[$0]++' boot-latest.log > boot-latest.unique.log
   grep -aE "UkeLastLog:|UKE PANIC:|UKE TCH:|UKE WIFI|UKE BATTERY:" boot-latest.unique.log
   ```
4. **Return to macOS**: flash UniXNU `boot_a` + `vendor_boot_a` back as a pair and `fastboot reboot` (to clear old boot logs before a fresh capture, zero only the tail with `seek=$skip` — never omit `seek=$skip`).

---

## 4. Repository Structure & Related Repositories

| Path | Contents |
| --- | --- |
| `board.toml` | OS profile (`macos-27.3-uke`), memory map, ADT & kernel boot arguments |
| `feeds.toml` | Pinned SoC, driver and platform source revisions |
| `dts/uke.dts` | SM7675 / `uke` device tree (`dram_base = 0x80000000`, full 7.19 GiB adoption) |
| `package/` | Board-side drivers & probes (`UkeDpu9Backend`, `UkeDpu9Sysctl`, `UkeGunyah*`, `UkeAudioProbe`, `GpuPowerProbe`, `CpuFreqProbe`, `WifiAth11k`, `WifiAwdl`, `KeyboardCover`, `AppleARMBacklight`, `UkeSleep`, `minimal-appleacm`, `minimal-applesep`) |
| `drivers/` | Board driver trees (`Adreno740`, `AppleKeyStoreState`, `GopFramebuffer`, `QcomIris`, `ShengUfs`, `ArmCpu`, `Ath12kWifi`, `QcaBluetooth`, `QcomDwc3`, etc.) |
| `patches/exp-16k/` | 16 KiB kernel, memory/swap & codesign patch series |
| `tools/` | macOS userland tools (`tools/sep/`, `tools/rotationsync/`, `tools/gunyah/`) |

| Layer | Repository | Branch / Role |
| --- | --- | --- |
| **Core** | [`UniXNU/UniXNU`](https://github.com/UniXNU/UniXNU) / [`TongHuaQWQ/UniXNU-upstream`](https://github.com/TongHuaQWQ/UniXNU-upstream) | Core builder, ARM64 support & upstream PRs |
| **Device (macOS 16K)** | [`TongHuaQWQ/UniXNU-uke-macOS`](https://github.com/TongHuaQWQ/UniXNU-uke-macOS) (this repo) | `main` — **Primary Native 16 KiB** macOS 27.3 `uke` device repository |
| **Device (Upstream Fork)** | [`Allenwdk/UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke) / [`TongHuaQWQ/UniXNU-uke`](https://github.com/TongHuaQWQ/UniXNU-uke) | Official upstream `uke` device repo & PR fork |
| **Metal Frontend** | [`TongHuaQWQ/NativeMetal`](https://github.com/TongHuaQWQ/NativeMetal) (fork of [`UniXNU/NativeMetal`](https://github.com/UniXNU/NativeMetal)) | `pr/adreno-732-support` (`7035cd1`) — Adreno 732 V3b + PR #102 (Metal `10,561`) |
| **Vulkan WSI** | [`TongHuaQWQ/TurnipDarwinWSI`](https://github.com/TongHuaQWQ/TurnipDarwinWSI) | `main` (`3389637`) — v13 Vulkan 1.4 + DPU9 `DMA2+DMA3` MPO direct scanout |
| **GUI Updater** | [`TongHuaQWQ/UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) | `main` — Open-source OTA, cloud builds & `trust-registry.json` manager |
| **Bootloader** | [`TongHuaQWQ/DarwinBoot`](https://github.com/TongHuaQWQ/DarwinBoot) (fork of [`UniXNU/DarwinBoot`](https://github.com/UniXNU/DarwinBoot)) | `r16-uke` — `.lzma` loader + 32 MiB 16K alignment |
| **SoC** | [`Allenwdk/UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common) | SM7675 shared SoC platform layer |

---

## 5. Acknowledgements

- Special thanks to [**@Allenwdk**](https://github.com/Allenwdk) for creating and maintaining [`UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke), [`UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common), and [`uefi-uke`](https://github.com/Allenwdk/uefi-uke), which laid the essential foundation for Xiaomi Pad 7 (`uke`, SM7675) board support, shared SoC bring-up, drivers, and 12 GB platform reference.
- Thanks to the upstream [**UniXNU**](https://github.com/UniXNU/UniXNU) maintainers and community contributors for the core ARM64 XNU build framework, graphics/display/storage drivers, and toolchain ecosystem.
