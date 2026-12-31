# UniXNU-uke-macos

**小米平板 7 / POCO Pad X1（`uke`）原生运行 macOS 27.3**

[English](README.md) | [简体中文](README.zh-CN.md)

小米平板 7（Xiaomi Pad 7，型号 2410CRP4CC / 2410CRP4CG）与 POCO Pad X1 共用代号为 `uke` 的骁龙 7+ Gen 3（SM7675）平台（区域版本还使用 `uke_p`、`uke_eea_global` 等代号），可以直接在硬件上运行 macOS。原生多点触控、Metal 图形加速、Wi-Fi、蓝牙、四扬声器与 UFS 存储均可在 3.2K 内建屏幕上使用。

这不是虚拟机、远程桌面或模拟器：XNU 内核直接运行在平板硬件上。

本项目是基于 [UniXNU](https://github.com/UniXNU/UniXNU) 与 [UniXNU-uke](https://github.com/Allenwdk/UniXNU-uke) 上游板级支持的设备适配。硬件目标与验证配置为 **小米平板 7 8 GiB + 128 GiB**。

[亮点](#亮点) · [支持状态](#支持状态) · [安装](#安装) · [故障排查](#故障排查) · [常见问题](#常见问题) · [实体按键组合快捷键](#实体按键组合快捷键) · [从源码构建与重新打包](#从源码构建与重新打包) · [许可](#许可)

---

## 亮点

- **原生运行**：XNU 内核直接驱动硬件，八核 CPU 全部启用；不是虚拟机或模拟器。
- **触控优先的 macOS**：3.2K 内建触控屏支持原生多点触控与屏幕键盘，没有外接键盘鼠标也能直接操作。
- **硬件加速**：Adreno 732 通过 NativeMetal 提供原生 Metal 图形加速。
- **日常可用的硬件支持**：Wi-Fi、蓝牙、108 GiB 内置存储、四扬声器与麦克风、电池充电、睡眠唤醒、关机与重启。
- **实体按键组合快捷键**：通过电源键与音量键组合实现截图、静音、屏幕键盘、睡眠与电源菜单等操作。
- **完全开源**：内核与驱动补丁、镜像打包工具和按键快捷键 App 源码全部包含在本仓库中。

### 对应机型名称

| 机型 | 型号 / 区域代号 |
| --- | --- |
| Xiaomi Pad 7（小米平板 7） | `uke`；国行 `2410CRP4CC`，国际版 `2410CRP4CG` |
| POCO Pad X1 | `uke` / `uke_p` / `uke_eea_global`（区域固件） |

以上机型同属 `uke` 设备家族。发布镜像面向小米平板 7 8 GiB + 128 GiB 配置；其他容量版本与 POCO Pad X1 尚未验证，可能需要重新打包 `vendor_boot` 或重新生成对应容量的 Data 种子。

---

## 支持状态

✅ 可用　🟡 部分支持　❌ 暂不支持

### 系统与性能

| 状态 | 功能 | 说明 |
| :---: | --- | --- |
| ✅ | 系统 | macOS 27.3（`26C5035r`，`arm64e`）；开机直接进入桌面，可运行 arm64 应用 |
| ✅ | 启动 | UEFI → UniXNU 菜单 → XNU；默认 3 秒进入 macOS，菜单可用音量键和电源键操作 |
| ✅ | 性能 | 骁龙 7+ Gen 3 八核全部启用；8 GiB 内存机型可用约 6 GiB |
| ✅ | 存储 | 原生 UFS 存储；首次启动自动创建 108 GiB APFS Data 卷，重启后数据保留 |
| ✅ | 图形 | Adreno 732 原生 Metal 硬件加速（NativeMetal）；桌面、浏览器和 Metal 应用正常渲染 |
| 🟡 | 应用兼容 | 可运行 Flutter / Metal 应用与微信、QQ（上游已验证） |
| ❌ | 系统在线更新、FileVault | 暂不支持 |
| ❌ | x86 应用 | 仅支持 arm64 应用 |

### 显示与输入

| 状态 | 功能 | 说明 |
| :---: | --- | --- |
| ✅ | 内建显示屏 | 3200×2136，120 Hz；背光亮度可手动调节 |
| ✅ | 触控屏 | 原生多点触控，支持点按、拖动与滚动 |
| 🟡 | 屏幕键盘 | 可正常弹出和关闭；首次弹出需要数秒 |
| 🟡 | 手写笔 | 支持 Focus Pen Pro 书写与压感（上游已验证，本配置未复测） |
| 🟡 | 键盘保护套 | 支持打字、背光、触控板与合盖息屏（上游已验证，本配置未复测） |
| 🟡 | 外接显示器 | 经 USB-C 输出 DisplayPort，支持扩展或镜像（上游已验证，本配置未复测） |
| ❌ | 自动亮度 | 光线传感器尚未适配 |

### 网络与外设

| 状态 | 功能 | 说明 |
| :---: | --- | --- |
| ✅ | Wi-Fi | 连接 Wi-Fi、自动获取地址、自动加入已保存网络；睡眠唤醒后自动重连 |
| ❌ | AirDrop、连续互通 | 默认关闭 AWDL；AirDrop、Handoff、iPhone Mirroring 等不可用 |
| ✅ | 蓝牙 | 可配对蓝牙键盘、鼠标和音频设备 |
| ✅ | USB-C | 支持充电与数据传输 |
| 🟡 | USB-C 外设 | 扩展坞、USB 键鼠、U 盘与 USB 音频设备（上游已验证，本配置未复测） |

### 电源

| 状态 | 功能 | 说明 |
| :---: | --- | --- |
| ✅ | 电池与充电 | 显示电量与充电状态，充电时电量正常增长 |
| ✅ | 睡眠与唤醒 | 电源键休眠与唤醒，锁屏后自动息屏 |
| ✅ | 关机与重启 | UniXNU 菜单与 macOS 系统电源菜单均可正常关机、重启 |

### 影音

| 状态 | 功能 | 说明 |
| :---: | --- | --- |
| ✅ | 音频 | 四扬声器立体声播放，内置麦克风录音 |
| 🟡 | 视频播放 | H.264 / HEVC 硬件解码；部分网页视频与长时间播放仍需完善 |
| ❌ | 摄像头 | 尚未适配 |

### 其他

| 状态 | 功能 | 说明 |
| :---: | --- | --- |
| ✅ | 时间与时区 | 系统时间与网络时区自动同步 |
| ❌ | 部分 Apple 服务 | 依赖 DRM 或 Apple 私有服务的应用（如 Apple Music）可能无法正常使用 |

### 已知限制

- 发布镜像面向小米平板 7 `uke` 8 GiB + 128 GiB 配置。其他存储容量需要按对应容量重新生成 Data 种子；POCO Pad X1 与其他区域版本尚未验证，可能需要用自备原厂 `vendor_boot.img` 重新打包。
- 发布版 `vendor_boot_uke.img` 使用 HyperOS 4.0.5.0（`XOZCNXM`）原厂 `vendor_boot` 的 DTB、bootconfig 与 vbmeta，并要求已解锁 Bootloader。
- 屏幕键盘首次弹出需要数秒。
- 自动亮度、摄像头与部分视频播放能力尚未完善。
- 本仓库不提供 Apple IPSW、macOS 安装镜像或原厂完整固件。

---

## 安装

> **安装将清除平板上的全部数据。** 首次启动会重建 macOS Data 卷，原 Android / HyperOS 数据不会保留，请提前备份重要内容。

### 准备

- 小米平板 7（`uke`）或 POCO Pad X1；发布镜像面向 8 GiB + 128 GiB 配置
- 已解锁 Bootloader（小米 Mi Unlock 解锁会清除用户数据）
- 一台安装了 Android [Platform-Tools](https://developer.android.com/tools/releases/platform-tools)（`adb` / `fastboot`）的电脑，Windows、macOS 或 Linux 均可
- 一根 USB-C 数据线；平板电量 50% 以上
- 备份当前 `boot_a` / `boot_b` 与 `vendor_boot_a` / `vendor_boot_b` 分区，或保留对应版本的原厂 HyperOS Fastboot ROM 用于回退
- 发布版 `vendor_boot_uke.img` 以 HyperOS 4.0.5.0（`XOZCNXM`）为参考基线；如果平板当前是其他区域版本，请使用自备原厂 `vendor_boot.img` 重新打包负载（见下文）

刷入前先检查设备：

```bash
adb reboot bootloader          # 或关机后按住 音量下 + 电源键
fastboot devices
fastboot getvar product        # 必须显示 product: uke
fastboot getvar unlocked       # 必须显示 unlocked: yes
fastboot getvar current-slot   # a 或 b
```

如果 `product` 不是 `uke` 请立即停止——镜像不适用于其他设备。如果 Bootloader 支持 `fastboot fetch`，请先备份原厂启动分区；否则请保留对应区域的原厂 Fastboot ROM。

```bash
# 可选；需要 Bootloader 支持 `fastboot fetch`
fastboot fetch boot_a boot_a-stock.img
fastboot fetch boot_b boot_b-stock.img
fastboot fetch vendor_boot_a vendor_boot_a-stock.img
fastboot fetch vendor_boot_b vendor_boot_b-stock.img
```

### 使用自备原厂 `vendor_boot.img`（其他区域版本）

发布版 `vendor_boot_uke.img` 保留了 HyperOS 4.0.5.0 `XOZCNXM` 的 DTB、bootconfig 与 vbmeta。如果设备运行其他区域版本（例如 `uke_eea_global`），请从对应官方 Fastboot ROM 中提取原厂 `vendor_boot.img`，用发布负载重新打包：

```bash
python3 tools/repack-payload.py \
  --vendor-boot vendor_boot_uke.img \
  --base-vendor-boot /path/to/stock/vendor_boot.img \
  --tiano /path/to/TianoCompress \
  --output vendor_boot_uke_local.img
```

下文用 `vendor_boot_uke_local.img` 代替 `vendor_boot_uke.img` 刷入。该工具需要 Python 3、`mtools` 与 EDK II `TianoCompress`，详见 [`tools/README.md`](tools/README.md)。如果平板存储容量不同，请先生成对应容量的 Data 种子（见 [`docs/source-build.md`](docs/source-build.md) §3.1），并在命令中加入 `--seed data-seed-<容量>.dbr`。

### 下载与校验

从本仓库的 [Releases](https://github.com/yunbim/UniXNU-uke-macos/releases) 页面下载 `boot_uke.img`、`vendor_boot_uke.img`、`UKEButtons.zip` 与 `SHA256SUMS`。

| 文件 | 大小 | 用途 |
| --- | ---: | --- |
| `boot_uke.img` | 2,428,928 字节 | UEFI 镜像，刷入 `boot_a` / `boot_b` |
| `vendor_boot_uke.img` | 100,663,296 字节（96 MiB） | vendor_boot v4，包含 macOS 27.3 内核与 108 GiB Data 种子，刷入 `vendor_boot_a` / `vendor_boot_b` |
| `UKEButtons.zip` | 380,373 字节 | 可选的实体按键组合快捷键 App（arm64） |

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

### 刷入

> 以下命令适用于任意当前槽位；不确定时先执行 `fastboot getvar current-slot`。

1. 确认设备已被识别：

   ```bash
   fastboot devices
   ```

2. 刷入 `boot` 与 `vendor_boot` 的两个槽位：

   ```bash
   fastboot flash boot_a boot_uke.img
   fastboot flash boot_b boot_uke.img
   fastboot flash vendor_boot_a vendor_boot_uke.img    # 或 vendor_boot_uke_local.img
   fastboot flash vendor_boot_b vendor_boot_uke.img    # 或 vendor_boot_uke_local.img
   fastboot --set-active=a
   fastboot reboot
   ```

   只刷写以上四个分区，不要刷 `vbmeta`、`super`、`userdata`、`dtbo`、`modem` 等分区；任意命令报错时立即停止操作。

3. 首次启动：
   - 显示 `Project Silicium for Xiaomi Pad 7` 启动画面后进入 UniXNU 菜单。
   - 默认选中 `macOS 27.3`，3 秒后自动启动；也可用音量键移动、电源键确认。菜单另有 `Restart` 与 `Power off`。
   - 首次启动会自动初始化 108 GiB Data 卷，耗时可能较长，请耐心等待，不要强制断电。
   - 默认本地账号：**`uke` / `uke`**。首次登录后请尽快修改密码。

4. 修改密码时如遇 AKS / `ODErrorCredentialsOperationFailed`，先在终端以默认账号执行以下命令，再到“系统设置 → 用户与群组”或终端执行 `passwd` 修改密码：

   ```bash
   sudo dscl . -append /Users/uke AuthenticationAuthority ";DisabledTags;SecureToken"
   ```

### 回退

- 刷回备份的 `boot_a` / `boot_b` 与 `vendor_boot_a` / `vendor_boot_b` 镜像；
- 或使用对应区域的小米官方 HyperOS Fastboot ROM 完整刷回原厂系统。
- 不要在自定义系统仍已安装或仍可启动时执行 `fastboot flashing lock` / `flash_all_lock`。

---

## 故障排查

- **任意 fastboot 命令报错**：停止操作，不要继续执行下一条命令。检查数据线/USB 口并重新执行 `fastboot devices`，确认 `fastboot getvar product` 输出 `uke`。
- **卡在启动画面或反复重启**：确认 `boot_a`/`boot_b` 与 `vendor_boot_a`/`vendor_boot_b` 四个分区均已刷写成功。如果平板原本不在 HyperOS 4.0.5.0 `XOZCNXM` 上，请按上文用自备原厂 `vendor_boot.img` 重新打包 `vendor_boot_uke.img`。恢复时可刷回备份的原厂分区，或刷入官方 HyperOS Fastboot ROM。
- **可用空间小于预期**：Data 种子与存储容量不匹配。请按对应容量重新生成种子（见 [`docs/source-build.md`](docs/source-build.md) §3.1），并通过 `tools/repack-payload.py --seed` 换入。
- **首次打开屏幕键盘较慢**：当前版本首次弹出需要数秒，属于预期行为；后续打开和关闭会更快。
- **截图没有反应**：为 `UKEButtonsDaemon` 授予“录屏与系统录音”权限，见 [实体按键组合快捷键](#实体按键组合快捷键)。

---

## 常见问题

- **支持哪些机型？** 小米平板 7（2410CRP4CC / 2410CRP4CG）与 POCO Pad X1，均属 `uke` 平台（区域版本代号包括 `uke_p`、`uke_eea_global`）。发布镜像面向小米平板 7 8 GiB + 128 GiB；其他容量版本与 POCO Pad X1 尚未验证。
- **会清空数据吗？** 会。首次启动会重建 Data 卷，原 Android / HyperOS 数据不会保留；请提前备份并保留官方 Fastboot ROM 用于回退。
- **默认账号和密码是什么？** 用户名 `uke`，密码 `uke`；首次登录后请尽快修改。
- **为什么 Release 不包含 macOS 安装镜像？** 本仓库不再分发 Apple IPSW、macOS 系统镜像或原厂完整固件。预构建的 `vendor_boot_uke.img` 已包含可启动的 macOS 27.3 负载；从源码构建需要自备 Apple IPSW 与设备相关输入。
- **可以和 HyperOS 组成双系统吗？** 发布镜像会替换两个槽位的启动链，不提供双系统切换菜单。要回到 HyperOS，请刷回原厂分区或刷入官方 Fastboot ROM。
- **AirDrop 为什么不可用？** 为保持 Wi-Fi 稳定默认关闭 AWDL，因此 AirDrop、Handoff、连续互通与 iPhone Mirroring 暂不可用。
- **256 GiB 版本或 POCO Pad X1 能用吗？** 平台支持面向 `uke`，但本发布的 Data 种子按 128 GiB 生成，`vendor_boot` 基线来自 `XOZCNXM`。其他容量需要重新生成 Data 种子，其他固件需要配合自备原厂 `vendor_boot.img` 重新打包；硬件行为需要自行验证。

---

## 实体按键组合快捷键

实体按键组合快捷键由可选的 `UKEButtons` 附随应用提供，由后台守护 `UKEButtonsDaemon` 与按需说明窗口组成。系统镜像中不包含该 App，请在首次进入 macOS 后安装：

1. 解压 `UKEButtons.zip` 得到 `UKEButtons.app`。
2. 将仓库中的 `uke-buttons/` 目录与 `UKEButtons.app` 放在平板任意位置。
3. 执行安装脚本：

   ```bash
   sudo /path/to/uke-buttons/install.sh /path/to/UKEButtons.app
   ```

   脚本将 App 安装到 `/Applications/UKEButtons.app`，并安装、加载 LaunchAgent `org.unixnu.uke-buttons`。后台只运行 `UKEButtonsDaemon`；手动打开 App 可查看按键说明窗口。

4. 首次使用全屏截图（电源键 + 音量减）时，在 **系统设置 → 隐私与安全性 → 录屏与系统录音** 中允许 `UKEButtonsDaemon`。如列表中没有该进程，可点击“+”添加 `/Applications/UKEButtons.app/Contents/MacOS/UKEButtonsDaemon`。

| 按键操作 | 动作 |
| --- | --- |
| 双击电源键 | 打开系统截图工具（Shift-Command-5） |
| 三击电源键 | 切换静音 / 恢复音量 |
| 电源键 + 音量减 | 全屏截图（Shift-Command-3 等效，遵循系统截屏保存/剪贴板设置） |
| 电源键 + 音量加 | 开关屏幕键盘 |
| 单击电源键 | 休眠（约 0.3 秒判定双击 / 三击） |
| 长按电源键 | 系统电源菜单 |
| 单按音量键 | 正常调节音量（约 0.1 秒防误触缓冲） |

源码位于 [`uke-buttons/`](uke-buttons/)，在 macOS 上执行 `cd uke-buttons && ./build.sh` 可重新构建（需要 Xcode Command Line Tools）。

---

## 从源码构建与重新打包

仓库结构：

| 路径 | 内容 |
| --- | --- |
| `patches/` | 基于固定 UniXNU 上游提交生成的源码补丁 |
| `tools/` | `vendor_boot` 重打包/打包工具与负载辅助脚本 |
| `uke-buttons/` | 按键快捷键 App 与守护进程源码、安装脚本和构建脚本 |
| `docs/source-build.md` | 完整构建与重打包说明（中文） |
| `release/` | 发布清单与校验和 |

完整复现步骤：

1. **准备上游源码树**：按 [`patches/README.md`](patches/README.md) 中列出的提交克隆四个上游仓库，并应用全部四个补丁：
   `UniXNU-core.patch`、`UniXNU-m-uefi.patch`、`UniXNU-uke.patch`、`uefi-uke.patch`。
2. **构建 UEFI**（`boot_uke.img`）：在 `uefi-uke` 中以 `RELEASE` 模式构建，步骤见 [`docs/source-build.md`](docs/source-build.md) §2。
3. **构建 macOS 27.3 XNU 负载**：使用自备的 `26C5035r` 解密 Apple IPSW、设备 unique chip ID、trust cache、GPU addon 与 ADT 等输入，按 UniXNU 构建流程生成内核与 payload；步骤见 [`docs/source-build.md`](docs/source-build.md) §3 与 [UniXNU 构建文档](https://unixnu.com/building)。
4. **生成 108 GiB APFS Data 种子**：使用 `UniXNU/scripts/make-macos-data-seed.py`（默认本地账号 `uke` / `uke`），或按平板容量修改 `--gib`；见 [`docs/source-build.md`](docs/source-build.md) §3.1。
5. **生成 `vendor_boot_uke.img`**：使用与设备固件匹配的原厂 `vendor_boot.img`：
   - 复用 Release 负载并配合自备原厂镜像：
     `tools/repack-payload.py --vendor-boot vendor_boot_uke.img --base-vendor-boot stock/vendor_boot.img --seed data-seed-generic.dbr --tiano /path/to/TianoCompress --output vendor_boot_uke_local.img`
   - 或使用自行构建的 `payload.uefi`：
     `tools/pack-vendor-boot.py --stock stock/vendor_boot.img --payload payload.uefi --output vendor_boot_uke.img`

   参考基线 HyperOS 4.0.5.0 `XOZCNXM` 的原厂 `vendor_boot.img` SHA-256 为 `6bdb2587a67edfc010e6394b5412d140f120b3f27256390af5c33baf43635ea2`。
6. **构建实体按键组合快捷键 App**：`cd uke-buttons && ./build.sh`，产物位于 `uke-buttons/build/UKEButtons.app`。
7. **刷入验证**：按 [安装](#安装) 一节操作。

`tools/repack-payload.py` 会解码发布负载，可按需替换 `scratch-data.img`，去掉诊断内核参数（`-v`、`-uketextconsole`、`debug=0x14a`）与 `Tools` 菜单项，把菜单标题改为 `macOS 27.3`，并生成完整的 96 MiB `vendor_boot` 镜像。`--base-vendor-boot` 允许在复用发布负载的同时，保留自备原厂 `vendor_boot.img` 的 DTB、bootconfig 与 vbmeta。

完整说明、命令与种子生成步骤见 [`docs/source-build.md`](docs/source-build.md) 与 [`patches/README.md`](patches/README.md)。

---

## 许可

本项目基于以下 UniXNU 上游工作，保留其版权与许可证：

- [UniXNU](https://github.com/UniXNU/UniXNU)（文档：[unixnu.com](https://unixnu.com)）— UEFI 启动框架、启动菜单、DarwinBoot、XNU 内核补丁与驱动框架
- [UniXNU-uke](https://github.com/Allenwdk/UniXNU-uke) — 小米平板 7（`uke`）板级支持与驱动适配
- [Allenwdk/UniXNU](https://github.com/Allenwdk/UniXNU) — UKE 启动菜单与板级配置
- [Allenwdk/uefi-uke](https://github.com/Allenwdk/uefi-uke) — 小米平板 7 UEFI 固件
- [TongHuaQWQ/UniXNU](https://github.com/TongHuaQWQ/UniXNU) — `UniXNU-core.patch` 基线
- [TongHuaQWQ/macOS-ForUke](https://github.com/TongHuaQWQ/macOS-ForUke) — macOS For UKE 文档与板级参考
- EDK II / Mu Basecore 与 Apple XNU 开源补丁

本项目的补丁、工具与按键快捷键 App 采用 **BSD-2-Clause-Patent** 许可，见 [`LICENSE`](LICENSE)。第三方组件仍受其各自许可证约束。

`vendor_boot_uke.img` 保留小米原厂 HyperOS 4.0.5.0 `vendor_boot` 的 DTB、bootconfig 与 vbmeta 头部，仅替换启动负载；如所在地区对再分发原厂固件片段有限制，请使用 `tools/repack-payload.py` / `tools/pack-vendor-boot.py` 配合自备原厂镜像生成镜像。

## 免责声明

本项目为非官方项目，与小米、高通、Apple 均无关联，不提供任何担保。刷机可能清空数据、导致无法开机或硬件损坏，风险自负；请仅刷写本项目说明中的 `boot` 与 `vendor_boot` 分区。

Apple、macOS、Xiaomi、小米平板、Qualcomm、Snapdragon 等商标归其各自所有者所有。