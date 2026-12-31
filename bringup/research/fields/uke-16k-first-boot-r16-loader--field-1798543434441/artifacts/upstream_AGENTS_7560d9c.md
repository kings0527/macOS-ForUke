# Agent Guide — `UniXNU-uke-macOS` (Xiaomi Pad 7 / POCO Pad X1 · `uke`, SM7675)

> **Read this file first before editing, building, or dispatching CI.**
> This document is written for AI coding agents (Antigravity, Claude Code, Codex, Cursor, etc.) and contributors helping users build, debug, or package native **16 KiB macOS 27.3 (`26C5035r`)** on **Xiaomi Pad 7 / POCO Pad X1 (`uke`, Qualcomm SM7675 / Adreno 732, 8 GB & 12 GB RAM)**.

---

## 1. Project Overview & Architecture (UniXNU Format-2)

`UniXNU-uke-macOS` is a **Format-2 UniXNU device repository** for `uke`:
- **Kernel & OS**: Native **16 KiB** ARM64 XNU (`__ARM_16K_PG__=1`, `hw.pagesize=16384`, 32 KiB kernel stacks) running macOS 27.3 (`26C5035r`, profile `macos-27.3-uke`, defconfig `uke-macos_defconfig`).
- **Core Builder**: `TongHuaQWQ/UniXNU` (branch `macos`) — carries the `macos-27.3-uke` OS profile and xnu-12377 base series.
- **SoC Layer**: `Allenwdk/UniXNU-sm7675-common` (pinned in `feeds.toml`, checked out as sibling `../UniXNU-sm7675-common`).
- **GPU Metal Frontend (Decoupled)**: `TongHuaQWQ/NativeMetal` (branch `feat/uke-a732-v3-vsc-gmem` @ `cb282cf`, pinned in `feeds.toml`) — builds `NativeAdrenoMetalV2.bundle` independently from XNU.
- **On-Device Updater**: [`TongHuaQWQ/UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) — native macOS AppKit app that detects 8 GB/12 GB RAM via `hw.memsize`, syncs the user's Fork, dispatches GitHub Actions CI, downloads artifacts, and handles on-device updates/rollback.

### Key Directories

| Path | Role |
| --- | --- |
| `board.toml` | Format-2 board contract: `macos-27.3-uke` profile, `[components]`, `[kernel] archives`, `[gpu]` A732 table, `[kernel.prelink]` 67-root closure, `[payload]` & `[adt]` |
| `feeds.toml` | Pinned Git / local overrides for SoC (`sm7675`), `NativeMetal`, `Adreno740`, `GopFramebuffer`, `QcomIris`, `Ath12kWifi`, `QcaBluetooth`, `ArmSmmu4K`, `ShengUfs`, `XnuPrelink` |
| `configs/uke-macos_defconfig` | Production macOS 27.3 defconfig (`CONFIG_XNU_BUILD_ARCHIVES=y`) |
| `patches/xnu/series` | Ordered XNU patch series applied by both `validate` CI and `./unixnu tree` (includes `patches/xnu-12377/` and `patches/exp-16k/` for 16K, 3-cluster PME, Gunyah CMA, swap/jetsam, SSBS/crypto) |
| `package/` | Board-side kernel probes & drivers (`UkeDpu9Backend`, `UkeGunyah*`, `UkeAudioProbe`, `GpuPowerProbe`, `CpuFreqProbe`, `KeyboardCover`, `AppleARMBacklight`, `UkeSleep`, `minimal-appleacm`, `minimal-applesep`) |
| `drivers/` & `kits/` | Local board overrides (`Adreno740`, `AppleKeyStoreState`, `GopFramebuffer`, `QcomIris`, `Ath12kWifi`, `QcaBluetooth`, `QcomDwc3`, `ShengUfs`, `kits/ArmSmmu4K`, `kits/XnuPrelink`) |
| `scripts/` | Build & verification scripts (`build-nativemetal-v2.py`, `rust-pac-rewrite.py`, `build-macos27-legacy-display.py`, `check-patch-copies.py`, `check-xnu-patch-set.sh`) |
| `.github/workflows/` | `ci.yml` (`validate`), `build-kernel-linux.yml` (16K kernel on Ubuntu, zero queue), `build-kernel-min.yml` (16K kernel on macOS), `build-nativemetal-v2.yml` (GPU plugin), `build-apple-auth-store.yml` (`UniXNU/AppleAuthStore` userland stack), `fetch-xiaomi-firmware.yml` (streaming ROM firmware cache) |
| `proprietary-files.txt` | SHA-256 manifest of device firmware blobs (kept locally in `.cache/firmware/`, NEVER committed) |

---

## 2. Hard Rules (NEVER Violate)

1. **No Proprietary Assets or Secrets in Git**:
   - NEVER commit Apple IPSW / KDK / trust cache / Data seed, Qualcomm signed firmware binaries (`.mbn`, `.fw`, `.bin`), PAT tokens, SSH keys, or personal `unique-chip-id`.
   - NEVER add `com.apple.driver.FairPlayIOKit`, `amfi_get_out_of_my_way=1`, or non-zero `lp-sip0` to public `board.toml`.
2. **Preserve Runtime ABI Naming**:
   - Do not rename runtime source filenames, IOKit classes, exported symbols, bundle IDs, or protocol IDs.
   - Keep `kits/ArmSmmu4K`, `drivers/QcaBluetooth`, `drivers/Adreno740`, `drivers/QcomIris`, `drivers/Ath12kWifi` synced with `feeds.toml`.
3. **Strict Evidence Grading**:
   - Distinguish clearly between **CI/compile passed**, **binary audited**, and **real-hardware verified**. Never claim hardware verification without device evidence.
4. **Always Validate Locally Before Pushing**:
   ```sh
   python3 scripts/check-patch-copies.py
   python3 -c "import pathlib,tomllib,yaml; [yaml.safe_load(p.read_text()) for p in pathlib.Path('.github/workflows').glob('*.yml')]; tomllib.loads(pathlib.Path('board.toml').read_text()); tomllib.loads(pathlib.Path('feeds.toml').read_text()); print('OK')"
   find scripts -name '*.py' -print0 | xargs -0 python3 -m py_compile
   ```

---

## 3. Workflow A: GitHub Actions CI Build (Recommended, Zero Local Mac Required)

The repository uses **decoupled CI workflows** so kernel, GPU, and auth/store userland builds never block or waste runner minutes on each other:

### 3.1 Build 16K XNU Kernel (`build-kernel-linux.yml` / `build-kernel-min.yml`)
- **Linux Engine (Default, Zero Queue — Hardware-Verified)**:
  - `build-kernel-linux.yml` runs on `ubuntu-latest` with **LLVM 24** + `TongHuaQWQ/xnu-linux-toolchain` (including the `iig.cpp` `OSMemberFunctionCast` KERNEL PAC re-sign fix) and uploads **`uke-kernel-min-linux`** (`kernel.macho`, `kernel.macho.sha256`, `native/native.macho`, `kernel.json`, `kernel.map.json`, `logs/`).
  - **Real-hardware verified** (Run `52466596704`, `14e5cfd`): `stubbed={}`, `missing={}`, `ptrauth IOService::_Dispatch mismatches=0`, cold/warm boots straight to macOS 27.3 (`26C5035r`) desktop on `uke` with `hw.pagesize=16384` and Wi-Fi working.
- **macOS Engine (Native Xcode)**:
  - `build-kernel-min.yml` runs on `macos-latest` and uploads **`uke-kernel-min`** with the exact same artifact layout.
- **How to Dispatch (3 Ways)**:
  1. **On-Device (`UniXNU Updater.app`)**: Select `build-kernel-linux.yml` in Settings → click **Cloud Build** (auto-syncs your Fork and dispatches with `ram_sku=auto`).
  2. **GitHub Web UI**: Open your Fork → **Actions** → `build-uke-kernel-linux` → **Run workflow** (keep defaults: `defconfig=uke-macos_defconfig`, `skip_prelink=false`, `ram_sku=auto`).
  3. **GitHub CLI (`gh`)**:
     ```sh
     # Recommended: Ubuntu zero-queue build (LLVM 24)
     gh workflow run build-kernel-linux.yml \
       -f defconfig=uke-macos_defconfig \
       -f core_repository=TongHuaQWQ/UniXNU \
       -f core_ref=macos \
       -f skip_prelink=false \
       -f ram_sku=auto   # auto (8/12GB universal) | 8g | 12g

     # Download artifact after run succeeds
     gh run download <RUN_ID> -n uke-kernel-min-linux -D ./out-linux-ci

     # Alternative: macOS runner build
     gh workflow run build-kernel-min.yml \
       -f defconfig=uke-macos_defconfig \
       -f core_repository=TongHuaQWQ/UniXNU \
       -f core_ref=macos \
       -f skip_prelink=false \
       -f ram_sku=auto
     ```
- **Expected Healthy Output**:
  - `validate` (`ci.yml`) passes in ~30 s (checks YAML/TOML/Python syntax + `scripts/check-16k-contract.py` + applies full XNU patch series cleanly).
  - `kernel-linux` / `kernel` completes with `unresolved closure references: 0; stubbed functions: 0`, `ptrauth IOService::_Dispatch mismatches: 0`, `native.macho` ~30 MiB, `kernel.macho` ~137 MiB.

### 3.2 Build `NativeAdrenoMetalV2.bundle` (`build-nativemetal-v2.yml`)
- **What it does**: Independently checks out `NativeMetal` (default from `feeds.toml`: `TongHuaQWQ/NativeMetal@cb282cf`) + pinned Mesa (`manifests/mesa_pin.json`: `85fda3b36405`), installs `llvm ninja bison flex glslang` + Python venv (`meson mako pyyaml packaging setuptools`) + Rust `rust-src`, runs `scripts/build-nativemetal-v2.py` + `scripts/rust-pac-rewrite.py` + ad-hoc `codesign`, and uploads **`uke-nativemetal-v2`** (`NativeAdrenoMetalV2.bundle` + `NativeAdrenoMetalV2.sha256`).
- **Dispatch via GitHub CLI (`gh`)**:
  ```sh
  gh workflow run build-nativemetal-v2.yml
  # Optional override:
  # gh workflow run build-nativemetal-v2.yml -f native_metal_repo=https://github.com/<you>/NativeMetal.git -f native_metal_ref=<branch-or-sha>
  ```
- **Note on Updating `NativeAdrenoMetalV2`**: It is a userspace Metal bundle, NOT linked into XNU. Under native AMFI, updating it does **not** require rebuilding XNU — just repack `gpuaddon` + update `nativemetal-v2` CDHash in `/Library/Application Support/UniXNUUpdater/trust-registry.json` (handled automatically by `UniXNU-Updater`).

### 3.3 Build `UniXNU/AppleAuthStore` (`build-apple-auth-store.yml`)
- **What it does**: Runs on `macos-latest`, executes all 6 ASan+UBSan host unit tests in `UniXNU/AppleAuthStore`, cross-compiles `libunixnu_apple_auth_store.dylib` and `unixnu-anisetted` with `--pagesize 16384`, emits `manifest.json` (SHA-256 + 16K CDHash + required XNU patch list), and uploads **`uke-apple-auth-store`**.
- **Dispatch via GitHub CLI (`gh`)**:
  ```sh
  gh workflow run build-apple-auth-store.yml -f pagesize=16384
  ```

---

## 3.5 Memory Architecture: 8 GB Primary, 12 GB Auto-Compatible (Single Universal Kernel)

This repository targets **8 GB as the primary hardware-verified SKU** (`7.19 GiB` usable RAM) while keeping **full 12 GB compatibility in the exact same kernel build** — do **NOT** fork or compile a separate 12 GB kernel.

### How 8 GB & 12 GB Work Together Automatically
1. **Board Contract (`board.toml` + `dts/uke.dts`)**:
   - Keep `dram_base = "0x80000000"` and `dram_size = "0x80000000"` (matching `dts/uke.dts` `memory@80000000`), `owned_memory_size = "0x130000000"` (safe 4.75 GiB fallback), `owned_memory_excluded_ranges = 64`, `owned_memory_outside_ranges = 64`, and `loader_inputs = true`.
   - Keeping `dram_base`/`dram_size` at the low 2 GiB bank allows `window-outside-memory-adoption` to adopt ~1.2 GiB of low-bank RAM on **both** 8 GB and 12 GB units.
2. **UEFI (`uefi-uke` 16K unified build)**:
   - Maps `0xA00000000..0xB00000000` (12 GB upper 4 GiB) in SEC MMU with `NoHob + MEM_RES` (1 GiB L1 blocks, zero extra page tables) so 8 GB units never see or allocate from it.
   - On 12 GB units, `UkeBootMemoryDxe` detects the upper bank in the live ABL DT `/memory` node and registers the non-reserved 2 MiB-aligned ranges into GCD via `gDS->AddMemorySpace(EfiGcdMemoryTypeSystemMemory, ...)`.
3. **DarwinBoot (`window auto`)**:
   - Automatically sizes the high-DRAM window from the live UEFI memory map: ~6 GiB (`0x880000000..0xA00000000`) on 8 GB SKUs, and ~10 GiB (`0x880000000..0xB00000000`) on 12 GB SKUs (with 64 excluded-range slots so the `0x9FFDF0000..0xA00000000` Boot Stamps / PRAM hole does not merge usable memory).
4. **XNU Runtime Scaling (`max_mem`)**:
   - `patches/exp-16k/uke-enable-16k-pg.patch`: sets default `vm_compression_limit` at runtime (`163840` = **2.5 GiB** when `max_mem <= 8 GiB`; `262144` = **4.0 GiB** when `max_mem > 8 GiB`; explicit `vm_compression_limit=<pages>` boot-arg still overrides).
   - `patches/exp-16k/macos-jetsam-swap-policy.patch`: sets `vm.compressor.swap_high_pct` to **60%** on `<= 8 GiB` and **75%** on `> 8 GiB`.

### Mandatory Rules & Notes for 12 GB Users / Agents
- **NEVER** overwrite `board.toml` with 12 GB fixed-window values (`dram_base = "0x8C0000000"`, `dram_size = "0x240000000"`, `owned_memory_size = "0x180000000"`) or inject `memory-window-high=1` (it breaks `devicetree.py` DTS matching, disables low-bank outside adoption, and `memory-window-high=1` has no code consumer).
- **CI `ram_sku` input (`auto` / `8g` / `12g`)**: All three options build the **same universal 8G/12G kernel** and run the memory contract check (retained for `UniXNU-Updater` compatibility).
- **Local `userdata` image note**: 12 GB units may have a different `userdata` GPT `last_lba` (e.g. `0x3b147fa` vs `0x38417fa` on 8 GB / 256 GB). Read the live tablet's `userdata` GPT entry before running `unixnu userdata` locally (kernel-only CI builds are unaffected).
- **Verification status & 12 GB diagnostic command**: The maintainer only owns an **8 GB** tablet (`7.19 GiB` real-hardware verified); 12 GB auto-detection and runtime scaling are **compile/CI-verified and awaiting 12 GB community hardware feedback**. If you are helping a 12 GB user verify or debug memory, collect:
  ```sh
  sysctl hw.memsize vm.pages vm.pages_excluded vm.compressor.swap_high_pct vm.compressor.pages_compressed_limit
  ioreg -p IODeviceTree -n chosen | grep -E "darwinboot-memory|dram-"
  ```

---

## 4. On-Device Userland Installation & Required Patches (MUST Complete After First Boot)

When helping a user bring up macOS 27.3 on `uke`, **flashing `boot.img` + `vendor_boot.img` alone is NOT enough** — guide the user (or run over SSH on the tablet) through these required patches and userland components:

### 4.1 Mandatory Post-Flash System Fixes
1. **Fix macOS password change (`passwd` / System Settings `AKS Code: e00002c7`)**:
   ```sh
   sudo dscl . -append /Users/unixnu AuthenticationAuthority ";DisabledTags;SecureToken"
   ```
2. **Install `MinimalAppleACM` + `MinimalAppleSEP` password sync daemon (REQUIRED when `acm=3 sep=3`)**:
   - Without `uke-sep-tool` + `com.uke.sep-sync.plist`, `MinimalAppleSEP` fails closed and GUI admin password prompts will reject the password.
   ```sh
   clang -O2 -Wall -Wextra -Ipackage/minimal-applesep \
     -framework IOKit -framework CoreFoundation \
     tools/sep/uke_sep_tool.c -o /usr/local/bin/uke-sep-tool
   sudo codesign -s - -f --pagesize 16384 /usr/local/bin/uke-sep-tool
   sudo install -m 644 -o root -g wheel tools/sep/com.uke.sep-sync.plist /Library/LaunchDaemons/com.uke.sep-sync.plist
   sudo launchctl bootout system/com.uke.sep-sync 2>/dev/null || true
   sudo launchctl bootstrap system /Library/LaunchDaemons/com.uke.sep-sync.plist
   sudo /usr/local/bin/uke-sep-tool status
   ```

### 4.2 Core Userland Daemons & Tools
1. **4-Way Touch Rotation Sync (`uke-rotationsync`)**:
   ```sh
   clang -O2 -fobjc-arc -framework Foundation -framework IOKit -framework CoreGraphics \
     tools/rotationsync/uke-rotationsync.m -o /usr/local/bin/uke-rotationsync
   sudo codesign -s - -f --pagesize 16384 /usr/local/bin/uke-rotationsync
   # If tools/rotationsync/com.uke.rotationsync.plist is present, install & bootstrap it into /Library/LaunchDaemons/
   ```
2. **Gunyah EL2 4K ARM64 Linux Runner (`uke-vmm`)**:
   - Must be compiled against the 16 KiB `UKE_GUNYAH_DEFAULT_SHM_SIZE` (`package/UkeGunyahAbi.h`).
   ```sh
   clang -O2 -Wall -Wextra -pthread -framework IOKit -framework CoreFoundation \
     -Ipackage tools/gunyah/uke-vmm.c -o /usr/local/bin/uke-vmm
   sudo codesign -s - -f --pagesize 16384 /usr/local/bin/uke-vmm
   /usr/local/bin/uke-vmm info && /usr/local/bin/uke-vmm selftest
   ```
3. **On-Device OTA Updater (`TongHuaQWQ/UniXNU-Updater`)**:
   - Install `/Applications/UniXNU Updater.app` from `TongHuaQWQ/UniXNU-Updater` releases.
   - Supports Linux/macOS dual-engine CI dispatch, in-place `vendor_boot` kernel & `NativeAdrenoMetalV2` updates, and persistent CDHash tracking via `/Library/Application Support/UniXNUUpdater/trust-registry.json` (prevents losing GPU or auth CDHashes across kernel updates).

### 4.3 Optional: Installing `UniXNU/AppleAuthStore` (Apple ID / iCloud / App Store / APNs)
- **Step 1 — Apply Required Kernel Patches (if enabling dylib injection)**:
  - From the `uke-apple-auth-store` artifact (`patches/xnu/`) or `UniXNU/AppleAuthStore/patches/xnu/`, apply `apple-auth-store-inject.patch` and `csops-entitlements-teamid.patch` to XNU before building the kernel (check idempotency with `git apply --reverse --check` first; keep boot-args opt-in).
- **Step 2 — Remove Legacy Injectors (Mutually Exclusive)**:
  - Uninstall/disable any legacy `libuke_appleid.dylib` LaunchAgents and `redwood_anisetted` (`com.uke.anisetted`) before installing `AppleAuthStore`.
- **Step 3 — Install Userland Binaries & Register 16K CDHashes**:
  - Install `libunixnu_apple_auth_store.dylib` and `unixnu-anisetted` from `uke-apple-auth-store` onto the persistent Data volume at fixed paths, configure a single `LaunchDaemon` (`launchctl bootout` before `launchctl bootstrap`), and record both 16K CDHashes from `manifest.json` into `/Library/Application Support/UniXNUUpdater/trust-registry.json` under component key `"apple-auth-store"` so every subsequent `vendor_boot` repack automatically preserves them in `kernel.macho.trustcache`.

---

## 5. Workflow B: Local Build (Linux Cross-Build & macOS) + Repacking `kernel.macho` into `vendor_boot.img`

### 5.1 Directory Layout (Sibling Checkouts)
```text
~/unixnu-work/
├── UniXNU/                    # git clone -b macos https://github.com/TongHuaQWQ/UniXNU.git
├── UniXNU-uke-macOS/          # git clone https://github.com/TongHuaQWQ/UniXNU-uke-macOS.git
├── UniXNU-sm7675-common/      # git clone https://github.com/Allenwdk/UniXNU-sm7675-common.git (checkout commit in feeds.toml)
├── xnu-linux-toolchain/       # Linux host only: git clone -b feat/macos27-arm64e-vtable-and-toolchain-fixes https://github.com/TongHuaQWQ/xnu-linux-toolchain.git
└── uefi-uke/                  # git clone -b uke https://github.com/TongHuaQWQ/uefi-uke.git
```

### 5.2 Local Build on Linux (No Mac Required — Same Pipeline as `build-kernel-linux.yml`)
1. **Install Host Dependencies & LLVM 24** (Ubuntu / Arch Linux):
   - Required host tools: `clang-24`, `lld-24`, `llvm-24`, `cmake`, `ninja`, `unifdef`, `mtools`, `device-tree-compiler`, `bison`, `flex`, `python3`, `git`.
   - **Why LLVM 24**: Older Clang (<= 21) produces 36 `IOService::_Dispatch` arm64e ptrauth mismatches in macOS 27.3; LLVM 24 + the `iig.cpp` `OSMemberFunctionCast` patch produces `0` mismatches.
2. **Install `xnu-linux-toolchain` Prefix** (one-time, ~5 min):
   ```sh
   export XNU_LINUX_PREFIX="$HOME/.local/xnu-linux"
   cd ~/unixnu-work/xnu-linux-toolchain
   ./scripts/install.sh --prefix "$XNU_LINUX_PREFIX"
   export PATH="$XNU_LINUX_PREFIX/bin:$PATH"
   ```
3. **Prepare Firmware & Locked Linux Driver Sources**:
   - Extract stock `uke` blobs per `proprietary-files.txt` into `UniXNU-uke-macOS/.cache/firmware/` and copy `uke-gpu/` to `UniXNU/.cache/firmware/uke-gpu`.
   - Fetch locked driver sources:
     ```sh
     cd ~/unixnu-work/UniXNU-uke-macOS
     python3 drivers/Ath12kWifi/tools/fetch-sources.py
     python3 drivers/QcomIris/tools/fetch-sources.py
     ```
4. **Run the Two-Pass 16K Kernel Build**:
   ```sh
   cd ~/unixnu-work/UniXNU
   ./unixnu fetch xnu libplatform libdispatch AvailabilityVersions libpthread corecrypto-2023 IOStorageFamily -D ../UniXNU-uke-macOS
   ./unixnu ipsw fetch -D ../UniXNU-uke-macOS
   ./unixnu defconfig bootstrap_defconfig -D ../UniXNU-uke-macOS
   ./unixnu build kernel --skip-prelink -D ../UniXNU-uke-macOS
   ./unixnu defconfig uke-macos_defconfig -D ../UniXNU-uke-macOS
   ./unixnu tree -D ../UniXNU-uke-macOS
   ./unixnu build kernel -D ../UniXNU-uke-macOS
   # Output: out/uke/macos-27.3-uke/uke-macos_defconfig/kernel/kernel.macho
   ```

### 5.3 Local Build on macOS (Xcode + `NativeAdrenoMetalV2.bundle`)
1. Copy `UniXNU-uke-macOS/local.toml.example` → `local.toml` and fill local IPSW / trust cache / `unique-chip-id`.
2. Run the same `./unixnu` commands from §5.2 step 3–4 (no `xnu-linux-toolchain` needed on macOS).
3. **Build `NativeAdrenoMetalV2.bundle` locally on macOS**:
   ```sh
   python3 UniXNU-uke-macOS/scripts/build-nativemetal-v2.py \
     --source /path/to/NativeMetal \
     --mesa /path/to/mesa \
     --mesa-build /tmp/build-mesa \
     --output /tmp/out-nmv2
   ```

### 5.4 How to Merge CI / Local `kernel.macho` into `vendor_boot.img` & Flash

Public CI (`uke-kernel-min-linux` / `uke-kernel-min`) deliberately outputs a clean bare `kernel.macho` (no private `unique-chip-id`, `vroot`, or `scratch-data.img`). Merge it into a flashable `vendor_boot.img` in **either** of two ways:

#### Option 1 — On-Device Wireless In-Place Repack (Recommended, No PC / Fastboot Needed)
1. Install [`UniXNU Updater.app`](https://github.com/TongHuaQWQ/UniXNU-Updater) (`>= v0.3.5` / `d271baa`) on the tablet.
2. In Settings, select workflow `build-kernel-linux.yml` (or `build-kernel-min.yml`) and point to your Fork.
3. Click **Check for Updates → Update** (with Dry-Run off): the updater automatically dumps the active slot's `vendor_boot`, patches `com.apple.kernel` corecrypto FIPS POST `HMAC-SHA256`, LZMA-compresses `kernel.macho` → `EFI/UniXNU/Payloads/kernel.macho.lzma` (preserving your device's `adt`, `vroot`, `gpuaddon`, `scratch-data.img`, and persistent `trust-registry.json` CDHashes), writes the inactive slot, verifies SHA-256 by full readback, and atomically switches A/B slots.

#### Option 2 — Host-Side Repack from an Existing Working `vendor_boot.img` + `fastboot`
Use any existing working `vendor_boot_base.img` from your tablet (preserves your `adt`, `vroot`, `trustcache`, `gpuaddon`, and `scratch-data.img`), replace only `EFI/UniXNU/Payloads/kernel.macho.lzma` (with FIPS HMAC fixed), and flash to the inactive slot:

```sh
python3 - <<'PY' /path/to/vendor_boot_base.img /path/to/kernel.macho /path/to/vendor_boot_new.img
import hmac, lzma, os, shutil, struct, subprocess, sys, tempfile

vb_in, k_in, vb_out = sys.argv[1:4]
with open(vb_in, "rb") as f:
    hdr = f.read(4096)
magic, ver, ps, _, _, vram_sz = struct.unpack_from("<8sIIIII", hdr, 0)
assert magic == b"VNDRBOOT" and ver == 4 and ps == 4096, "Not a VNDRBOOT v4 image"
hdr_sz = struct.unpack_from("<I", hdr, 2096)[0]
ram_off = ((hdr_sz + ps - 1) // ps) * ps

# 1. Recompute com.apple.kernel corecrypto FIPS POST HMAC-SHA256 (__fips_hmacs)
kdata = bytearray(open(k_in, "rb").read())
mg, _, _, kind = struct.unpack_from("<4I", kdata, 0)
khdr = 0
if mg == 0xfeedfacf and kind == 12:
    off = 32
    for _ in range(struct.unpack_from("<I", kdata, 16)[0]):
        c, l = struct.unpack_from("<II", kdata, off)
        if c == 0x80000035:  # LC_FILESET_ENTRY
            no = struct.unpack_from("<I", kdata, off + 24)[0]
            if kdata[off + no : kdata.index(b"\0", off + no)] == b"com.apple.kernel":
                khdr = struct.unpack_from("<Q", kdata, off + 16)[0]
                break
        off += l
if khdr:
    off = khdr + 32
    code = integ = None
    for _ in range(struct.unpack_from("<I", kdata, khdr + 16)[0]):
        c, l = struct.unpack_from("<II", kdata, off)
        if c == 0x19:  # LC_SEGMENT_64
            for i in range(struct.unpack_from("<I", kdata, off + 64)[0]):
                s = off + 72 + i * 80
                sn, sgn, _, ssz, pos = struct.unpack_from("<16s16sQQI", kdata, s)
                sn, sgn = sn.rstrip(b"\0"), sgn.rstrip(b"\0")
                if sn == b"__text" and sgn in (b"__TEXT", b"__TEXT_EXEC") and code is None:
                    code = (pos, ssz)
                if sn == b"__fips_hmacs" and ssz == 32:
                    integ = pos
        off += l
    if code and integ:
        kdata[integ : integ + 32] = hmac.digest(b"\0", kdata[code[0] : code[0] + code[1]], "sha256")

# 2. Compress with LZMA FORMAT_ALONE + explicit 8-byte uncompressed size (DarwinBoot requirement)
k_lzma = bytearray(lzma.compress(bytes(kdata), format=lzma.FORMAT_ALONE, preset=6))
k_lzma[5:13] = struct.pack("<Q", len(kdata))

# 3. Replace EFI/UniXNU/Payloads/kernel.macho.lzma inside the 80 MiB FAT32 payload via mtools
with tempfile.TemporaryDirectory() as td:
    pimg = os.path.join(td, "payload.img")
    klz = os.path.join(td, "kernel.macho.lzma")
    open(klz, "wb").write(k_lzma)
    with open(vb_in, "rb") as fi, open(pimg, "wb") as fo:
        fi.seek(ram_off)
        fo.write(fi.read(vram_sz))
    subprocess.run(["mdel", "-i", pimg, "::EFI/UniXNU/Payloads/kernel.macho"], check=False)
    subprocess.run(["mcopy", "-o", "-i", pimg, klz, "::EFI/UniXNU/Payloads/kernel.macho.lzma"], check=True)
    shutil.copyfile(vb_in, vb_out)
    with open(vb_out, "r+b") as fo, open(pimg, "rb") as fi:
        fo.seek(ram_off)
        fo.write(fi.read(vram_sz))
print(f"[OK] Repacked {vb_out}")
PY
```

Then flash to the **inactive** slot (e.g. slot `b` while keeping your working slot `a` untouched):
```sh
fastboot flash vendor_boot_b /path/to/vendor_boot_new.img
fastboot --set-active=b
fastboot reboot
```

---

## 6. Known Pitfalls (Save Yourself a 30-Minute CI Round)

1. **Apple `ld64` (macOS CI) vs `ld64.lld` (Linux cross-build)**:
   - Apple `ld64` rejects unresolved `__attribute__((weak_import))` in static kernel links — provide a weak no-op definition (`__attribute__((weak))`) instead.
   - Apple `ld64` rejects duplicate tentative C/C++ globals across `.o` files (e.g. `volatile uint32_t native_adreno_diag;`) — declare `extern` in all but one TU.
2. **Local Feed Overrides vs Core Submodules**:
   - `UniXNU` core ships older `kits/ArmSmmu4K` / `drivers/*` submodules. Any board-upgraded kit/driver (like `kits/ArmSmmu4K` for `QcomIris` `ArmSmmu4KDevice`, or `drivers/QcaBluetooth` for WCN6750 `skip_rx_break`) MUST be tracked locally in this repo and declared with `local = "..."` in `feeds.toml`.
3. **Mesa `meson setup` on macOS Python 3.15+**:
   - Requires `glslang` (`glslangValidator`) via Homebrew AND `meson mako pyyaml packaging setuptools` in the Python venv.
4. **GitHub macOS ARM64 Runner Queue**:
   - If a job fails with `"The job was not acquired by Runner of type hosted even after multiple attempts"`, it is transient GitHub capacity congestion, not a code error — simply re-dispatch the workflow.
5. **Before Publishing Upstream / PRs**:
   - Run `python3 scripts/porting-record.py check --device .` from the `UniXNU` checkout whenever `porting.toml` is updated.
   - Reference docs: [UniXNU Porting](https://unixnu.com/porting/), [Device Repositories](https://unixnu.com/porting/device-repository), [Components](https://unixnu.com/reference/components).
