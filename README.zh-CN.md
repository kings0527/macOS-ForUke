# UniXNU-uke-macOS（小米平板 7 / POCO Pad X1 · `uke`, SM7675）

> **当前主推版本：原生 16 KiB 页内核（2026-12-28）** —— 基于 [UniXNU](https://github.com/UniXNU/UniXNU) 在 **Xiaomi Pad 7 / POCO Pad X1（`uke`，骁龙 7+ Gen 3 / SM7675，Adreno 732，支持 8 GB & 12 GB 内存版本）** 上通过 UEFI **裸机原生运行 macOS 27.3（`26C5035r`）**。**非模拟器、非远程桌面**，全部主力特性与性能突破均基于 **原生 16 KiB ARM64 页（`hw.pagesize = 16384`）**。
>
> 配套图形化更新器：[**UniXNU-Updater**](https://github.com/TongHuaQWQ/UniXNU-Updater)（免费开源，支持 8G/12G 自动识别、个人 Fork 云构建与历史回退）｜AI 助手必读指南：[**AGENTS.md**](AGENTS.md)

[English (README.md)](README.md) · [AI Agent 指南 (AGENTS.md)](AGENTS.md) · [UniXNU 官方构建文档](https://unixnu.com/zh/building) · [设备仓规范](https://unixnu.com/zh/porting/device-repository)

> [!IMPORTANT]
> **不分发任何私有二进制资产**：本仓库仅包含开源板级配置、设备树、驱动/探针代码、构建脚本与补丁。Apple IPSW / KDK / trust cache / Data seed 以及高通签名固件（`gen71100`、modem、ADSP、WCN6750、蓝牙、传感器配置）必须由用户自行从设备或官方渠道本地提取，绝不提交至仓库。

---

## 1. 硬件实证状态（2026-12-26 · 原生 16 KiB 主推版 `exp16k-r81b`）

| 模块 | 状态 | 真机实证摘要 |
| --- | --- | --- |
| **原生 16 KiB 内核 + 三簇调度 + 硬件加密** | ✅ **CPU `1,302` / `3,925`** | `hw.pagesize = 16384`（32 KiB 核栈）+ 原生 **`1P (Cortex-X4 2.8 GHz) + 4M (A720) + 3E (A520)`** 三级异构调度（`csw_needed` / `thread_select` 双闸门 X4 升迁）+ 官方 EL0 `SSBS=1` + ARMv8 `AES/SHA1/SHA256/PMULL` 硬件加密；Geekbench 6.7.3 **单核 `1,302`（+56.5%）/ 多核 `3,925`（+54.1%，达原厂安卓 ~80.9%）** |
| **内存（7.19 GiB）与 Swap 策略** | ✅ 真机实证 | 8 GiB 整机可用 **7.19 GiB**（`7,717,634,048 B`）+ 合齐官方 8/8 内存/Swap 优化（2.5 GiB 压缩池封顶、`vm.swapin_iotier_boost=1` 前台换入 `TIER0` UFS 提权、`macos-jetsam-swap-policy`、UFS 4.0 加密 APFS Swap） |
| **Adreno 732 GPU、`NativeMetal V2` 二期特化 & `Adreno740@f24b2ab`** | ✅ **Metal `10,516`** | Adreno 732 (`0x43030b00`) 运行 **`TongHuaQWQ/NativeMetal@211c5f8`**（`feat/uke-a732-v2-perf`：脏域 GMEM preamble、A732 省去 tile-end WFI、Compute `TILE6_3`/Heap UBWC、`has_early_preamble`、`8×1 MiB` LRZ、短 present、小渲染目标 SYSMEM + 上游 `#111`/`#124`/`#126`）+ **`Adreno740@f24b2ab`**（默认 `owned_coherent=1` + IFPC/SMMU/UBW0 修复）+ 3.2 MiB LLCC + 9 档 DCVS；**Geekbench 6 Metal `10,516`**（`F0` 零错，`34.9°C`） |
| **DPU 9.x 3 层硬件叠加、真硬件 VSync、原彩 & 自动亮度** | ✅ 真机实证 | 官方 `GopFramebuffer@379eaa8` + `#30` **3 层硬件叠加**（`VIG0/VIG1` UBWC 4.0 + `DMA0` 硬件光标、`kPlanSlots=256`、`Swap Queue` 零积压）+ **`INTID 115` 真硬件 VSync IRQ**（三连降级根治，`disp_rej rej=0`、`ubwc_diag errs=0`）+ 原生 `CoreBrightness` 双半屏 `DSPP0/1` PCC 4.0 原彩/夜览 + `STK3BCX` 自动亮度 + 800-nit 背光 + 7 档 VFP `30–144 Hz` & 四向自动旋转 |
| **SM7675 Iris 3.0 VPU (`QcomIris@3944d59`)** | ✅ **444 MHz VPU** | 开机实证 `UKE Iris: PAS and HFI startup and shutdown passed (mvs0=444 MHz)`、`kern.vt_paravirt=2`、`VTIsHardwareDecodeSupported(avc1=True, hvc1=True, av01=False)`（严格按 SM7675 规格钳位 4K / `34,560 MB` 且默认关闭 AV1 避免无硬件误报、`UBWC_HBB=15`、10-bit 256 对齐） |
| **存储（UFSHCI 4.0 MCQ）** | ✅ **3.22 GB/s 读** | 原生 8 队列无锁 UFSHCI 4.0 MCQ（`ShengUfs#21` 16K 页对齐修复，顺序读 **3.22 GB/s**、写 **2.85 GB/s**、4K 随机读 **80k IOPS**） |
| **音频、Wi-Fi、AWDL 与蓝牙** | ✅ 真机实证 | 4×FS19xx 内建四扬声器（`LPAIF_VA` 4ch TDM）+ WCD939x SoundWire 内建麦（`48 kHz`，~30 ms 低延迟）+ WCN6750（`ath11k` AHB WB-IS 一致性 DMA，`awdl0` 在线）+ `QcaBluetooth`（3 Mbaud 蓝牙音频） |
| **磁吸键盘套、触控板与电源管理** | ✅ 真机实证 | `nanosic,803` / `WN8030`（`devauth` TA 迁入 `__UNIXNU_RO,__firmware` 零掉线）+ 原生 `AppleMultitouchDriver` 120 Hz 触控板 + 真深度休眠 / 磁吸合盖唤醒 + 正常重启与拔线关机 |
| **图形化授权、SEP 与 Gunyah EL2 虚拟化** | ✅ 真机实证 | Fail-Closed `MinimalAppleACM`（`acm=3`）+ `MinimalAppleSEP`（`sep=3`，只读 QTEE + UFS RPMB）+ `AppleKeyStoreState@2051df3` + `UkeGunyahService` ABI v2（`gunyah-probe=1`，16K macOS 内直启 4K ARM64 Linux SMP） |

---

## 2. 出包与编译教程（云端 CI / AI Agent / 本地编译）

本仓库采用**内核与 GPU 驱动解耦**的双工作流架构，支持三种出包方式：

### 2.1 方式一：GitHub Actions 云端编译（推荐，无需本地 Mac）

无需配置本地 Xcode 或交叉工具链，Fork 本仓库即可使用免费 GitHub macOS 编译机产出与主线一致的 **原生 16 KiB 内核** 与 **`NativeAdrenoMetalV2` v3（`cb282cf`）GPU 插件**：

1. **Fork 本仓库**到你自己的 GitHub 账号下，并在你的 Fork 仓库中启用 **Actions**。
2. **编译原生 16 KiB 内核**（Actions → **`build-uke-kernel-min`** → Run workflow）：
   - `defconfig`：选择 **`uke-macos_defconfig`**
   - `core_repository`：`TongHuaQWQ/UniXNU` ｜ `core_ref`：`macos`
   - `skip_prelink`：`false`
   - `ram_sku`：
     - `auto`（默认，8 GB / 12 GB 通用 4.75 GiB 窗口）
     - `8g`（8 GB 内存版）
     - `12g`（12 GB 内存版，自动启用 6 GiB 高段内存窗口）
   - 完成后在 Artifacts 下载 **`uke-kernel-min`**（内含 `kernel.macho`、`native.macho`、`kernel.json`、`fileset-reference`）。
3. **独立编译 GPU 插件**（Actions → **`build-nativemetal-v2`** → Run workflow）：
   - 留空参数即自动按 `feeds.toml` 锁定编译 **`TongHuaQWQ/NativeMetal@cb282cf`**（Adreno 732 v3 HW-VSC 解锁版）+ pinned Mesa `85fda3b36405`。
   - 几分钟即可在 Artifacts 下载 **`uke-nativemetal-v2`**（`NativeAdrenoMetalV2.bundle` + SHA-256），**后续仅升级 GPU 驱动时无需重编内核**。
4. **设备端更新与组装**：
   - 推荐配合免费开源更新器 [**UniXNU-Updater**](https://github.com/TongHuaQWQ/UniXNU-Updater)（支持 `hw.memsize` 自动识别 8G/12G、自动同步个人 Fork 并触发上述 CI、6 线程断点续传与历史回退）。

---

### 2.2 方式二：使用 AI Agent 一键辅助出包（Antigravity / Claude Code / Codex / Cursor）

本仓库已内置面向 AI Agent 的完整工程指南 [**AGENTS.md**](AGENTS.md)（包含架构图、CI/本地完整构建命令、校验脚本与 Apple `ld64` / Mesa 排坑手册）。克隆本仓库后，直接对你的 AI Agent 说：

> 请先阅读本仓库的 `AGENTS.md`、`board.toml`、`feeds.toml` 和 `proprietary-files.txt`，然后帮我选择【GitHub Actions 云端编译】或【本地编译】完成小米平板 7 (`uke`) 原生 16K macOS 27.3 的内核与 `NativeAdrenoMetalV2` 出包（注意不要向 Git 提交任何私有固件或密钥）。

---

### 2.3 方式三：本地编译（macOS / Linux）

以 [UniXNU 官方构建指南](https://unixnu.com/zh/building) 为准，主推构建 **原生 16 KiB** 镜像。

#### 环境与前提准备

1. **宿主机**：macOS（推荐 Apple Silicon，已装 Xcode CLT + `brew install cmake ninja unifdef llvm mtools dtc`）或 Linux（配合 UniXNU 交叉工具链 `scripts/linux/setup-toolchain.py`；首次生成/扩容根镜像 `seed-data-grow` 需在 macOS 上使用 `hdiutil`）。
2. **已解 BL 锁的小米平板 7 / POCO Pad X1 (`uke`)**，并**提前完整备份原厂分区**（至少保留原厂 `boot_a.img` 与 `vendor_boot_a.img` 用于救砖与回退 Android）。
3. **本机私有输入**（写入 `.gitignore` 忽略的 `UniXNU/unixnu.local.toml` 和 `UniXNU-uke-macOS/local.toml`）：
   - macOS 27.3 (`26C5035r`) IPSW / 解压后的 `kernelcache` 与系统 trust cache
   - 本机 Data seed 与 `unique-chip-id`
   - 按 `proprietary-files.txt` 从本机原厂分区提取的高通固件（`gen71100` GPU/GMU、`vpu30_2v.mbn`、ADSP、WCN6750、蓝牙、传感器配置）

#### 拉取仓库（同级目录结构）

```sh
mkdir -p ~/unixnu-work && cd ~/unixnu-work

# 1. UniXNU 核心构建框架（含 macos-27.3-uke profile）
git clone -b macos https://github.com/TongHuaQWQ/UniXNU.git

# 2. 本设备仓（uke 原生 16K macOS 27.3 主推仓）
git clone https://github.com/TongHuaQWQ/UniXNU-uke-macOS.git

# 3. SM7675 共享 SoC 层（feeds.toml 同级目录）
git clone https://github.com/Allenwdk/UniXNU-sm7675-common.git

# 4. UEFI 固件仓（Mu-Silicium uke + 16K 所需的 32 MiB 对齐 DarwinBoot）
git clone -b uke https://github.com/TongHuaQWQ/uefi-uke.git
```

#### 提取固件、拉取驱动源码与本地编译

1. 按 [`proprietary-files.txt`](proprietary-files.txt) 将本机固件放入 `UniXNU-uke-macOS/.cache/firmware/`（并将 GPU 固件拷贝到 `UniXNU/.cache/firmware/uke-gpu`）。
2. 拉取锁定的开源 Linux 驱动源码（Wi-Fi & VPU）：
   ```sh
   cd ~/unixnu-work/UniXNU-uke-macOS
   python3 drivers/Ath12kWifi/tools/fetch-sources.py
   python3 drivers/QcomIris/tools/fetch-sources.py
   ```
3. 编译 16K 内核、打包 Payload 与 `vendor_boot`：
   ```sh
   cd ~/unixnu-work/UniXNU
   cp ../UniXNU-uke-macOS/local.toml.example ../UniXNU-uke-macOS/local.toml
   ./unixnu fetch xnu libplatform libdispatch AvailabilityVersions libpthread \
                  corecrypto-2023 IOStorageFamily -D ../UniXNU-uke-macOS
   ./unixnu ipsw fetch -D ../UniXNU-uke-macOS

   # Pass 1 引导编译记录 + Pass 2 全量 16K 内核与 Prelink
   ./unixnu defconfig bootstrap_defconfig -D ../UniXNU-uke-macOS
   ./unixnu build kernel --skip-prelink -D ../UniXNU-uke-macOS
   ./unixnu defconfig uke-macos_defconfig -D ../UniXNU-uke-macOS
   ./unixnu tree -D ../UniXNU-uke-macOS
   ./unixnu build kernel -D ../UniXNU-uke-macOS
   ```
4. 本地独立编译 `NativeAdrenoMetalV2.bundle`（macOS 宿主机）：
   ```sh
   python3 ~/unixnu-work/UniXNU-uke-macOS/scripts/build-nativemetal-v2.py \
     --source /path/to/NativeMetal \
     --mesa /path/to/mesa \
     --mesa-build /tmp/build-mesa \
     --output /tmp/out-nmv2
   ```
   > `NativeAdrenoMetalV2` 是纯用户态插件，**无需合入 XNU 内核**。在开启原生 AMFI 的系统上更新它只需将其重新打入 `gpuaddon` 并把新 CDHash 写入 `owner-trust.bundle` 后重打包 `vendor_boot` 即可。

### 2.4 编译配套 UEFI `boot.img`（16K 32 MiB 对齐）

```sh
cd ~/unixnu-work/UniXNU

# 编译 DEBUG 版 SILICIUM_UEFI.fd（注意保持 TARGET=DEBUG 且 PcdUkeUsbHandoff=1）
./unixnu build firmware -D ../UniXNU-uke-macOS --uefi ../uefi-uke

# 打包 boot.img（ramdisk 置空，payload 放在 vendor_boot）
./unixnu bootimg -D ../UniXNU-uke-macOS \
  --uefi ../uefi-uke \
  --ramdisk none \
  -o out/boot-uke-16k.img
```

### 2.7 刷入与回退 Android

`boot.img`（UEFI）与 `vendor_boot`（payload）必须**成对刷写**；日常升级**切勿擦除 `userdata`**：

```sh
# 刷入 16K macOS（成对刷 boot_a + vendor_boot_a）
fastboot flash boot_a out/boot-uke-16k.img
fastboot flash vendor_boot_a out/vendor_boot-uke-16k.img
fastboot set_active a
fastboot reboot
```

**回退原厂 Android**（从你的原厂备份恢复 `boot_a` 与 `vendor_boot_a`）：
```sh
fastboot flash boot_a /path/to/stock/boot_a.img
fastboot flash vendor_boot_a /path/to/stock/vendor_boot_a.img
fastboot reboot
```

---

## 3. 刷机后必看配置与常见问题

### 3.1 解决修改登录密码失败（`passwd` / 系统设置改密报 `AKS Code: e00002c7`）

在平板 macOS 终端执行一次即可恢复 **系统设置 → 更改登录密码** 与 `passwd`：
```sh
sudo dscl . -append /Users/unixnu AuthenticationAuthority ";DisabledTags;SecureToken"
```

### 3.2 启用 `MinimalAppleACM` + `MinimalAppleSEP` 密码自动同步（`acm=3 sep=3`）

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

### 3.3 四向自动旋转（`uke-rotationsync`）与 Gunyah EL2 Linux（`uke-vmm`）

```sh
# 自动旋转守护
clang -O2 -fobjc-arc -framework Foundation -framework IOKit -framework CoreGraphics \
  tools/rotationsync/uke-rotationsync.m -o /usr/local/bin/uke-rotationsync
sudo codesign -s - -f /usr/local/bin/uke-rotationsync

# Gunyah EL2 4K ARM64 Linux 虚拟化
clang -O2 -Wall -Wextra -pthread -framework IOKit -framework CoreFoundation \
  -Ipackage tools/gunyah/uke-vmm.c -o /usr/local/bin/uke-vmm
sudo codesign -s - -f /usr/local/bin/uke-vmm
/usr/local/bin/uke-vmm info && /usr/local/bin/uke-vmm selftest
```

### 3.4 常用内核实时遥测（`sysctl`）

```sh
sysctl hw.pagesize hw.memsize \
       hw.unixnu_dpu_ubwc_scanout kern.unixnu_dpu9_ubwc_diag \
       kern.unixnu_disp_rej kern.unixnu_dpu9_dma_diag \
       kern.unixnu_gpu_dcvs kern.unixnu_cpu_sched kern.vt_paravirt \
       vm.swapusage vm.swapin_iotier_boost
```

### 3.5 安装 `UniXNU-Updater` 与可选 `UniXNU/AppleAuthStore`（含必需内核补丁）

- **无线更新器（推荐）**：从 [`TongHuaQWQ/UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) 安装 `/Applications/UniXNU Updater.app`，支持 Linux 免排队（`build-kernel-linux.yml`）/ macOS 双引擎云构建、独立更新 `NativeAdrenoMetalV2`（`build-nativemetal-v2.yml`），并通过 `/Library/Application Support/UniXNUUpdater/trust-registry.json` 持久化所有 16K CDHash，避免升级内核时冲掉用户态签名。
- **`UniXNU/AppleAuthStore`（可选 Apple ID / iCloud / App Store / APNs 兼容栈）**：
  1. 在 GitHub Actions 运行 **`build-apple-auth-store.yml`**，产出 `uke-apple-auth-store`（含 `libunixnu_apple_auth_store.dylib`、`unixnu-anisetted`、`manifest.json` 16K CDHash 与 `patches/xnu/`）；
  2. **必需内核补丁**：若启用 dylib 注入，请先在内核构建前幂等合入产物自带的 `patches/xnu/apple-auth-store-inject.patch` 与 `patches/xnu/csops-entitlements-teamid.patch`；
  3. **用户态安装与互斥**：先卸载旧版 `libuke_appleid.dylib` / `redwood_anisetted`，再将新版二进制与 `LaunchDaemon` 装到持久化 Data 卷（安装前先 `launchctl bootout` 再 `bootstrap`），并将 `manifest.json` 中的 16K CDHash 写入 `trust-registry.json` 随 `vendor_boot` 同步进 `kernel.macho.trustcache`。

---

## 4. 相关仓库

| 层级 | 仓库 | 分支 / 角色 |
| --- | --- | --- |
| **核心构建器** | [`UniXNU/UniXNU`](https://github.com/UniXNU/UniXNU) / [`TongHuaQWQ/UniXNU-upstream`](https://github.com/TongHuaQWQ/UniXNU-upstream) | 核心构建框架、ARM64 支撑与上游 PR |
| **设备仓（macOS 16K）** | [`TongHuaQWQ/UniXNU-uke-macOS`](https://github.com/TongHuaQWQ/UniXNU-uke-macOS)（本仓库） | `main` — **原生 16 KiB 主推版** `uke` macOS 27.3 设备仓 |
| **设备仓（官方上游）** | [`Allenwdk/UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke) / [`TongHuaQWQ/UniXNU-uke`](https://github.com/TongHuaQWQ/UniXNU-uke) | 官方上游 `uke` 设备仓与 PR fork |
| **Metal 图形前端** | [`TongHuaQWQ/NativeMetal`](https://github.com/TongHuaQWQ/NativeMetal)（fork 自 [`UniXNU/NativeMetal`](https://github.com/UniXNU/NativeMetal)） | `feat/uke-a732-v2-perf`（`211c5f8`）— Adreno 732 二期特化（Metal `10,516`） |
| **引导器** | [`TongHuaQWQ/DarwinBoot`](https://github.com/TongHuaQWQ/DarwinBoot)（fork 自 [`UniXNU/DarwinBoot`](https://github.com/UniXNU/DarwinBoot)） | `r16-uke` — `.lzma` 加载器 + 16K 32 MiB 对齐 |
| **共享 SoC 层** | [`Allenwdk/UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common) | SM7675 共享 SoC 平台层 |
