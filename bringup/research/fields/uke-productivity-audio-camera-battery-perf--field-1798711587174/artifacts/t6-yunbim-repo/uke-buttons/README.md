# UKEButtons

**UniXNU-uke-macos** 的电源键 / 音量键增强工具，运行在小米平板 7 / POCO Pad X1（`uke`）的 macOS 27.3 适配系统中。由两部分组成：

- **`UKEButtonsDaemon`**：轻量后台守护（CoreFoundation + CoreAudio），由 LaunchAgent 开机启动，轮询内核 `kern.uke_buttons_seq` / `kern.uke_buttons_code`，执行截图、静音、屏幕键盘等动作。
- **`UKEButtons`**：`LSUIElement` 的按需说明窗口（AppKit）。只有用户手动从访达打开 App 时才显示“使用说明”窗口；系统会话恢复或开机自动重开时直接退出，不弹窗、不驻留 Dock。

## 构建

```bash
./build.sh
# 输出 build/UKEButtons.app
```

需要 macOS 14+、Xcode Command Line Tools（`clang`、`codesign`）。构建产物为 arm64，采用 ad-hoc 签名。

## 安装

```bash
sudo ./install.sh /path/to/UKEButtons.app
```

脚本会：

1. 复制 App 到 `/Applications/UKEButtons.app`；
2. 安装 `/Library/LaunchAgents/org.unixnu.uke-buttons.plist` 并加载 `org.unixnu.uke-buttons`；
3. 后台只启动 `UKEButtonsDaemon`。

## 屏幕录制权限

首次使用 `电源键 + 音量减` 全屏截图时，如系统未授权，会触发屏幕录制权限请求。请到：

**系统设置 → 隐私与安全性 → 录屏与系统录音**

允许 `UKEButtonsDaemon`（如列表中没有，点击 `+` 添加 `/Applications/UKEButtons.app/Contents/MacOS/UKEButtonsDaemon`），然后再次按键。全屏截图直接调用 `/usr/sbin/screencapture`。

## 按键动作

| 操作 | 动作 |
| --- | --- |
| 双击电源键 | 系统截图工具（Shift-Command-5） |
| 三击电源键 | 静音 / 恢复音量 |
| 电源键 + 音量减 | 全屏截图（Shift-Command-3 等效） |
| 电源键 + 音量加 | 开关屏幕键盘 |
| 单击电源键 | 休眠（约 0.3 秒判定双击 / 三击） |
| 长按电源键 | 系统电源菜单 |
| 单按音量键 | 正常音量调节（约 0.1 秒防误触） |

## 文件

| 文件 | 说明 |
| --- | --- |
| `UKEButtonsDaemon.m` | 后台守护源码 |
| `UKEButtonsGUI.m` | 使用说明窗口源码 |
| `Info.plist` | App Bundle 配置（`LSUIElement=true`、`NSScreenCaptureUsageDescription`） |
| `org.unixnu.uke-buttons.plist` | LaunchAgent（只启动 `UKEButtonsDaemon`） |
| `install.sh` | 安装脚本 |
| `build.sh` | 构建脚本 |
| `Resources/AppIcon.icns` | 应用图标 |