# 🌟 主推构建方案：GitHub Actions 纯 Linux 云端构建（8 分钟零排队）

> **致所有用户与 AI Agent（必读）**：
> 这是 **Xiaomi Pad 7 / POCO Pad X1（`uke`，SM7675）原生 16 KiB macOS 27.3 (`26C5035r`)** **最完善、最稳定、官方主推**的构建方案。
> - **不需要本地 Mac / Xcode / Linux 工具链**：纯 Ubuntu Runner 约 **8 分钟零排队**产出与主线一致的 16K 内核。
> - **全自动提取高通固件**：自动通过 HTTP Range 从小米官方 CDN 国行 ROM（`OS2.0.8.0.VOZCNXM`）流式提取所需固件，零手动踩坑。
> - **严禁跳步**：AI Agent 必须严格按 **Gate 0 → Step 1 → Step 2 → Step 3 → Step 4** 顺序执行，每一步必须输出校验结果后再进入下一步。

---

## ⛔ Gate 0：强制拉取 / 同步最新代码（禁止跳过！）

> **绝大多数用户遇到的问题（8+128 GB 兼容、App Store 空间误报、Apple ID 登录、自动旋转/灵动岛安装、Wi-Fi 抢占等）都已在最新 `main` 中修复。**
> **未完成本步骤前，AI Agent 严禁启动任何编译、排查或提问！**

### 0.1 同步个人 Fork 到上游最新 `main`
- **GitHub 网页端**：打开你的 Fork 仓库 → 点击 **Sync fork → Update branch**，确认顶部显示 `This branch is up to date with TongHuaQWQ/UniXNU-uke-macOS:main`。
- **或使用命令 / GitHub CLI**：
  ```sh
  # 若本地有克隆：
  git fetch origin
  git pull --ff-only origin main
  git log -1 --oneline

  # 若使用个人 Fork，强制同步上游 TongHuaQWQ/UniXNU-uke-macOS main：
  gh repo sync <你的GitHub用户名>/UniXNU-uke-macOS --source TongHuaQWQ/UniXNU-uke-macOS --branch main --force
  ```
- **Gate 0 验收**：必须把当前最新的 commit hash 与提交日期展示给用户，确认与 `TongHuaQWQ/UniXNU-uke-macOS` 的 `main` 一致后再继续。

---

## Step 1：按顺序触发云端工作流（在你的 Fork → Actions）

先确认用户设备规格（**AI 必须先问清楚**）：
- 内存容量：`8 GB` 还是 `12 GB`？（**通用单内核自动适配**，无需改 `board.toml`）
- 存储容量：`128 GB`（UFS 3.1）还是 `256 GB / 512 GB`（UFS 4.0）？（决定 `data_gib` 大小！）

按顺序运行以下工作流：

| 顺序 | 工作流文件 | 推荐参数（勿乱改） | 产出 Artifact | 耗时 |
| --- | --- | --- | --- | --- |
| 1 | **`build-uefi.yml`** | 保持默认（自动流式提小米 CDN DXE） | `uke-uefi`（8G/12G 统一 16K `boot-uke-unified.img`） | ~4 min |
| 2 | **`build-kernel-linux.yml`**（🌟 主推） | `defconfig=uke-macos_defconfig`<br>`core_repository=TongHuaQWQ/UniXNU`<br>`core_ref=macos`<br>`skip_prelink=false`<br>`ram_sku=auto`<br>`include_apple_auth_store=false` | `uke-kernel-min-linux`（`kernel.macho` + `.sha256`） | **~8 min** |
| 3 | **`build-nativemetal-v2.yml`** | 留空默认（自动锁定 `feeds.toml` 的 A732 V3b + PR #102） | `uke-nativemetal-v2`（`NativeAdrenoMetalV2.bundle`） | ~6 min |
| 4 | **`build-data-seed.yml`**（仅首次装机需要） | **8+128 GB 必须填 `data_gib=80`**<br>**256 GB 填 `data_gib=192`**<br>**512 GB 填 `data_gib=400`**<br>`volume_uuid=BB2462E2-040E-4F82-9C69-CACB7A872551` | `uke-macos-data-seed-<size>g`（`data.dbr`） | ~10 min |
| 5 | **`build-apple-auth-store.yml`**（可选，需 Apple ID / App Store / iCloud） | `auth_store_ref=refs/pull/12/head`<br>`platform=macos`<br>`pagesize=16384` | `uke-apple-auth-store`（四件套含 `unixnu-nacd`） | ~8 min |

> **如何判断高通固件是否提取成功**：
> `build-kernel-linux.yml` 会自动调用 `fetch-xiaomi-firmware.yml`（默认 `rom=cn`、`cache_key=v3-cn`）。检查日志中出现：
> - `Keyboard(WN8030/I2C): firmware=82740 B`（国行 `nanosic/MCU_Upgrade.bin`）
> - `ptrauth IOService::_Dispatch mismatches=0`
> - `unresolved closure references: 0; stubbed functions: 0`
> 才算健康出包。

---

## Step 2：组装并刷入（首次装机 vs 日常更新）

