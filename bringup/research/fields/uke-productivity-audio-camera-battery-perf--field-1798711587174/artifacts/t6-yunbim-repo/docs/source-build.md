# 从源码构建与重新打包

本文说明如何从四个上游仓库和自备输入构建与发布镜像对应的 `boot_uke.img` 与 `vendor_boot_uke.img`，以及如何在不重新构建内核的情况下重打包 `vendor_boot`。Apple 解密 IPSW、设备 unique chip ID、trust cache、GPU addon 与完整原厂固件不属于本仓库内容，需要自行准备。

完整复现路线：

1. 按 [`../patches/README.md`](../patches/README.md) 准备上游树并应用补丁；
2. 构建 UEFI（`boot_uke.img`）；
3. 用 UniXNU 构建 XNU 负载（`payload.uefi`）；
4. 生成 Data 种子（`scratch-data.img` / `.dbr`）；
5. 用与设备固件匹配的原厂 `vendor_boot.img` 打包 `vendor_boot_uke.img`；
6. 构建并安装 UKEButtons；
7. 按根目录 README 的安装步骤刷入并验证。

## 1. 组件与依赖

| 组件 | 来源 | 说明 |
| --- | --- | --- |
| 上游核心 | [TongHuaQWQ/UniXNU](https://github.com/TongHuaQWQ/UniXNU) @ `daafee3` | 应用 `patches/UniXNU-core.patch` |
| UEFI 菜单包 | [Allenwdk/UniXNU](https://github.com/Allenwdk/UniXNU) @ `60e666a` | 应用 `patches/UniXNU-m-uefi.patch`，提供 `UniXNUPkg` 与 `DarwinBootPkg` |
| UKE 板级仓库 | [Allenwdk/UniXNU-uke](https://github.com/Allenwdk/UniXNU-uke) @ `84197ad` | 应用 `patches/UniXNU-uke.patch`，含 XNU 与驱动补丁 |
| UEFI 固件 | [Allenwdk/uefi-uke](https://github.com/Allenwdk/uefi-uke) @ `8044f8f` | 应用 `patches/uefi-uke.patch` 后构建 |
| 按键增强 App | 本仓库 `uke-buttons/` | 纯用户态 Objective-C / C，无额外依赖 |

补丁的应用方式和目录布局见 [`../patches/README.md`](../patches/README.md)。如果只需要刷入发布镜像，不需要执行源码构建，直接按根目录 README 的安装步骤操作即可。

## 2. 构建 UEFI 镜像（`boot_uke.img`）

在应用了 `uefi-uke.patch` 并创建好 `Platforms/Xiaomi/UniXNUPkg`、`Platforms/Xiaomi/DarwinBootPkg` 相对符号链接的 `uefi-uke` 目录中：

```bash
cd uefi-uke
python3 -m venv .venv-edk2
source .venv-edk2/bin/activate
# 如上游提供 requirements.txt 则 pip install -r requirements.txt；
# 并按 uefi-uke 文档准备 EDK II / Python 工具环境。
python3 build_uefi.py -d uke -r RELEASE
```

产物为 `uefi-uke/Mu-uke.img`（约 2.3 MB，Android bootimg），对应 Release 的 `boot_uke.img`。使用 `RELEASE` 而不是 `DEBUG`，调试宏才会被编译掉；如果添加了新的调试输出，请确保它不会在 `RELEASE` 下显示到屏幕或串口。

## 3. 构建内核负载（`payload.uefi`）

按 [UniXNU 构建文档](https://unixnu.com/building) 与 [UniXNU-uke README](https://github.com/Allenwdk/UniXNU-uke) 准备私有输入并构建 `macos-27.3-uke` 内核与 payload。发布镜像中的 payload 是一个 192 MiB FAT32 卷（label `UKEESP`），通过 EDK II `TianoCompress -e --uefi` 压缩为 `payload.uefi`，结构如下：

```text
EFI/UniXNU/
├── unixnu.toml
└── Payloads/
    ├── kernel.macho.0
    ├── kernel.macho.1
    ├── kernel.macho.crypto-hmac.json
    ├── kernel.macho.adt
    ├── kernel.macho.gpuaddon
    ├── kernel.macho.trustcache
    ├── kernel.macho.vroot
    └── scratch-data.img       # 首次启动的 macOS Data 种子
```

发布镜像的 `unixnu.toml` 为静默配置：默认项 `macOS 27.3`（3 秒超时），`kits.autoload = false`，菜单包含 `macOS 27.3`、`Restart` 与 `Power off`，不包含 `Tools` 菜单和 `-v` / `-uketextconsole` / `debug=0x14a` 诊断参数。

### 3.1 重新生成通用 Data 种子（可选）

发布镜像的 `scratch-data.img` 是由上游脚本生成的通用种子：108 GiB APFS 容器，默认本地账号 `uke` / `uke`，未启用自动登录。

```bash
sudo python3 UniXNU/scripts/make-macos-data-seed.py \
  /path/to/26C5035r/base-system.dmg \
  data-seed-generic.dbr \
  --gib 108 --skip-setup --user uke:uke \
  --volume-uuid BB2462E2-040E-4F82-9C69-CACB7A872551
```

- `--gib` 为 Data 容器的期望容量。发布镜像面向 128 GiB 存储的小米平板 7；其他存储容量需要选择匹配的数值并重新打包。
- `--volume-uuid` 必须等于当前内核配置的 `CONFIG_XNU_OWNER_DATA_VOLUME_UUID`（发布内核为上面这个 UUID）。
- 该脚本需要 root 权限（保留 Data 卷模板的属主）并需要 macOS 的 `hdiutil` / `diskutil`。
- 种子只包含系统模板的符号链接和最小本地账号数据；为便于复现，不要使用带个人数据或 `--auto-login` 的种子。

### 3.2 清理并重打包 `vendor_boot`

`tools/repack-payload.py` 会：

1. 从 `--vendor-boot` 指定的镜像提取并解压 UEFI payload；
2. 如提供 `--seed`，用新的 `.dbr` 替换 `scratch-data.img`；
3. 清理 `unixnu.toml`：去掉 `-v`、`-uketextconsole`、`debug=0x14a`，把标题改为 `macOS 27.3`，删除 `Tools` 菜单项；
4. 使用 `--base-vendor-boot`（未指定时等于 `--vendor-boot`）的 DTB、vendor ramdisk table、bootconfig 与 vbmeta 重新打包为 96 MiB 镜像。

**使用发布负载并更换 Data 种子**（基线为 HyperOS 4.0.5.0 `XOZCNXM`）：

```bash
python3 tools/repack-payload.py \
  --vendor-boot vendor_boot_uke.img \
  --seed data-seed-generic.dbr \
  --tiano /path/to/TianoCompress \
  --output vendor_boot_uke_clean.img
```

**使用自备原厂 `vendor_boot.img` 作为固件基线**（例如其他区域版本或不同容量的 ROM）：

```bash
python3 tools/repack-payload.py \
  --vendor-boot vendor_boot_uke.img \
  --base-vendor-boot /path/to/stock/vendor_boot.img \
  --seed data-seed-generic.dbr \
  --tiano /path/to/TianoCompress \
  --output vendor_boot_uke_local.img
```

`--base-vendor-boot` 只提供 DTB、bootconfig 与 vbmeta，负载仍来自 `--vendor-boot`。`--no-quiet` 可保留原 `unixnu.toml` 参数；默认会执行上面的静默清理。`TianoCompress` 来自 EDK II `BaseTools/Source/C/bin/`，在 `uefi-uke` 树中通常位于 `uefi-uke/Mu_Basecore/BaseTools/Source/C/bin/TianoCompress`。

### 3.3 从自行构建的 `payload.uefi` 独立打包

如果已经从源码构建出 `payload.uefi`，可直接与原厂 `vendor_boot.img` 打包：

```bash
python3 tools/pack-vendor-boot.py \
  --stock vendor_boot.img \
  --payload payload.uefi \
  --output vendor_boot_uke.img
```

工具保留原厂 DTB、vendor ramdisk table、bootconfig 与 vbmeta，仅替换 vendor ramdisk，并在 96 MiB 分区末尾写入 AVB footer。发布镜像使用的原厂 HyperOS 4.0.5.0 `XOZCNXM` `vendor_boot.img` SHA-256 为：

```text
6bdb2587a67edfc010e6394b5412d140f120b3f27256390af5c33baf43635ea2
```

## 4. 构建 UKEButtons

```bash
cd uke-buttons
./build.sh
# 产物：build/UKEButtons.app（同时包含后台守护 UKEButtonsDaemon 与说明窗口程序）
```

要求 macOS 14+ 与 Xcode Command Line Tools（`clang`、`codesign`）。构建脚本以 ad-hoc 签名打包 arm64 二进制。安装：

```bash
sudo ./install.sh /path/to/UKEButtons.app
```

`UKEButtonsDaemon.m` 通过 `sysctl kern.uke_buttons_seq` / `kern.uke_buttons_code` 读取内核按键手势事件；全屏截图直接调用 `/usr/sbin/screencapture`，首次需要用户在“系统设置 → 隐私与安全性 → 录屏与系统录音”中授权 `UKEButtonsDaemon`。

`UKEButtonsGUI.m` 仅在用户主动打开 App 时创建“使用说明”窗口；若由系统会话恢复/自动重开启动（`NSApplicationLaunchIsDefaultLaunchKey == NO`），立即退出，保持后台静默。

## 5. 构建产物自检

- [ ] `patches/README.md` 中的上游基线与补丁均可 `git apply --check`
- [ ] `boot_uke.img` 不包含 `UKEDBG`、`UKEHEAP`、`PSCI TEST`、`PON trigger`、`mem dt=` 等启动诊断字符串
- [ ] 解压 `vendor_boot_uke.img` 后，`unixnu.toml` 不含 `-v`、`-uketextconsole`、`debug=0x14a`，标题为 `macOS 27.3`，且没有 `Tools` 菜单项
- [ ] `scratch-data.img` 为按目标容量生成的通用种子，默认本地账号为 `uke` / `uke`
- [ ] `kernel.macho.0` + `kernel.macho.1` 拼接后的 SHA-256 与 `kernel.macho.crypto-hmac.json` 的 `kernel_sha256` 一致，代码区间 HMAC 与 `hmac_sha256` 一致
- [ ] `boot_uke.img` 与 `vendor_boot_uke.img` 的 SHA-256 已同步到 `README.md`、`README.zh-CN.md`、`release/SHA256SUMS` 与 `release/manifest.json`
- [ ] UKEButtons 构建并安装后，后台只运行 `UKEButtonsDaemon`，手动打开 App 才显示说明窗口
- [ ] 在 8 GiB + 128 GiB 的小米平板 7 上完成一次刷入、首次启动、登录、显示与触控、Wi-Fi、蓝牙、音频、电源与 UKEButtons 验证