# UniXNU Updater

> **本软件完全免费开源，请勿付费购买，谨防上当受骗。**

面向 **UniXNU (macOS on ARM64)** 设备的原生 macOS 图形化更新器，采用原生 AppKit / macOS 系统设置「软件更新」风格设计，支持 **个人 Fork GitHub Actions 云构建 Artifact OTA**、**A/B 双槽安全切槽与历史回退**、以及 **用户态组件免重启热更新**。

---

## 核心特性

- **双更新通道（稳定版 vs 快更版）与默认纯 Linux 构建**：
  - **稳定版 · Releases + 清单（默认）**：读取经 Ed25519 验签的 `ota-catalog.json`、`ota-changelog.json` 与 GitHub Releases，仅推送真机验收通过的稳定版本组合；
  - **快更版 · GitHub 标签/Linux**：对比 GitHub 最新 Tag 与 `main` 最新提交，默认对接纯 Linux 16K 内核工作流 `build-kernel-linux.yml`（8 分钟零排队）；
  - **自动检查更新（每 6 小时）**：默认开启后台每 6 小时静默检测更新（可在菜单栏一键开关），发现新版自动推送系统通知。
- **零公开二进制分发 & 内置官方 Ed25519 验签**：
  - 只需配置你自己的设备仓库 Fork 与 Fine-Grained PAT（优先 Data Protection Keychain，其次调用本地 `MinimalAppleSEP` AppVault `UXP3` 按 UID 硬件绑定密封，未启用 `sep=3` 时回退 `UXP2` AES-256-CBC + 随机 IV + HMAC-SHA256，不上传任何第三方）；
  - **Ed25519 供应链签名校验（零外部依赖 RFC 8032）**：内置官方默认公钥（`builtin-official`，Fork 用户可在设置中自定义覆盖并由 `UXP3`/`UXP2` 密封）；自动校验官方自更新 `.zip.sig`、`ota-catalog.json.sig`、`ota-changelog.json.sig`、配套软件 `app_zip` 与 CI 产物 `.sig`，签发脚本见 `scripts/sign-ota.py`（CI 配置 `OTA_SIGNING_KEY` Secret 即可全自动签名）；
  - 自动识别 `8 GB / 12 GB` 内存规格并透传 `ram_sku` 至云端构建，一键同步上游（`merge-upstream`）并触发云端构建；
  - 兼容完整 OTA 镜像、纯 Linux 16K 裸核原地换核（`kern.unixnu_ota_dump_active`）、统一 UEFI（`uke-uefi`）、`AppleAuthStore` 三件套（`uke-apple-auth-store`）与 GPU 驱动（`uke-nativemetal-v2`）。
- **Apple 生态 & 用户态组件开箱自动配置 + `trust-registry.json` 防掉签**：
  - 一键安装 `AppleAuthStore` 三件套（`libunixnu_apple_auth_store.dylib` + `unixnu-anisetted` `:6969` + `unixnu-sapd` `:8099`）并自动从苹果官方渠道提取 FairPlay 引擎；
  - 自动初始化 `/private/var/db/unixnu-auth/auth_native_mode.txt = fast`（App Store 原生登录）与 `cdpd_guard.txt = 0`（放行原生 Octagon/iCloud 密码同步），仅文件不存在时写入，保留用户自定义；
  - 自动检测并将只读 `/System/Volumes/Data/Library/Apple` 软链接转换为真实可写目录，开箱修复 `system_installd` `Code=100`（Xcode 组件及 Apple `.pkg` 安装）；
  - 通过 `/Library/Application Support/UniXNUUpdater/trust-registry.json` 统一维护全部用户态 16K CDHash，单独更新内核、GPU 或 `AppleAuthStore` 时自动保留其他组件签名；
  - **可扩展配套软件（`ota-catalog.json` `kind: "app_zip"`）**：后续新增任何配套 App 只需在签名 `ota-catalog.json` 中登记即可自动出现在「其他可用更新」中，支持 SHA-256 + Ed25519 + 代码签名校验并原子安装到 `/Applications/*.app`。
