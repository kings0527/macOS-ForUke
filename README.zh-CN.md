# UniXNU-uke-macOS（小米平板 7 / POCO Pad X1 · `uke`, SM7675）

> **当前主推版本：原生 16 KiB 页内核（2026-12-29 · Linux CI 8 分钟零排队真机全功能实证）** —— 基于 [UniXNU](https://github.com/UniXNU/UniXNU) 在 **Xiaomi Pad 7 / POCO Pad X1（`uke`，骁龙 7+ Gen 3 / SM7675，Adreno 732，支持 8 GB & 12 GB 内存版本）** 上通过 UEFI **裸机原生运行 macOS 27.3（`26C5035r`）**。**非模拟器、非远程桌面**，全部主力特性与性能突破均基于 **原生 16 KiB ARM64 页（`hw.pagesize = 16384`）**。
>
> 配套图形化更新器：[**UniXNU-Updater**](https://github.com/TongHuaQWQ/UniXNU-Updater)（免费开源，支持 8G/12G 自动识别、个人 Fork 云构建与历史回退）｜AI 助手必读指南：[**AGENTS.md**](AGENTS.md)
>
> **特别致谢**：衷心感谢 [**@Allenwdk**](https://github.com/Allenwdk) 在 [`Allenwdk/UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke)、[`Allenwdk/UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common) 与 [`Allenwdk/uefi-uke`](https://github.com/Allenwdk/uefi-uke) 上的开创性工作与持续开源贡献，以及 [**UniXNU**](https://github.com/UniXNU/UniXNU) 上游团队的底层架构支撑。

[English (README.md)](README.md) · [AI Agent 指南 (AGENTS.md)](AGENTS.md) · [🌟 云端构建主推指南](docs/BUILD-GITHUB-ACTIONS.md) · [WSL2 构建指南](docs/BUILD-WSL.md) · [macOS 本地构建指南](docs/BUILD-MACOS-LOCAL.md) · [UniXNU 官方构建文档](https://unixnu.com/zh/building)

> [!IMPORTANT]
> **不分发任何私有二进制资产**：本仓库仅包含开源板级配置、设备树、驱动/探针代码、构建脚本与补丁。Apple IPSW / KDK / trust cache / Data seed 以及高通签名固件（`gen71100`、modem、ADSP、WCN6750、蓝牙、传感器配置）必须由用户自行从设备或官方渠道本地提取，绝不提交至仓库。

### 日常可用核心功能一览
- **小米原生磁吸键盘 & 原生多点触控板**：支持小米 Pad 7 原厂磁吸键盘套（`WN8030` + 国行 QTEE `devauth` 零断连、键盘背光调节、合盖休眠/开盖唤醒）与 120 Hz 原生 `AppleMultitouchDriver` 触控板（三指手势、双指惯性滚动、捏合缩放、按压拖拽）
- **原彩显示、夜览与自动亮度**：原生接入 macOS `CoreBrightness`，支持双半屏硬件 PCC 4.0 **原彩显示（True Tone）** / 夜览、**独立开机自动调节亮度**（不插键盘也可用）与 800-nit 线性背光
- **144 Hz 高刷显示 & 四向自动旋转**：SM7675 DPU 9.x 3 层硬件叠加 + 硬件光标 + `DMA2+DMA3` MPO 直扫 + 真硬件 VSync + QSEED4 硬件缩放 + 重力传感器四向自动旋转
- **完整多媒体与连接**：4×FS19xx 内建四扬声器、WCD939x 内建麦克风、SM7675 Iris 3.0 4K 视频硬解（H.264/HEVC）、WCN6750 Wi-Fi & 蓝牙音频、USB OTG、快充与深度休眠
- **原生 16 KiB 高性能 + 免排队云编译**：Geekbench 6 CPU `1,302 / 3,925`、Metal `10,561`、UFS 4.0 `3.22 GB/s`；支持 GitHub Actions **纯 Linux 8 分钟零排队**自动出包与 [`UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) 无线 OTA 更新

---

## 1. 硬件实证状态（2026-12-29 · 原生 16 KiB `exp16k-r82t` & Linux CI Run `52504140963`）

| 模块 | 状态 | 真机实证摘要 |
| --- | --- | --- |
| **原生 16 KiB 内核 + 三簇调度 + 硬件加密** | ✅ **CPU `1,302` / `3,925`** | `hw.pagesize = 16384`（32 KiB 核栈）+ 原生 **`1P (Cortex-X4 2.8 GHz) + 4M (A720) + 3E (A520)`** 三级异构调度（`csw_needed` / `thread_select` 双闸门 X4 升迁）+ 官方 EL0 `SSBS=1` + ARMv8 `AES/SHA1/SHA256/PMULL` 硬件加密；Geekbench 6.7.3 **单核 `1,302`（+56.5%）/ 多核 `3,925`（+54.1%，达原厂安卓 ~80.9%）** |
| **内存（7.19 GiB / 12 GB 自适应）与 Swap 策略** | ✅ 真机实证 | 8 GiB 整机可用 **7.19 GiB**（`7,717,634,048 B`）+ 8/12 GB 通用单内核（运行时按 `max_mem` 自适应 2.5/4.0 GiB 压缩池与 60%/75% Swap 水位）+ 合齐官方 8/8 内存/Swap 优化（`vm.swapin_iotier_boost=1` 前台换入 `TIER0` UFS 提权、`macos-jetsam-swap-policy`、UFS 4.0 加密 APFS Swap） |
| **Adreno 732 GPU、`NativeMetal V2` V3b + PR #102 & `Adreno740` 16K SMMU Slab** | ✅ **Metal `10,561`** | Adreno 732 (`0x43030b00`) 运行 **`TongHuaQWQ/NativeMetal@7035cd1`**（A732 V3b：8 MiB HW-VSC / Binning VS / Empty-Tile Skip / Per-Draw SDS / Bpp 感知 768 KiB CCU / `air-v3+pso-v1` 持久化缓存 + **PR #102 Mesa `ir3_spill` 补丁根治 Safari/WebKit >2 GiB OOM 崩溃**）+ **`Adreno740` 16K 4×4K SMMU 页表 Slab**（省 75% GPU 页表 Wired RAM）+ 3.2 MiB LLCC + 9 档 DCVS + **`TurnipDarwinWSI` v13 Vulkan 1.4**；**Geekbench 6 Metal `10,561`**（`3-MRT +65.3%`，`F0` 零错） |
| **DPU 9.x `DMA2+DMA3` MPO 直扫、3 层叠加、真硬件 VSync、原彩 & 独立自动亮度** | ✅ **`5.58 µs/flip`** | 官方 `GopFramebuffer@379eaa8` + `#30` **3 层硬件叠加**（`VIG0/VIG1` UBWC 4.0 + `DMA0` 1:1 光标）+ **SM7675 `DMA2+DMA3` 硬件 MPO 叠加层直扫**（`UkeDpu9Overlay`，实证 **`5.58 µs/flip`**）+ **QSEED4 v3.2 全部 12 寄存器硬件缩放与四向自动旋转** + **`INTID 115` 真硬件 VSync IRQ**（`disp_rej rej=0`、`ubwc_diag errs=0`）+ 原生 `CoreBrightness` 双半屏 `DSPP0/1` PCC 4.0 原彩/夜览 + **开机独立启动 `UkeAlsHidService` 自动亮度（不依赖磁吸键盘）** + 800-nit 背光 + 144 Hz |
| **SM7675 Iris 3.0 VPU (`QcomIris@3944d59`)** | ✅ **444 MHz VPU** | 开机实证 `UKE Iris: PAS and HFI startup and shutdown passed (mvs0=444 MHz)`、`kern.vt_paravirt=2`、`VTIsHardwareDecodeSupported(avc1=True, hvc1=True, av01=False)`（严格按 SM7675 规格钳位 4K / `34,560 MB`，`UBWC_HBB=15`，10-bit 256 对齐） |
| **存储（UFSHCI 4.0 MCQ / 3.1 自适应）** | ✅ **3.22 GB/s 读** | 主力 256/512 GB UFS 4.0 满血 8 队列无锁 MCQ（`ShengUfs#21` 16K 页对齐，顺序读 **3.22 GB/s**、写 **2.85 GB/s**、4K 随机读 **80k IOPS**）；8+128 GB UFS 3.1 自动检测 `bSpecVersion < 0x0400` 回退 Legacy 单队列（防 OCS 4 写入报错，不影响 256 GB） |
| **音频、Wi-Fi、AWDL 与蓝牙** | ✅ 真机实证 | 4×FS19xx 内建四扬声器（`LPAIF_VA` 4ch TDM）+ WCD939x SoundWire 内建麦（`48 kHz`，~30 ms 低延迟）+ WCN6750（`ath11k` AHB WB-IS 一致性 DMA，`awdl0` 在线，开机自动绑定原生 Wi-Fi 零 `DHCP-en0` 抢占）+ `QcaBluetooth`（3 Mbaud 蓝牙音频） |
| **磁吸键盘套、原生触控板与电源管理** | ✅ 真机实证 | `nanosic,803` / `WN8030`（`MCU_Upgrade.bin` `82,740 B` + 国行 `devauth` TA `147,544 B` 迁入 `__UNIXNU_RO,__firmware` 零掉线）+ 原生 `AppleMultitouchDriver` 120 Hz 触控板 + 真深度休眠 / 磁吸合盖唤醒 + 正常重启、拔线关机与快充 |
| **图形化授权、SEP AppVault 与 Gunyah EL2 虚拟化** | ✅ 真机实证 | Fail-Closed `MinimalAppleACM`（`acm=3`）+ `MinimalAppleSEP`（`sep=3`，QTEE + UFS RPMB + 非特权 UID 隔离 AppVault `UXP3`）+ `AppleKeyStoreState@2051df3` + `UkeGunyahService` ABI v2（`gunyah-probe=1`，按需 2 GiB 伪 CMA，16K macOS 内直启 4K ARM64 Linux SMP / Docker / `Gunyah-VK`） |
| **纯 Linux 8 分钟免排队 CI + 国行流式固件 + 无线 OTA** | ✅ **Run `52504140963`** | **`build-kernel-linux.yml`**（`ubuntu-latest` + `iig.cpp` `OSMemberFunctionCast` PAC 重签 + 自动 `arm64e ptrauth` 门禁 + 16K 契约门禁 + Ed25519 签名，**8 分钟零排队**）+ `fetch-xiaomi-firmware.yml` 默认国行 `OS2.0.8.0.VOZCNXM`（`v3-cn`）HTTP Range 流式提固件 + 独立 `build-nativemetal-v2.yml` / `build-apple-auth-store.yml` + 配套 [`UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) |

---

## 2. 出包与编译教程（主推云端纯 Linux / WSL2 / macOS 本地）

> **详细防跳步完整指南（含强制拉最新代码、高通固件流式提取、跳过首次欢迎页与用户态补齐）**：
> - 🌟 **[GitHub Actions 纯 Linux 云端构建（主推首选，8 分钟零排队）](docs/BUILD-GITHUB-ACTIONS.md)**
> - **[Windows WSL2 (Ubuntu) 本地构建方案](docs/BUILD-WSL.md)**
> - **[macOS (Xcode) 本地构建方案](docs/BUILD-MACOS-LOCAL.md)**

本仓库采用**内核与 GPU 驱动解耦**的双工作流架构，支持三种出包方式：

### 2.1 方式一：GitHub Actions 云端编译（推荐，无需本地 Mac，纯 Linux 8 分钟免排队）

无需配置本地 Xcode 或交叉工具链，Fork 本仓库即可产出与主线一致的 **原生 16 KiB 内核** 与 **`NativeAdrenoMetalV2` A732 V3b + PR #102（`7035cd1`）GPU 插件**（固件自动从小米官方 CDN 国行 ROM 流式提取，无需手动准备）：

1. **Fork 本仓库**到你自己的 GitHub 账号下，并在你的 Fork 仓库中启用 **Actions**。
2. **编译原生 16 KiB 内核（推荐首选 Linux 免排队引擎）**：
   - **纯 Linux 引擎（默认推荐，~8 分钟零排队，真机全功能实证 Run `52504140963`）**：Actions → **`build-uke-kernel-linux`** → Run workflow，产出 **`uke-kernel-min-linux`**（含 `kernel.macho`、`kernel.macho.sha256`、可选 Ed25519 `kernel.macho.sig`、`native/native.macho`、`kernel.json`）。
   - **macOS 原生引擎（备选）**：Actions → **`build-uke-kernel-min`** → Run workflow，产出同结构 **`uke-kernel-min`**。
   - 常用参数：`defconfig=uke-macos_defconfig`、`core_repository=TongHuaQWQ/UniXNU`、`core_ref=macos`、`skip_prelink=false`、`ram_sku=auto`（`auto`/`8g`/`12g` 产出同一份 8 GB 为主、自适应兼容 12 GB 的通用 16K 内核）、`include_apple_auth_store=false`（默认关闭，不拖慢内核出包）。
   - **8+128 GB 机型说明**：直接复用同一份通用 16K 内核与 UEFI（驱动会自动识别 UFS 3.1 并回退 Legacy 单队列，不干扰 8+256 GB 主设备），**首次建盘只需通过 Actions → `build-uke-data-seed` 将 `data_gib` 设为 `80`**（勿用默认 `192`），详见 [`AGENTS.md §3.6`](AGENTS.md#36-storage-architecture-256-gb-ufs-40-primary-8128-gb-ufs-31-auto-compatible)。
3. **独立编译 GPU 插件**（Actions → **`build-nativemetal-v2`** → Run workflow）：
   - 留空参数即自动按 `feeds.toml` 锁定编译 **`TongHuaQWQ/NativeMetal@7035cd1`**（Adreno 732 V3b HW-VSC + PR #102 Mesa `ir3_spill` 修复）+ pinned Mesa `85fda3b36405`。
   - 几分钟即可在 Artifacts 下载 **`uke-nativemetal-v2`**（`NativeAdrenoMetalV2.bundle` + SHA-256），**后续仅升级 GPU 驱动时无需重编内核**。
4. **设备端更新与组装**：
   - 推荐配合免费开源更新器 [**UniXNU-Updater**](https://github.com/TongHuaQWQ/UniXNU-Updater)（默认支持 `build-kernel-linux.yml` 免排队云构建、独立更新 `NativeAdrenoMetalV2`、`hw.memsize` 自动识别 8G/12G、`trust-registry.json` 持久化 CDHash 与历史回退）。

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

### 3.3.1 用户态组件体检（AI Agent 必做）

刷入 `boot.img` / `vendor_boot.img` 不会自动安装旋转、灵动岛、NPU/ANE、
AppleAuthStore 等用户态组件。仓库提供机器可读清单 `userland-components.json`
与体检脚本：

```sh
python3 scripts/check-userland-components.py            # 人读输出
python3 scripts/check-userland-components.py --strict   # 缺 required/recommended 返回非零
python3 scripts/check-userland-components.py --json     # 给 AI Agent 解析
```

每个组件都记录安装文件、launchd 服务、源码/构建位置与 `修复` 命令；
`MISSING` 时按输出的 `修复` 执行，直到 `--strict` 返回 0。完整说明见

首次安装/修复也可以一条命令完成（热安装，无需重启）：
`sudo python3 scripts/install-userland-components.py --apply`；OTA 清单在
`ota-changelog.json` 的 `userland_updates` 中（raw 文件 + SHA-256 + Ed25519，无需 Release）。
[docs/USERLAND-COMPONENTS.md](docs/USERLAND-COMPONENTS.md)。

### 3.4 常用内核实时遥测与充电上限控制（`sysctl`）

```sh
sysctl hw.pagesize hw.memsize \
       hw.unixnu_dpu_ubwc_scanout kern.unixnu_dpu9_ubwc_diag \
       kern.unixnu_disp_rej kern.unixnu_dpu9_dma_diag \
       kern.unixnu_gpu_dcvs kern.unixnu_cpu_sched kern.vt_paravirt \
       kern.unixnu_charge_limit vm.swapusage vm.swapin_iotier_boost

# 硬件停充与外接旁路供电（基于原厂 XM_PROP_NIGHT_CHARGING 0x37）：
sudo sysctl -w kern.unixnu_charge_limit=80    # 80% 停充转旁路直供
sudo sysctl -w kern.unixnu_charge_limit=100   # 充满 100% 后停充旁路（不再微充）
sudo sysctl -w kern.unixnu_charge_limit=0     # 关闭限制，恢复默认充电
```

### 3.5 安装 `UniXNU-Updater` 与可选 `UniXNU/AppleAuthStore`（含必需内核补丁）

- **无线更新器（推荐）**：从 [`TongHuaQWQ/UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) 安装 `/Applications/UniXNU Updater.app`，支持 Linux 免排队（`build-kernel-linux.yml`）/ macOS 双引擎云构建、独立更新 `NativeAdrenoMetalV2`（`build-nativemetal-v2.yml`），并通过 `/Library/Application Support/UniXNUUpdater/trust-registry.json` 持久化所有 16K CDHash，避免升级内核时冲掉用户态签名。
- **`UniXNU/AppleAuthStore`（可选 Apple ID / iCloud / App Store / APNs 兼容栈）**：
  1. 在 GitHub Actions 运行 **`build-apple-auth-store.yml`**，产出 `uke-apple-auth-store`（含 `libunixnu_apple_auth_store.dylib`、`unixnu-anisetted`、`manifest.json` 16K CDHash 与 `patches/xnu/`）；
  2. **必需内核补丁**：若启用 dylib 注入，请先在内核构建前幂等合入产物自带的 `patches/xnu/apple-auth-store-inject.patch` 与 `patches/xnu/csops-entitlements-teamid.patch`；
  3. **用户态安装与互斥**：先卸载旧版 `libuke_appleid.dylib` / `redwood_anisetted`，再将新版二进制与 `LaunchDaemon` 装到持久化 Data 卷（安装前先 `launchctl bootout` 再 `bootstrap`），并将 `manifest.json` 中的 16K CDHash 写入 `trust-registry.json` 随 `vendor_boot` 同步进 `kernel.macho.trustcache`。

### 3.6 读取 `userdata` 尾部 32 MiB 持久内核日志（排查黑屏 / Panic / 断连）

本仓库默认已开启 `log=1`（`UkeLastLog.c` + `ShengUfs`）：内核运行期间每 2 秒自动向 `userdata` 分区末尾 **32 MiB**（8192 个 4 KiB 块，约 68 分钟循环窗口，与 macOS 根/Data 卷隔离）写入一条 16 KiB 的 `UKELLOG1` 记录；若发生 Panic 也会暂存并在下次启动落盘。

遇到无法进系统或无 SSH 时，可在 **TWRP / Recovery** 下读出日志：

1. **成对刷回原厂 `boot_a` + `vendor_boot_a` 进入 TWRP**（UniXNU 的 `boot_a`/`vendor_boot_a` 无法直接启动 Recovery）：
   ```sh
   fastboot flash boot_a stock_boot_a.img
   fastboot flash vendor_boot_a stock_vendor_boot_a.img
   fastboot reboot recovery
   ```
2. **等待约 10 秒后通过 `adb` 导出 `userdata` 最后 32 MiB**（读取务必用 `skip=`，切勿误写 `of=/dev/block/...`）：
   ```sh
   adb shell 'size=$(blockdev --getsz /dev/block/by-name/userdata); \
              skip=$((size/8-8192)); \
              echo "size=$size skip=$skip"; \
              dd if=/dev/block/by-name/userdata bs=4096 skip=$skip count=8192 of=/tmp/ukelog.bin'
   adb pull /tmp/ukelog.bin ukelog-latest.bin
   ```
3. **使用本仓库自带的解码脚本还原并去重**：
   ```sh
   python3 tools/decode-ukelog.py ukelog-latest.bin -o boot-latest.log
   awk '!seen[$0]++' boot-latest.log > boot-latest.unique.log
   grep -aE "UkeLastLog:|UKE PANIC:|UKE TCH:|UKE WIFI|UKE BATTERY:" boot-latest.unique.log
   ```
4. **切回 macOS**：重新成对刷回 UniXNU 的 `boot_a` 和 `vendor_boot_a` 并 `fastboot reboot`（若想清除旧启动残留，可在 TWRP 用 `dd if=/dev/zero of=/dev/block/by-name/userdata bs=4096 seek=$skip count=8192` **只清零末尾 32 MiB**，切勿漏掉 `seek=$skip`）。

---

## 4. 相关仓库

| 层级 | 仓库 | 分支 / 角色 |
| --- | --- | --- |
| **核心构建器** | [`UniXNU/UniXNU`](https://github.com/UniXNU/UniXNU) / [`TongHuaQWQ/UniXNU-upstream`](https://github.com/TongHuaQWQ/UniXNU-upstream) | 核心构建框架、ARM64 支撑与上游 PR |
| **设备仓（macOS 16K）** | [`TongHuaQWQ/UniXNU-uke-macOS`](https://github.com/TongHuaQWQ/UniXNU-uke-macOS)（本仓库） | `main` — **原生 16 KiB 主推版** `uke` macOS 27.3 设备仓 |
| **设备仓（官方上游）** | [`Allenwdk/UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke) / [`TongHuaQWQ/UniXNU-uke`](https://github.com/TongHuaQWQ/UniXNU-uke) | 官方上游 `uke` 设备仓与 PR fork |
| **Metal 图形前端** | [`TongHuaQWQ/NativeMetal`](https://github.com/TongHuaQWQ/NativeMetal)（fork 自 [`UniXNU/NativeMetal`](https://github.com/UniXNU/NativeMetal)） | `pr/adreno-732-support`（`7035cd1`）— Adreno 732 V3b + PR #102（Metal `10,561`） |
| **Vulkan WSI** | [`TongHuaQWQ/TurnipDarwinWSI`](https://github.com/TongHuaQWQ/TurnipDarwinWSI) | `main`（`3389637`）— v13 Vulkan 1.4 + DPU9 `DMA2+DMA3` MPO 直扫 |
| **图形化更新器** | [`TongHuaQWQ/UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) | `main` — 开源无线 OTA / 云构建 / `trust-registry.json` 管理 |
| **引导器** | [`TongHuaQWQ/DarwinBoot`](https://github.com/TongHuaQWQ/DarwinBoot)（fork 自 [`UniXNU/DarwinBoot`](https://github.com/UniXNU/DarwinBoot)） | `r16-uke` — `.lzma` 加载器 + 16K 32 MiB 对齐 |
| **共享 SoC 层** | [`Allenwdk/UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common) | SM7675 共享 SoC 平台层 |

---

## 5. 致谢

- 特别感谢 [**@Allenwdk**](https://github.com/Allenwdk) 维护与开源 [`UniXNU-uke`](https://github.com/Allenwdk/UniXNU-uke)、[`UniXNU-sm7675-common`](https://github.com/Allenwdk/UniXNU-sm7675-common) 及 [`uefi-uke`](https://github.com/Allenwdk/uefi-uke)，为小米平板 7 (`uke`, SM7675) 的设备仓基座、共享 SoC 层、驱动适配与 12 GB 平台参考奠定了关键基础。
- 感谢 [**UniXNU**](https://github.com/UniXNU/UniXNU) 上游项目与社区贡献者提供的 XNU ARM64 移植框架、图形/显示/存储驱动与工具链生态。