### 2.1 日常更新（已有可启动 macOS 的平板，推荐无线 OTA）
直接打开平板上的 **`UniXNU Updater.app`**（从 [`TongHuaQWQ/UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater/releases) 安装最新版），配置个人 Fork 与 PAT，关掉演练模式后点 **检查更新 → 立即更新** 即可自动完成：
- 从当前健康槽导出 `vendor_boot` → 替换新内核并保留 `adt`/`vroot`/`gpuaddon`/`trust-registry.json` → 写入备用 A/B 槽 → 自动切换启动槽（无需电脑与 Fastboot）。

### 2.2 首次装机（从原厂 Android 刷入）
1. **强制备份原厂分区**（未备份禁止刷机）：至少通过 TWRP / Recovery 备份原厂 `boot_a.img` 与 `vendor_boot_a.img`。
2. 按 `AGENTS.md §3.7` / `§5.4` 组装初始 `vendor_boot_initial.img`（含 `kernel.macho` + `adt` + `vroot` + `gpuaddon` + `trustcache` + `scratch-data.img`）与 `userdata-root.img`。
3. 刷入 A 槽并首次初始化 Data 卷（仅首次加 `data-reset=1`，进系统后移除）：
   ```sh
   fastboot flash boot_a        boot-uke-unified.img
   fastboot flash vendor_boot_a vendor_boot_initial.img
   fastboot flash userdata      userdata-root.img
   fastboot --set-active=a
   fastboot reboot
   ```

---

## ⛔ Step 3：首次进系统跳过欢迎页面直进桌面 + 询问地区/时间/管理员密码（AI 必做！）

> **严禁让用户卡在 macOS 首次欢迎向导（Setup Assistant）里反复转圈或不知密码！**
> **AI Agent 在执行下面命令前，必须先主动向用户询问以下 3 项信息（严禁自行编造或留空）：**
> 1. **管理员登录密码**（例如用于 `unixnu` 账号登录、sudo 与 `MinimalAppleSEP` 同步）
> 2. **时区**（例如 `Asia/Shanghai`、`Asia/Tokyo`、`America/Los_Angeles` 等）
> 3. **系统语言与地区**（例如 `zh_CN` 简体中文 / `en_US` 英文）

在首次开机后（通过 SSH 或终端以 `root` / `sudo` 执行；也可在挂载 Data 卷时提前落盘），将 `<USER_PASSWORD>`、`<TIMEZONE>`、`<LOCALE>`、`<LANG>` 替换为用户确认的值：

```sh
# 1. 跳过 macOS 首次 Setup Assistant 欢迎页面，直接进入桌面
sudo touch /private/var/db/.AppleSetupDone
sudo defaults write /Library/Preferences/com.apple.SetupAssistant DidSeeCloudSetup -bool TRUE
sudo defaults write /Library/Preferences/com.apple.SetupAssistant DidSeeSiriSetup -bool TRUE
sudo defaults write /Library/Preferences/com.apple.SetupAssistant DidSeePrivacy -bool TRUE
sudo defaults write /Library/Preferences/com.apple.SetupAssistant DidSeeTouchIDSetup -bool TRUE
sudo defaults write /Library/Preferences/com.apple.SetupAssistant DidSeeAppearanceSetup -bool TRUE
sudo defaults write /Library/Preferences/com.apple.SetupAssistant DidSeeScreenTime -bool TRUE
sudo defaults write /Library/Preferences/com.apple.SetupAssistant DidSeeActivationLock -bool TRUE
sudo defaults write /Library/Preferences/com.apple.SetupAssistant GestureMovieSeen -string "none"

# 2. 设置用户确认的时区与地区语言（示例：Asia/Shanghai、zh_CN、zh-Hans-CN）
sudo systemsetup -settimezone "<TIMEZONE>"
sudo defaults write /Library/Preferences/.GlobalPreferences AppleLocale -string "<LOCALE>"
sudo defaults write /Library/Preferences/.GlobalPreferences AppleLanguages -array "<LANG>"

# 3. 设置管理员密码并修复 SecureToken（防止系统设置改密码报 AKS Code: e00002c7）
sudo dscl . -passwd /Users/unixnu "<USER_PASSWORD>"
sudo dscl . -append /Users/unixnu AuthenticationAuthority ";DisabledTags;SecureToken" 2>/dev/null || true
```

---

## ⛔ Step 4：强制补齐用户态组件与补丁（防用户态补丁丢失！）

> **重大警示**：刷入 `boot.img` + `vendor_boot.img` **绝对不会**自动安装用户态组件！
> 如果跳过本步，用户会遇到：**GUI 管理员密码被拒（缺 `uke-sep-tool`）、无四向自动旋转（缺 `uke-rotationsync`）、无灵动岛、无 Gunyah、无 Apple ID / App Store**。

在平板终端中执行（先确保仓库已拉到最新）：

```sh
# 1. 一键热装官方 Ed25519 签名的全部核心用户态组件（旋转 / SEP 密码同步 / Gunyah / 灵动岛）
#    自动校验 SHA-256、安装至白名单路径并 bootstrap/kickstart LaunchDaemons
sudo python3 scripts/install-userland-components.py --apply

# 2. 强制运行严格健康体检（必须全部 PASS 退出码为 0）
python3 scripts/check-userland-components.py --strict

# 3. 验证 SEP 密码同步与自动旋转已就绪
sudo /usr/local/bin/uke-sep-tool status
/usr/local/bin/uke-rotationsync --status
```

4. **安装 `UniXNU Updater.app`**：从 [`TongHuaQWQ/UniXNU-Updater/releases`](https://github.com/TongHuaQWQ/UniXNU-Updater/releases) 下载最新版拖入 `/Applications/`，打开后一键安装 **Apple ID / App Store / iCloud 套件**（自动补齐 `AppleAuthStore` 四件套、FairPlay 引擎与 TrustCache 登记），此后所有更新均在平板端无线完成。

> 相关文档：
> - Windows WSL2 本地构建：[`docs/BUILD-WSL.md`](BUILD-WSL.md)
> - macOS / Xcode 本地构建：[`docs/BUILD-MACOS-LOCAL.md`](BUILD-MACOS-LOCAL.md)
> - 用户态组件总表：[`docs/USERLAND-COMPONENTS.md`](USERLAND-COMPONENTS.md)
> - 维护与 OTA 发版手册：[`docs/OTA-MAINTENANCE.md`](OTA-MAINTENANCE.md)
