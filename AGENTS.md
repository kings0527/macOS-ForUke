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
- **Linux Engine (Default, Zero Queue)**: `build-kernel-linux.yml` runs on `ubuntu-latest` using cached `TongHuaQWQ/xnu-linux-toolchain` and uploads **`uke-kernel-min-linux`** (`kernel.macho`, `native.macho`, `kernel.json`, `kernel.macho.sha256`).
- **macOS Engine (Native Xcode)**: `build-kernel-min.yml` runs on `macos-latest` and uploads **`uke-kernel-min`** with identical artifact layout.
- **Dispatch via GitHub CLI (`gh`)**:
  ```sh
  # Recommended: Ubuntu zero-queue build
  gh workflow run build-kernel-linux.yml \
    -f defconfig=uke-macos_defconfig \
    -f core_repository=TongHuaQWQ/UniXNU \
    -f core_ref=macos \
    -f skip_prelink=false \
    -f ram_sku=auto   # auto (8/12GB universal) | 8g | 12g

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
  - `kernel` completes with `unresolved closure references: 0; stubbed functions: 0`, `native.macho` ~30 MiB, `kernel.macho` ~137 MiB.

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

## 5. Workflow B: Local Build (macOS / Linux)

### 4.1 Directory Layout (Sibling Checkouts)
```text
~/unixnu-work/
├── UniXNU/                    # git clone -b macos https://github.com/TongHuaQWQ/UniXNU.git
├── UniXNU-uke-macOS/          # git clone https://github.com/TongHuaQWQ/UniXNU-uke-macOS.git
├── UniXNU-sm7675-common/      # git clone https://github.com/Allenwdk/UniXNU-sm7675-common.git (checkout commit in feeds.toml)
└── uefi-uke/                  # git clone -b uke https://github.com/TongHuaQWQ/uefi-uke.git
```

### 4.2 Local Setup & Kernel Build
1. **Firmware**: Extract stock `uke` blobs per `proprietary-files.txt` into `UniXNU-uke-macOS/.cache/firmware/` (and copy `uke-gpu/` to `UniXNU/.cache/firmware/uke-gpu`).
2. **Local config**: `cp UniXNU-uke-macOS/local.toml.example UniXNU-uke-macOS/local.toml` and fill local IPSW / trust cache / `unique-chip-id`.
3. **Locked Linux driver sources**:
   ```sh
   cd UniXNU-uke-macOS
   python3 drivers/Ath12kWifi/tools/fetch-sources.py
   python3 drivers/QcomIris/tools/fetch-sources.py
   ```
4. **Fetch Apple references & build**:
   ```sh
   cd ../UniXNU
   ./unixnu fetch xnu libplatform libdispatch AvailabilityVersions libpthread corecrypto-2023 IOStorageFamily -D ../UniXNU-uke-macOS
   ./unixnu ipsw fetch -D ../UniXNU-uke-macOS
   ./unixnu defconfig bootstrap_defconfig -D ../UniXNU-uke-macOS
   ./unixnu build kernel --skip-prelink -D ../UniXNU-uke-macOS
   ./unixnu defconfig uke-macos_defconfig -D ../UniXNU-uke-macOS
   ./unixnu tree -D ../UniXNU-uke-macOS
   ./unixnu build kernel -D ../UniXNU-uke-macOS
   ```
5. **Build `NativeAdrenoMetalV2.bundle` locally on macOS**:
   ```sh
   python3 UniXNU-uke-macOS/scripts/build-nativemetal-v2.py \
     --source /path/to/NativeMetal \
     --mesa /path/to/mesa \
     --mesa-build /tmp/build-mesa \
     --output /tmp/out-nmv2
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