- **一键用户态与系统脱敏诊断导出**：
  - 主界面右下角提供 **「导出诊断…」** 按钮（菜单栏亦可 `⌘D` 触发），一键导出脱敏报告至桌面，涵盖系统/槽位状态、Ed25519 验签策略、GPU 驱动、`AppleAuthStore` 三件套与 FairPlay 引擎、`auth_native_mode.txt`/`cdpd_guard.txt`、`/Library/Apple` 目录状态、`df -h` 根卷空间、`otctl` Octagon 信任圈状态（仅保留 `State:` 行，脱敏无个人账号信息）以及 `trust-registry.json` 全量记录，绝不导出 PAT 或私钥。
- **6 线程断点续传 + A/B 双槽安全更新**：
  - 支持 HTTP Range 6 线程分块下载与退出后断点续传；
  - 支持 UFS LUN 4 非活动备用槽写入 + 回读 SHA-256 核验 + 原子切槽（无内核写盘接口时自动保持「安全演练模式」）；
  - 支持 **「历史回退…」**：从个人仓库最近成功构建的任意历史版本一键切换/回退。
- **「其他可用更新」（App 自更新 + 用户态套件热更 + GPU 驱动包校验暂存）**：
  - 使用 macOS 原生 SF Symbols 与应用图标按类别区分视觉（软件更新 / Vulkan·Turnip / GPU 驱动 / 显示与旋转 / Gunyah 虚拟化 / NPU·ANE / 安全伴生 / 系统服务）；
  - 支持 `UniXNU Updater.app` 自动检测官方 Release 新版，校验 `.sha256`、ARM64 Mach-O 与签名后原子替换并自动重启；
  - 精确白名单维护必须运行于用户态的开源组件（TurnipDarwinWSI `libvulkan_uke_wsi.dylib`/`libvulkan_freedreno_16k.dylib`/ICD JSON、`uke-rotationsync`、Gunyah `uke-vmm`/`uke-linux`/`uke-docker`/`gunyah-*`、NPU `x1e-*`、`uke-sep-*` 等），自动区分 `#!` 脚本与 Mach-O/dylib 二进制校验，授权后原子安装并免重启热生效；
  - 发现个人 CI 产出的 `uke-nativemetal-v2`（`NativeAdrenoMetalV2.bundle`）时，免提权下载并强制校验 `.sha256`、Mach-O 与签名后暂存至用户私有目录，供 `gpuaddon` + `trustcache` 配套打包使用。
- **原生体验细节**：
  - 原生 Markdown 富文本渲染更新日志；
  - 顶部 `ⓘ` 按钮弹出毛玻璃卡片式当前版本详情 Sheet；
  - 菜单栏原生 SF Symbols 状态指示。

## 安全设计

- **零 Shell 注入面**：提权安装用户态组件时直接通过 `argv[]` 调用 `/usr/bin/install` 与 `/bin/launchctl`，严禁调用 `/bin/sh -c`；
- **精确路径与服务白名单**：仅允许预审核的精确目标路径、权限位（`0755`/`0644`）与服务名；
- **强制完整性、结构与签名校验**：强制要求 64 位 SHA-256 校验通过，可执行文件与 `.bundle` 安装/暂存前强制通过 `codesign --verify --strict` 及 ARM64 Mach-O / 启动镜像头部结构校验；
- **脱敏一键诊断**：支持从菜单栏一键导出脱敏诊断报告（`⌘D`），自动收集系统版本、槽位状态、已加载 GPU 驱动与暂存文件哈希，绝不导出 PAT 或私钥；
- **私有暂存目录防竞态**：使用用户独占 `0700` 缓存目录 + 随机 UUID 子目录，并拒绝向符号链接目标写入；
- **云端传输隔离**：GitHub Actions 模式下仅允许 `https://` 下载。

## 本地编译（macOS）

```bash
chmod +x scripts/build-macos.sh
./scripts/build-macos.sh 0.3.5
open "build/UniXNU Updater.app"
```

## 致谢（Acknowledgements）

- 感谢 [@zus12873](https://github.com/zus12873) 及其开源项目 [zus12873/UniXNU-Updater](https://github.com/zus12873/UniXNU-Updater) 在二进制头部前置结构校验、严格安全边界与一键脱敏诊断设计方面带来的宝贵启发。
- 感谢 [UniXNU](https://github.com/UniXNU) 社区与所有贡献者。

## 开源协议

本项目基于 [BSD-2-Clause-Patent](LICENSE) 协议开源。
