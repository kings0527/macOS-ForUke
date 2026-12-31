# UniXNU-uke-macOS

> **Primary Recommended Target: Native 16 KiB Pages (2026-12-28)** — Bare-metal native **macOS 27.3 ("Golden Gate", `26C5035r`)** on **Xiaomi Pad 7 / POCO Pad X1 (`uke`, Qualcomm SM7675 / Snapdragon 7+ Gen 3, Adreno 732, 8 GB & 12 GB RAM SKUs)** via UEFI & [UniXNU](https://github.com/UniXNU/UniXNU). **Not an emulator or remote desktop** — macOS boots and runs natively on Snapdragon silicon with **16 KiB ARM64 pages (`hw.pagesize = 16384`)**.
>
> Companion Updater: [**UniXNU-Updater**](https://github.com/TongHuaQWQ/UniXNU-Updater) (free & open-source, 8G/12G auto-detect, personal Fork CI builds & rollback) · AI Coding Assistant Guide: [**AGENTS.md**](AGENTS.md)
>
> **Special Thanks:** Deep thanks to [**@Allenwdk**](https://github.com/Allenwdk) for pioneering and maintaining [`Allenwdk/UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke), [`Allenwdk/UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common), and [`Allenwdk/uefi-uke`](https://github.com/Allenwdk/uefi-uke), as well as the upstream [**UniXNU**](https://github.com/UniXNU/UniXNU) project.

[中文文档 (README.zh-CN.md)](README.zh-CN.md) · [AI Agent Guide (AGENTS.md)](AGENTS.md) · [UniXNU Official Building Guide](https://unixnu.com/building) · [Device Repository Spec](https://unixnu.com/porting/device-repository)

> [!IMPORTANT]
> **No Proprietary Assets Distributed:** This repository contains **only** board configuration, device trees, open-source drivers/probes, build scripts, and patches. Apple IPSW / KDK / trust cache / Data seed and Qualcomm signed firmware binaries (`gen71100`, modem, ADSP, WCN6750, sensors) must be supplied locally from your own device/Apple downloads and are never committed to any repository.

---

## 1. Hardware-Verified Status (2026-12-26 · Native 16 KiB `exp16k-r81b`)

| Area | Status | Hardware Evidence (`exp16k-r1`–`r81b`) |
| --- | --- | --- |
| **Native 16 KiB Kernel, 3-Cluster AMP & HW Crypto** | ✅ **CPU `1,302` / `3,925`** | Native ARM64 **16 KiB** pages (`hw.pagesize=16384`, `TG0=2/TG1=1`, `T0SZ=T1SZ=17`, 32 KiB kernel stacks) + native **`1P (Cortex-X4 2.8 GHz) + 4M (A720) + 3E (A520)`** 3-cluster scheduling (`csw_needed` / `thread_select` dual-gate X4 up-migration) + official EL0 `SSBS=1` + ARMv8 `AES/SHA1/SHA256/PMULL` crypto + **7.19 GiB RAM** (`7,717,634,048 B`) & encrypted UFS swap policy. Geekbench 6.7.3: **Single-Core `1,302` (+56.5%), Multi-Core `3,925` (+54.1%, ~80.9% of stock Android)** |
| **Adreno 732 GPU, `NativeMetal V2` A732 v2 & `Adreno740@f24b2ab`** | ✅ **Metal `10,516`** | Adreno 732 (`0x43030b00` / FD735) running **`TongHuaQWQ/NativeMetal@211c5f8`** (`feat/uke-a732-v2-perf`: dirty-domain GMEM preamble, omit per-tile WFI on A732, Compute `TILE6_3`/Heap UBWC, `has_early_preamble`, `8×1 MiB` LRZ, short present, small FB-fetch SYSMEM + upstream `#111`/`#124`/`#126`) + **`Adreno740@f24b2ab`** (default `owned_coherent=1`, IFPC/SMMU/UBW0 fixes) + **3.2 MiB GPU LLCC** + 9-step DCVS (`500↔950 MHz`). Geekbench 6 Metal: **`10,516`** (`UKE GPU1: F0`, `temp=34.9°C`) |
| **SM7675 DPU 9.x 3-Layer, HW VSync, True Tone & Auto-Brightness** | ✅ **Hardware-verified** | Official `GopFramebuffer@379eaa8` + `#30` **3-layer hardware composition** (`VIG0/VIG1` UBWC 4.0 + `DMA0` hardware cursor, `kPlanSlots=256`, zero `Swap Queue` stalls) + **INTID 115 HW VSync IRQ** (3-part compositing fix: `disp_rej rej=0`, `ubwc_diag errs=0`) + native `CoreBrightness` dual-half `DSPP0/1` PCC 4.0 True Tone & Night Shift + `STK3BCX` auto-brightness + 800-nit linear backlight + 7-tier VFP `30–144 Hz` & 4-way auto-rotation |
| **SM7675 Iris 3.0 VPU (`QcomIris@3944d59`)** | ✅ **444 MHz VPU** | Hardware-verified `UKE Iris: PAS and HFI startup and shutdown passed (mvs0=444 MHz)`, `kern.vt_paravirt=2`, `VTIsHardwareDecodeSupported(avc1=True, hvc1=True, av01=False)` — strictly clamped to SM7675 specs (`4096×4096` / `34,560 MB`, AV1 disabled to match silicon, `UBWC_HBB=15`, 10-bit `256`-byte alignment) |
| **Storage (UFSHCI 4.0 MCQ)** | ✅ **3.22 GB/s read** | Native 8-queue lock-free UFSHCI 4.0 MCQ engine (`drivers/ShengUfs/UfsMcq.h`, `gear=5/5 lanes=2/2 ver=0x400 mcq=1 wb=1/6144`) + `ShengUfs#21` 16 KiB `PAGE_SIZE` alignment: `SEQ 1M QD=24` read **3215.5 MB/s**, `QD=16` write **2845.7 MB/s**, 4K random read **80,298 IOPS** |
| **Audio, Mic, Wi-Fi, AWDL & BT** | ✅ **Hardware-verified** | 4×FS19xx quad speakers (`LPAIF_VA` 4ch TDM) + WCD939x SoundWire mic (`48 kHz`, ~30 ms latency) + WCN6750 (`ath11k` AHB WB-IS coherent DMA, `awdl0` active) + `QcaBluetooth` (3 Mbaud BT audio) |
| **Keyboard Cover, Trackpad & Sleep** | ✅ **Hardware-verified** | `nanosic,803` / `WN8030` + stock QTEE `devauth` TA (`__UNIXNU_RO,__firmware`, zero 60 s disconnects) + `UkeMagicTrackpad` (`120.0 Hz` native `AppleMultitouchDriver`) + true deep sleep (`CPU 1->0`), magnetic lid sleep/wake, clean reboot & power-off |
| **GUI Auth, SEP & Gunyah EL2 VMM** | ✅ **Hardware-verified** | Fail-Closed `MinimalAppleACM` (`acm=3`) + `MinimalAppleSEP` (`sep=3`, read-only QTEE + UFS RPMB) + `AppleKeyStoreState@2051df3` + `UkeGunyahService` ABI v2 (`gunyah-probe=1`, 16K host → 4K ARM64 Linux SMP) |

---

## 2. Build & Packaging Guide (GitHub CI / AI Agent / Local Build)

This repository decouples the **16 KiB XNU kernel** and **`NativeAdrenoMetalV2` GPU plugin** into independent workflows so either can be built or updated without rebuilding the other.

### 2.1 Option A: GitHub Actions Cloud Build (Recommended, No Local Mac Required)

Fork this repository and enable **Actions** to build both components on GitHub's free macOS ARM64 runners:

1. **Build Native 16 KiB Kernel** (Actions → **`build-uke-kernel-min`** → Run workflow):
   - `defconfig`: **`uke-macos_defconfig`**
   - `core_repository`: `TongHuaQWQ/UniXNU` · `core_ref`: `macos`
   - `skip_prelink`: `false`
   - `ram_sku`: `auto` / `8g` / `12g` all build the **same universal 16K kernel** (8 GB primary, 12 GB auto-compatible via DarwinBoot `window auto` + low-bank `outside` adoption + runtime `max_mem` compressor 2.5/4.0 GiB & swap 60%/75% scaling; note: maintainer only has an 8 GB unit, 12 GB requires the 12G-capable unified 16K UEFI and welcomes community hardware reports)
   - Downloads artifact **`uke-kernel-min`** (`kernel.macho`, `native.macho`, `kernel.json`, `fileset-reference`).
2. **Build `NativeAdrenoMetalV2` GPU Plugin** (Actions → **`build-nativemetal-v2`** → Run workflow):
   - Leave inputs blank to build the `feeds.toml`-pinned **`TongHuaQWQ/NativeMetal@cb282cf`** (Adreno 732 v3 HW-VSC) + pinned Mesa `85fda3b36405`.
   - Downloads artifact **`uke-nativemetal-v2`** (`NativeAdrenoMetalV2.bundle` + SHA-256) in a few minutes without rebuilding XNU.
3. **On-Device Updates & Rollback**:
   - Use the free open-source companion app [**UniXNU-Updater**](https://github.com/TongHuaQWQ/UniXNU-Updater) (auto-detects 8 GB/12 GB via `hw.memsize`, syncs your Fork, dispatches CI builds, and handles 6-thread resumable downloads & rollback).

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

### 3.4 Live Kernel Diagnostics (`sysctl`)

```sh
sysctl hw.pagesize hw.memsize \
       hw.unixnu_dpu_ubwc_scanout kern.unixnu_dpu9_ubwc_diag \
       kern.unixnu_disp_rej kern.unixnu_dpu9_dma_diag \
       kern.unixnu_gpu_dcvs kern.unixnu_cpu_sched kern.vt_paravirt \
       vm.swapusage vm.swapin_iotier_boost
```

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
| **Metal Frontend** | [`TongHuaQWQ/NativeMetal`](https://github.com/TongHuaQWQ/NativeMetal) (fork of [`UniXNU/NativeMetal`](https://github.com/UniXNU/NativeMetal)) | `feat/uke-a732-v2-perf` (`211c5f8`) — Adreno 732 v2 specialization (Metal `10,516`) |
| **Bootloader** | [`TongHuaQWQ/DarwinBoot`](https://github.com/TongHuaQWQ/DarwinBoot) (fork of [`UniXNU/DarwinBoot`](https://github.com/UniXNU/DarwinBoot)) | `r16-uke` — `.lzma` loader + 32 MiB 16K alignment |
| **SoC** | [`Allenwdk/UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common) | SM7675 shared SoC platform layer |

---

## 5. Acknowledgements

- Special thanks to [**@Allenwdk**](https://github.com/Allenwdk) for creating and maintaining [`UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke), [`UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common), and [`uefi-uke`](https://github.com/Allenwdk/uefi-uke), which laid the essential foundation for Xiaomi Pad 7 (`uke`, SM7675) board support, shared SoC bring-up, drivers, and 12 GB platform reference.
- Thanks to the upstream [**UniXNU**](https://github.com/UniXNU/UniXNU) maintainers and community contributors for the core ARM64 XNU build framework, graphics/display/storage drivers, and toolchain ecosystem.
