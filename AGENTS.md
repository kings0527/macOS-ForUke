# Agent Guide — `UniXNU-uke-macOS` (Xiaomi Pad 7 / POCO Pad X1 · `uke`, SM7675)

> **Read this file first before editing, building, or dispatching CI.**
> This document is written for AI coding agents (Antigravity, Claude Code, Codex, Cursor, etc.) and contributors helping users build, debug, or package native **16 KiB macOS 27.3 (`26C5035r`)** on **Xiaomi Pad 7 / POCO Pad X1 (`uke`, Qualcomm SM7675 / Adreno 732, 8 GB & 12 GB RAM)**.

---

## ⛔ 0. MANDATORY AI AGENT EXECUTION GATES (DO NOT SKIP OR REORDER)

> **Every AI agent MUST enforce all 5 gates below in order. Skipping steps causes broken builds, missing Qualcomm firmware, lost userland patches, or getting stuck in Setup Assistant.**

1. **Gate 0 — FORCE PULL LATEST CODE FIRST (NON-NEGOTIABLE)**:
   - Most issues reported by users (8+128 GB UFS 3.1, App Store space error, Apple ID / PR #12 4-piece stack, rotation/Dynamic Island first-install activation, Wi-Fi DHCP) are **already fixed on latest `main`**.
   - **Before doing ANY build, edit, or troubleshooting**, force-sync the local checkout / user's Fork to `TongHuaQWQ/UniXNU-uke-macOS:main` (`git fetch origin && git pull --ff-only origin main` or `gh repo sync ... --source TongHuaQWQ/UniXNU-uke-macOS --branch main --force`) and **print the resulting commit hash** to the user. Do NOT proceed on stale code.
2. **Gate 1 — Route to the Exact Build Guide (Prefer GitHub Actions Pure Linux CI)**:
   - 🌟 **Primary Recommended (99% of users, ~8 min, zero local Mac/toolchain needed)**: [`docs/BUILD-GITHUB-ACTIONS.md`](docs/BUILD-GITHUB-ACTIONS.md) — pure Ubuntu Linux cloud build (`build-kernel-linux.yml`) with automatic CN Xiaomi CDN firmware streaming.
   - **Windows WSL2 Local Build**: [`docs/BUILD-WSL.md`](docs/BUILD-WSL.md) — exact `iig.cpp` PAC patch + Actions-identical firmware extraction + Windows `fastboot` flashing.
   - **macOS (Xcode) Local Build**: [`docs/BUILD-MACOS-LOCAL.md`](docs/BUILD-MACOS-LOCAL.md) — replaces legacy 4 KiB `docs/MACOS-BUILD.md`.
3. **Gate 2 — Local Qualcomm Firmware Extraction MUST Match Actions**:
   - NEVER improvise or skip firmware blobs. Run `python3 scripts/fetch-xiaomi-firmware.py --rom cn --partitions bluetooth,modem,vendor,odm --out .cache/firmware` (MUST use `--rom cn` `OS2.0.8.0.VOZCNXM` for `nanosic/MCU_Upgrade.bin` + CN `devauth` TA), copy `.cache/firmware/uke-gpu` to `../UniXNU/.cache/firmware/uke-gpu`, and run `drivers/Ath12kWifi/tools/fetch-sources.py` + `drivers/QcomIris/tools/fetch-sources.py`.
4. **Gate 3 — Skip First-Boot Setup Assistant & ASK User for Locale / Timezone / Admin Password**:
   - Never leave a user stuck on macOS Setup Assistant. **Before configuring**, the AI MUST explicitly ask the user for: **(a) Admin password**, **(b) Timezone** (e.g. `Asia/Shanghai`), and **(c) Locale / Language** (e.g. `zh_CN`).
   - Then write `/private/var/db/.AppleSetupDone` + `com.apple.SetupAssistant` skip keys, apply `systemsetup -settimezone`, `AppleLocale`/`AppleLanguages`, `dscl . -passwd /Users/unixnu "<PASS>"`, and `SecureToken` fix (exact commands in [`docs/BUILD-GITHUB-ACTIONS.md` Step 3](docs/BUILD-GITHUB-ACTIONS.md)).
5. **Gate 4 — Mandatory Userland Component Install & Strict Health Check (Prevent Lost Userland Patches)**:
   - Flashing `boot.img` + `vendor_boot.img` **NEVER** installs userland components. After first boot and every update, you MUST run `sudo python3 scripts/install-userland-components.py --apply` followed by `python3 scripts/check-userland-components.py --strict` until it exits `0`, and install `UniXNU Updater.app` for AppleAuthStore 4-piece stack & future wireless OTA.

---

## 1. Project Overview & Architecture (UniXNU Format-2)

`UniXNU-uke-macOS` is a **Format-2 UniXNU device repository** for `uke`:
- **Kernel & OS**: Native **16 KiB** ARM64 XNU (`__ARM_16K_PG__=1`, `hw.pagesize=16384`, 32 KiB kernel stacks) running macOS 27.3 (`26C5035r`, profile `macos-27.3-uke`, defconfig `uke-macos_defconfig`).
- **Core Builder**: `TongHuaQWQ/UniXNU` (branch `macos`) — carries the `macos-27.3-uke` OS profile and xnu-12377 base series.
- **SoC Layer**: `Allenwdk/UniXNU-sm7675-common` (pinned in `feeds.toml`, checked out as sibling `../UniXNU-sm7675-common`).
- **GPU Metal Frontend (Decoupled)**: `TongHuaQWQ/NativeMetal` (branch `pr/adreno-732-support` @ `7035cd1`, pinned in `feeds.toml`, paired with `patches/mesa/0001-ir3-spill-sparse-next-use-distance.patch` PR #102 Safari/WebKit OOM fix) — builds `NativeAdrenoMetalV2.bundle` independently from XNU.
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
- **Linux Engine (Default, ~8 min, Zero macOS Queue — Real-Hardware Full-Peripheral Verified)**:
  - `build-kernel-linux.yml` runs on `ubuntu-latest` with Ubuntu's native `clang`/`lld`/`llvm` + `TongHuaQWQ/xnu-linux-toolchain` (including the `iig.cpp` `#elif defined(KERNEL) OSMemberFunctionCast` PAC re-sign patch + automated `IOService::_Dispatch` ptrauth gate) and CN ROM firmware cache `v3-cn` (`OS2.0.8.0.VOZCNXM`, including `nanosic/MCU_Upgrade.bin` `82,740 B` + CN `devauth` TA `147,544 B`), and uploads **`uke-kernel-min-linux`** (`kernel.macho`, `kernel.macho.sha256`, optional Ed25519 `kernel.macho.sig`, `native/native.macho`, `kernel.json`, `kernel.map.json`, `logs/`).
  - `apple-auth-store` is opt-in (`include_apple_auth_store=false` by default) so Linux kernel runs complete in ~8 min with `status=completed, conclusion=success` without waiting on macOS runners (immediately visible to `UniXNU-Updater`).
  - **Real-hardware verified** (Run `52504140963`, `06be091`): `stubbed={}`, `missing={}`, `ptrauth IOService::_Dispatch mismatches=0`, `Keyboard(WN8030/I2C): firmware=82740 B`; boots straight to macOS 27.3 (`26C5035r`) desktop on `uke` with `hw.pagesize=16384`, 144 Hz + rotation, True Tone (`pcc_diag rc=0`), Wi-Fi, Bluetooth, audio, VPU, fast charging, Xiaomi Pogo keyboard + trackpad (`ShengKeyboardCover` & `UkeMagicTrackpad` active), and independent Auto-Brightness (`UkeAlsHidService` `CurrentLux`/`CurrentCCT` active).
- **macOS Engine (Native Xcode)**:
  - `build-kernel-min.yml` runs on `macos-latest` and uploads **`uke-kernel-min`** with the exact same artifact layout.
- **How to Dispatch (3 Ways)**:
  1. **On-Device (`UniXNU Updater.app`)**: Select `build-kernel-linux.yml` in Settings → click **Cloud Build** (auto-syncs your Fork and dispatches with `ram_sku=auto`).
  2. **GitHub Web UI**: Open your Fork → **Actions** → `build-uke-kernel-linux` → **Run workflow** (keep defaults: `defconfig=uke-macos_defconfig`, `skip_prelink=false`, `ram_sku=auto`).
  3. **GitHub CLI (`gh`)**:
     ```sh
     # Recommended: Ubuntu zero-queue build (~8 min)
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
- **What it does**: Independently checks out `NativeMetal` (default from `feeds.toml`: `TongHuaQWQ/NativeMetal` `pr/adreno-732-support` @ `7035cd1`, A732 V3b HW-VSC + Binning VS + Empty-Tile Skip + Per-Draw SDS + Bpp-aware CCU) + pinned Mesa (`manifests/mesa_pin.json`) + `patches/mesa/0001-ir3-spill-sparse-next-use-distance.patch` (PR #102 OOM fix), installs `llvm ninja bison flex glslang` + Python venv (`meson mako pyyaml packaging setuptools`) + Rust `rust-src`, runs `scripts/build-nativemetal-v2.py` + `scripts/rust-pac-rewrite.py` + ad-hoc `codesign`, and uploads **`uke-nativemetal-v2`** (`NativeAdrenoMetalV2.bundle`, `NativeAdrenoMetalV2.sha256`, optional Ed25519 `NativeAdrenoMetalV2.sig`).
- **Dispatch via GitHub CLI (`gh`)**:
  ```sh
  gh workflow run build-nativemetal-v2.yml
  # Optional override:
  # gh workflow run build-nativemetal-v2.yml -f native_metal_repo=https://github.com/<you>/NativeMetal.git -f native_metal_ref=<branch-or-sha>
  ```
- **Note on Updating `NativeAdrenoMetalV2`**: It is a userspace Metal bundle, NOT linked into XNU. Under native AMFI, updating it does **not** require rebuilding XNU — just repack `gpuaddon` + update `nativemetal-v2` CDHash in `/Library/Application Support/UniXNUUpdater/trust-registry.json` (handled automatically by `UniXNU-Updater`).

### 3.3 Build `UniXNU/AppleAuthStore` (`build-apple-auth-store.yml`)
- **What it does**: Runs on `macos-15`, executes all 6 host unit tests in `UniXNU/AppleAuthStore`, adapts build scripts & process aliases for macOS 27.3 (`App Store`, `System Settings`, `AppleIDSettings`, `com.apple.iCloudHelper`, `storeuid`, `storekitagent`, `storeaccountd`, `commerce`) plus per-device `+[AMSDevice deviceGUID]` (`en0` MAC fallback), cross-compiles the **three-piece stack** (`libunixnu_apple_auth_store.dylib` + `unixnu-anisetted` `:6969` + `unixnu-sapd` `:8099` Unicorn v2.1.1) with `--pagesize 16384`, bundles `fetch-fp-engines.py`, emits `manifest.json` (SHA-256 + 16K CDHashes + optional Ed25519 `.sig`), and uploads **`uke-apple-auth-store`**.
- **Dispatch via GitHub CLI (`gh`)**:
  ```sh
  gh workflow run build-apple-auth-store.yml -f platform=macos -f pagesize=16384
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

## 3.6 Storage Architecture: 256 GB UFS 4.0 Primary, 8+128 GB UFS 3.1 Auto-Compatible

This repository targets **8+256 GB (UFS 4.0)** as the primary hardware-verified SKU while keeping **8+128 GB (UFS 3.1)** compatible in the **same universal 16K kernel & UEFI** — do **NOT** disable MCQ globally or fork a separate 128 GB kernel.

### Hardware Differences on 8+128 GB Units (Verified Against Stock Factory Image & `uke-linux#20`)
- **Identical**: SoC (SM7675), 8 GB DRAM layout, stock DTBO (single board entry `0x08 0x00`), UEFI (`boot.img`), GPT LUN 0–5 layout (`boot_a`/`vendor_boot_a` = 96 MiB, `super` ≈ 11 GiB), and the 32 MiB `userdata` tail log (dynamically computed from GPT `last_lba`).
- **Different**:
  1. **UFS 3.1 flash** (e.g., SK hynix `HN8T05DEHKX073`, `bSpecVersion = 0x0310`) instead of UFS 4.0 (`0x0400`). Even though the SM7675 host controller reports UFSHCI `ver=0x400` and `CAP.MCQS=1`, enabling MCQ on UFS 3.1 triggers `OCS error = 4` reset storms under heavy writes.
  2. **Smaller `userdata` partition** (~104–106 GiB usable vs. ~225 GiB on 256 GB). The default `192 GiB` APFS Data seed will be rejected by `native_ufs_store_open()` (`reason = "size"`).

### How the Universal Kernel Handles Both Automatically
- `drivers/ShengUfs/NativeUfs.cpp` (`enableUfsMcq()`): before enabling 8-queue MCQ, the driver queries UFS Device Descriptor `bSpecVersion` (offset `0x10..0x11`) on bring-up slot 0:
  - **256 GB / 512 GB UFS 4.0 (`devSpec >= 0x0400`)**: proceeds unchanged into full-speed 8-queue UFSHCI 4.0 MCQ (`gMcqStatus = 1`, `3.22 GB/s`).
  - **8+128 GB UFS 3.1 (`0 < devSpec < 0x0400`)**: automatically stays in **Legacy single-doorbell mode** (`gMcqStatus = -7`), avoiding `OCS error = 4` without requiring custom `boot-args`.
  - **Overrides**: `native-ufs-mcq=0` forces Legacy mode on any device; `native-ufs-mcq=2` forces MCQ even on UFS 3.1 (testing only).

### Step-by-Step Guide for 8+128 GB Users / Agents
1. **Kernel & UEFI**: Use the **exact same** universal 16K `boot.img` and `vendor_boot.img` (`build-kernel-linux.yml` / `build-kernel-min.yml`, `ram_sku=auto`). Do **not** modify `board.toml` or disable MCQ globally.
2. **Build an 80 GiB APFS Data Seed (REQUIRED — do NOT use the 192 GiB seed)**:
   - **Via GitHub Actions** (`build-data-seed.yml`): dispatch with `data_gib=80` (leaves `80 + ~16.4 root + 1 log reserve ≈ 97.4 GiB < 104 GiB`), keeping `volume_uuid=BB2462E2-040E-4F82-9C69-CACB7A872551`.
   - **Or locally on macOS**:
     ```sh
     sudo python3 scripts/make-macos-data-seed.py "$OS_IMAGE" build/macos-data-seed/data.dbr \
       --gib 80 \
       --volume-uuid BB2462E2-040E-4F82-9C69-CACB7A872551
     ```
   - First-time initialization: boot once with `data-reset=1` so the 80 GiB `SHNGDATA` store is written at the end of `userdata`, then remove `data-reset=1`.
3. **Display / Touch Panel Variant Check (Independent of Storage Size)**:
   - Stock `uke` ships two `o82` panels (CSOT `42 02 0b` and Tianma `36 02 0a`). Default builds embed `novatek_nt36532_o82_fw_csot.bin`; if touch does not respond on a Tianma unit, swap in `novatek_nt36532_o82_fw_tm.bin` (listed in `proprietary-files.txt`).
4. **Verification & Diagnostics on 8+128 GB Hardware**:
   - Auto-fallback is compile/logic-verified and awaiting community 8+128 GB hardware reports. Collect:
     ```sh
     ioreg -rn NativeUfsBlock | grep UkeUfsDiag
     # Expected on 8+128 GB UFS 3.1: spec=0x0310 ... mcq=-7
     # Expected on 256/512 GB UFS 4.0: spec=0x0400 ... mcq=1
     ```

---

## 3.7 End-to-End First-Time Installation Guide (Stock Android → Native 16K macOS 27.3)

Use this checklist when guiding a user through a **brand-new installation** from stock Android (never skip Step 1):

1. **Prerequisites & Mandatory Stock Backup**:
   - Unlock the bootloader on Xiaomi Pad 7 / POCO Pad X1 (`uke`, SM7675, 8 GB / 12 GB, 128 GB / 256 GB / 512 GB).
   - Boot TWRP or recovery and back up at minimum stock `boot_a.img` and `vendor_boot_a.img` (plus `modem` / `bluetooth` / `vendor` / `odm` if extracting firmware locally).
   - **Emergency Android Rollback** (always works if `userdata` was not wiped for Android, or re-flash stock ROM):
     ```sh
     fastboot flash boot_a        /path/to/stock_boot_a.img
     fastboot flash vendor_boot_a /path/to/stock_vendor_boot_a.img
     fastboot --set-active=a
     fastboot reboot
     ```
2. **Prepare the Four Flashable Artifacts** (via GitHub Actions on the user's Fork, or locally via `./unixnu`):
   - **Unified 16K UEFI (`boot.img`)**: Run `build-uefi.yml` (streams DXE binaries from official Xiaomi CDN, produces 8G/12G unified `boot-uke-unified.img`).
   - **16K Kernel (`kernel.macho`)**: Run `build-kernel-linux.yml` (`defconfig=uke-macos_defconfig`, `ram_sku=auto`, ~8 min, zero macOS queue).
   - **GPU Plugin (`NativeAdrenoMetalV2.bundle`)**: Run `build-nativemetal-v2.yml` (produces `uke-nativemetal-v2`).
   - **Root & APFS Data Seed (`userdata`)**:
     - Prepare macOS 27.3 (`26C5035r`) root image (`./unixnu userdata -D ../UniXNU-uke-macOS`) and APFS Data seed (`build-data-seed.yml` or `scripts/make-macos-data-seed.py`):
       - **256 GB / 512 GB**: `data_gib=192` (`volume_uuid=BB2462E2-040E-4F82-9C69-CACB7A872551`)
       - **8+128 GB**: **MUST use `data_gib=80`** (see §3.6; `192 GiB` will be rejected on 128 GB `userdata`)
     - Assemble initial `vendor_boot.img` (`./unixnu payload` + `./unixnu bootimg` with `kernel.macho`, `adt`, `vroot`, `gpuaddon`, `trustcache`, `scratch-data.img`).
3. **First-Time Flash (Paired `boot_a` + `vendor_boot_a` + `userdata`)**:
   ```sh
   fastboot flash boot_a        boot-uke-unified.img
   fastboot flash vendor_boot_a vendor_boot_initial.img
   fastboot flash userdata      userdata-root.img
   fastboot --set-active=a
   fastboot reboot
   ```
   - On the **very first boot** to initialize the `SHNGDATA` APFS Data store at the tail of `userdata`, include `data-reset=1` in boot-args once, let macOS boot to Setup Assistant / desktop, then remove `data-reset=1` on subsequent boots so user data persists.
4. **Post-First-Boot One-Stop Setup**:
   - Complete §4.1 (`SecureToken` fix + `uke-sep-tool` + `com.uke.sep-sync.plist`) and §4.2 (`uke-rotationsync` + `/Applications/UniXNU Updater.app`).
   - Run `python3 scripts/check-userland-components.py --strict` and install every MISSING `required`/`recommended` component (dynamic island, NPU/ANE, AppleAuthStore, etc. — see §4.4 and `docs/USERLAND-COMPONENTS.md`).
   - Open **`UniXNU Updater.app`** → install **Apple ID / App Store / iCloud 套件** (`AppleAuthStore` three-piece stack + automatic FairPlay engine fetch + `auth_native_mode.txt=fast` + `cdpd_guard.txt=0` + writable `/System/Volumes/Data/Library/Apple` fix).
   - From this point on, **all future kernel, UEFI, GPU, and userland updates run wirelessly on-device via `UniXNU Updater.app`** with A/B slot protection (no PC / fastboot required).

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
4. **Dynamic Island (`uke-island-setup` + `uke-bind-mount`)**:
   - On-demand 26C5035r Dynamic Island (patches the installed `MenuBarAgent.app` copy in place, no Apple binary shipped). Source/plists: `tools/dynamic-island/`; exact commands: `docs/USERLAND-COMPONENTS.md` §灵动岛.
   - Requires kernel bindfs support (already in `patches/xnu/series`) and the exact 26C5035r `MenuBarAgent` (15,876,048 B). Disable with `touch /private/var/db/uke-dynamic-island-disabled`.
   - **TrustCache**: `uke-bind-mount` carries `com.apple.private.bindfs-allow`; a newly compiled binary not registered in the kernel trustcache is killed by AMFI (`Killed: 9`, verified on device). Reuse a trustcache-registered binary or register its CDHash in the trustcache first. `uke-island-setup` has no private entitlement and compiles/runs on its own. Known r24 trustcache CDHash: `181683a7fbc26a77e24c1034a867243a8915e032`.
5. **Hexagon NPU / ANE (`x1e-aned`, `x1e-npud`, ...)**:
   - Userland sources are pinned to `sqlsec/Snapdragon-Hackintosh` @ `c0d3d98` (`tools/npu/fetch-x1e-sources.sh` + `tools/npu/README.md`).
   - **The kernel `X1ECdsp` / `ANEDriver` / `H11ANEIn` support is not yet in this public repository.** The health checker reports the userland paths as MISSING on public builds; do not claim NPU/ANE works until the kernel driver is upstreamed.

### 4.3 Optional: Installing `UniXNU/AppleAuthStore` (Apple ID / iCloud / App Store / Xcode)
- **Recommended (One-Click via `UniXNU Updater.app`)**:
  - Dispatch `build-apple-auth-store.yml` (`platform=macos`, `pagesize=16384`) on your Fork (or use the signed release catalog), then open **`UniXNU Updater.app`** → **「其他可用更新」** → install **Apple ID / App Store / iCloud 套件**.
  - The Updater automatically installs the three-piece stack (`libunixnu_apple_auth_store.dylib`, `unixnu-anisetted` `:6969`, `unixnu-sapd` `:8099`), fetches official FairPlay engines (`libCoreFP.so`, `libstoreapi.so`) to `/private/var/db/unixnu-auth/fp-engines/`, seeds `auth_native_mode.txt=fast` and `cdpd_guard.txt=0` (if absent), converts read-only `/System/Volumes/Data/Library/Apple` symlink to a real writable directory (fixing `system_installd` `Code=100` for Xcode / Apple `.pkg`), registers all 3 16K CDHashes in `/Library/Application Support/UniXNUUpdater/trust-registry.json`, and repacks `vendor_boot` in place.
- **Manual Notes**:
  - Kernel injection patches (`apple-auth-store-inject.patch` + `csops-entitlements-teamid.patch`) are already included in `patches/xnu/series` and activate automatically only when `/Library/Application Support/UniXNU/AppleAuthStore/libunixnu_apple_auth_store.dylib` exists.
  - Remove any legacy `libuke_appleid.dylib` or `redwood_anisetted` (`com.uke.anisetted`) before installing `AppleAuthStore` (mutually exclusive). See the bottom section **§4 Required macOS 27.3 Userland Configuration** for exact paths and diagnostics.

### 4.4 Userland Component Health Check (MANDATORY for AI agents)

Flashing `boot.img` + `vendor_boot.img` does **not** install the userland components.
The machine-readable registry is [`userland-components.json`](userland-components.json)
(rotation, SEP sync, Gunyah, dynamic island, NPU/ANE, AppleAuthStore, Turnip/Vulkan).

```sh
python3 scripts/check-userland-components.py             # human-readable
python3 scripts/check-userland-components.py --strict     # non-zero if required/recommended missing
python3 scripts/check-userland-components.py --json       # for agents
```

Rules for AI agents:
1. After first boot, after every kernel/OTA update, and whenever the user reports a
   missing feature (rotation, dynamic island, container, App Store), run the checker.
2. For every `MISSING`/`PARTIAL` component with tier `required` or `recommended`, run
   its `repair` command(s) from the output (or read `repair` in the JSON) and then run
   the component's `verify` command.
3. Components with `source_status: "not_in_repo"`/`"external"` cannot be built from this
   repo alone — follow their `notes` (e.g. `TongHuaQWQ/TurnipDarwinWSI`, or the
   maintainer's OTA release) instead of inventing binaries.
4. Re-run `--strict` until it exits 0. Report any remaining blocker with its exact
   missing paths and prerequisites.

For a one-shot first install / repair, use `sudo python3 scripts/install-userland-components.py --apply`
(it installs the signed `userland_updates` raw files from `ota-changelog.json`, verifies SHA-256,
and bootstraps the LaunchDaemons — hot install, no reboot, no Release needed).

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
1. **Install Host Dependencies** (Ubuntu / Arch Linux):
   - Required host tools: `clang`, `lld`, `llvm`, `llvm-dev`, `libclang-dev`, `cmake`, `ninja`, `unifdef`, `mtools`, `device-tree-compiler`, `bison`, `flex`, `python3`, `git`.
   - **Critical `iig-port` PAC Fix**: Upstream `Nyktis/iig-port` omits `#elif defined(KERNEL) #define SimpleMemberFunctionCast(cfnty, self, func) OSMemberFunctionCast(cfnty, &(self), func)` in `iig.cpp`. Without that 2-line patch, any upstream Clang (18/21/23/24) falls back to a raw `union` bit-cast and emits 36 `IOService::_Dispatch` arm64e ptrauth mismatches (instant FPAC panic at boot). Apply the exact `iig.cpp` patch from `build-kernel-linux.yml` before compiling `iig-real`, and verify `0` mismatches after linking.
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
5. **Persistent `userdata` Tail Log (`log=1`, Last 32 MiB)**:
   - `UkeLastLog.c` writes 16 KiB `UKELLOG1` records every 2 s into the final 8192 × 4 KiB blocks of `userdata`.
   - To dump after a panic/freeze: flash stock `boot_a` + `vendor_boot_a` as a pair → `fastboot reboot recovery` → `adb shell 'size=$(blockdev --getsz /dev/block/by-name/userdata); skip=$((size/8-8192)); dd if=/dev/block/by-name/userdata bs=4096 skip=$skip count=8192 of=/tmp/ukelog.bin'` → `adb pull /tmp/ukelog.bin` → `python3 tools/decode-ukelog.py ukelog-latest.bin -o boot.log`.
   - Never omit `seek=$skip` if zeroing the log window, and never link a separate `libUkeUfsLog.a` alongside `ShengUfs`.
6. **Before Publishing Upstream / PRs**:
   - Run `python3 scripts/porting-record.py check --device .` from the `UniXNU` checkout whenever `porting.toml` is updated.
   - Reference docs: [UniXNU Porting](https://unixnu.com/porting/), [Device Repositories](https://unixnu.com/porting/device-repository), [Components](https://unixnu.com/reference/components).

---

## OTA, Ed25519 Signing & Userland Configuration (`UniXNU-Updater`)

> **Full Maintenance Runbook**: See [`docs/OTA-MAINTENANCE.md`](docs/OTA-MAINTENANCE.md) for step-by-step instructions on bumping per-component `0.0.1` SemVer versions, triggering kernel-coupled mandatory userland updates (`required_userland`), managing the developer local ledger (`component-versions.json`), and releasing `UniXNU-Updater`.

### 1. Default CI Workflow & Dual Release Channels
- **Default kernel workflow**: `.github/workflows/build-kernel-linux.yml` (pure Ubuntu Linux cross-build, ~8 min, zero macOS runner queue).
- **Dual channels** (declared in `ota-catalog.json` and `ota-changelog.json`):
  - **Stable (`稳定版`, default in `UniXNU Updater.app`)**: reads Ed25519-verified `ota-catalog.json` (`channels.stable`) + `ota-changelog.json` + GitHub Releases (`releases/latest`). Only bump `channels.stable.version` and tag `vX.Y.Z` after real-hardware verification.
  - **Fast (`快更版`)**: tracks latest GitHub tag (`/tags?per_page=1`) and `main` HEAD green Linux CI builds.

### 2. Ed25519 Artifact & Catalog Signing
- Signing helper: `scripts/sign-ota.py` (RFC 8032 Ed25519, domain-separated `UX-ED25519-FILE-v1` and `UX-ED25519-MANIFEST-v1`).
- CI workflows (`build-kernel-linux.yml`, `build-uefi.yml`, `build-apple-auth-store.yml`, `build-nativemetal-v2.yml`) automatically emit `.sig` files whenever repository secret `OTA_SIGNING_KEY` (`uxedpriv1:...`) is set.
- **Never commit private keys** (`uxedpriv1:...`). Only commit public `.sig` files and the `uxed1:...` public key in `ota-catalog.json`.
- Whenever you edit `ota-catalog.json` or `ota-changelog.json`, re-sign them before pushing:
  ```sh
  python3 scripts/sign-ota.py sign-manifest --key /path/to/ota-ed25519.priv --in ota-catalog.json --out ota-catalog.json.sig
  python3 scripts/sign-ota.py sign-manifest --key /path/to/ota-ed25519.priv --in ota-changelog.json --out ota-changelog.json.sig
  ```

### 3. Adding New Companion Apps or Userland Components
- Register new companion apps (`kind: "app_zip"`, installed to `/Applications/<Name>.app`) or userland components in `ota-catalog.json` under `components` and re-sign `ota-catalog.json.sig`. `UniXNU Updater.app` dynamically verifies and installs `app_zip` packages with SHA-256 + Ed25519 + `codesign` checks without requiring a new Updater release.
- For local detection/repair (flashing does not install userland), add the component to `userland-components.json` (files, launchd labels, tier, source, repair, verify) so `python3 scripts/check-userland-components.py` reports it. See §4.4 and `docs/USERLAND-COMPONENTS.md`.
- To publish repo-sourced userland components via OTA (no GitHub Release, no reboot): put the signed arm64 binaries in `prebuilt/userland/` (or reuse `tools/...` for plists/scripts), bump **only the changed component's individual SemVer** (`0.0.1` → `0.0.2`) in `PACKAGES` inside `scripts/publish-userland-ota.py`, then run `python3 scripts/publish-userland-ota.py --key <ota-ed25519.priv>` to refresh signed `userland_updates` in `ota-changelog.json` (+ re-signed `.sig`) and commit. If a kernel major update requires coupled userland updates, list them in `latest.required_userland` (`ota-changelog.json`) and `channels.stable.required_userland` (`ota-catalog.json`) — see `docs/OTA-MAINTENANCE.md`. Keep the prebuilt trustcache-approved `uke-bind-mount` (CDHash 181683a7...) — do not replace it with a fresh build without updating trustcache.
- All userland binaries requiring AMFI TrustCache whitelisting must register their 16K CDHashes in `/Library/Application Support/UniXNUUpdater/trust-registry.json` (keyed by component name) so kernel, GPU, and `AppleAuthStore` updates never drop each other's signatures when repacking `vendor_boot`. Installed component versions are tracked in `/Library/Application Support/UniXNUUpdater/component-versions.json` (never add an "ignore version" UI button for end users).

### 4. Required macOS 27.3 Userland Configuration (Verified on Real Hardware)
When deploying or debugging the macOS 27.3 userland Apple ecosystem & installer stack (`AppleAuthStore` + App Store + Xcode + iCloud Passwords):
- **Three-piece `AppleAuthStore` stack** (built by `build-apple-auth-store.yml`):
  - `/Library/Application Support/UniXNU/AppleAuthStore/libunixnu_apple_auth_store.dylib` (includes macOS process aliases + `+[AMSDevice deviceGUID]` per-device `en0` MAC fallback)
  - `/usr/local/bin/unixnu-anisetted` (`127.0.0.1:6969`, LaunchDaemon `org.unixnu.anisetted`) — generates unique per-device IDs in `/private/var/db/unixnu-auth/adi/state.json` on first run (never hardcode device IDs)
  - `/usr/local/bin/unixnu-sapd` (`127.0.0.1:8099`, LaunchDaemon `org.unixnu.sapd`) + FairPlay engines (`libCoreFP.so`, `libstoreapi.so`) in `/private/var/db/unixnu-auth/fp-engines/`
- **Runtime flags in `/private/var/db/unixnu-auth/`** (seeded automatically by `UniXNU Updater.app` if absent):
  - `auth_native_mode.txt` = `fast` — required for App Store native `/auth/v1/native/fast` login
  - `cdpd_guard.txt` = `0` — disables iOS non-SEP `cdpd` short-circuit so macOS 27.3 can enroll into Octagon (`otctl status` → `State: Ready`) and sync iCloud Passwords/Keychain
- **Writable `/Library/Apple` for `system_installd`**:
  - On UniXNU Data volumes, `/System/Volumes/Data/Library/Apple` must be a **real writable directory** copied from `/System/Library/Templates/Data/Library/Apple`, NOT a symlink back to the read-only rootfs. Otherwise `system_installd` fails with `PKInstallErrorDomain Code=100` when creating `/Library/Apple/System/Library/InstallerSandboxes` (blocking Xcode first-launch packages and Apple `.pkg` installs).
- **Rootfs free-space mirroring (`patches/xnu-12377/macos-rootfs-statfs-data-space.patch`)**:
  - Mirrors `/System/Volumes/Data` block counts onto `/` in `vfs_getattr()` so `appstoreagent`, `installer`, and Finder see full Data volume capacity instead of the ~2.9 GB sealed System Cryptex DMG (fixes `ASDErrorDomain Code=706` when installing Xcode).
- **Diagnostic triage**: Users can click **「导出诊断…」** (`⌘D`) in `UniXNU Updater.app` to export a redacted desktop report containing slot state, Ed25519 policy, `AppleAuthStore`/FairPlay status, `auth_native_mode.txt`/`cdpd_guard.txt`, `/Library/Apple` type, `df -h`, `otctl` state line, GPU bundle hashes, and `trust-registry.json`.
