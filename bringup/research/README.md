# 研究结论、证据与源码快照

## 目录

| 路径 | 内容 |
| --- | --- |
| `fields/<field>/artifacts/**/*.md` | 6 个 Board topic 对应 field 的全部 Markdown 报告（**110 份，约 2.7 MB**，保留原目录结构） |
| `evidence/` | 关键 live 探测输出（`live-*.txt`、`dmesg-live-7035l.txt`） |
| `logs/` | 关键启动/延迟日志：`clean-boot-7035c.log`、`clean-boot-7035e-only.log`、`clean-boot-7035k.log`、`latency_stream.log`（45 s 用户点击期间抓取） |
| `sources/audio-hal-Allenwdk/` | Allenwdk/UniXNU-uke@84197ad 的 v1 HAL 源码、构建脚本、ABI 头、相关 PR/issue 列表与文档 |
| `sources/sheng-main/` | UniXNU/UniXNU-sheng main（**ABI v2**，当前内核不兼容，供未来升级参考）的 hal/、音频/电池/充电/传感器源码与构建脚本 |

> 这些报告是调研时的快照，包含**后来被推翻或修正的判断**。以 `docs/HANDOFF-2026-12-31.md` 和 knowledge 中的“当前状态”为准。已知修正：
> - 12-31 早期认为 Wi-Fi 重启掉线是 login keychain 锁住 → **已推翻**（SSH 的 `security` 报错不能证明 GUI keychain 锁；Wi-Fi 不需要弹 keychain）。真实问题是 Private MAC/AP + 上游缺 Auto-Join event 55。
> - 12-30 GPU 文档说“marker 缺失”不是 7035l 的根因；真正修复是 `gpu-bundle-system=0` 直写 `/Library/GPUBundles`。
> - 7035l 上 `pmset`/电池百分比在 ADSP ~278 s 死后会冻结，低电时应以 `fastboot getvar battery-voltage` / 实际充电时间为准。
> - 早期 `WindowServer timed out fence` 记录（02:06/02:14）与并发的 `log show` 高负载相关；用户点击期间 45 s 抓取为 **0 条** fence/transaction timeout，不能把 1 秒动作延迟归因于 GPU fence。
> - `t2-probe-report.md` 中的 `ChargeLimitPct=0` 是 ADSP 已死后读到的旧值；7035l 的 `BatteryDataStale=Yes` 同理。`uke-sensors=0` 后的实时值待 7035n 验证。

## 六个 field 与主题

1. `flux-1798449249942--field-1798449249974` — 最早解锁/AVB 问题（自编 boot 被拒）；已收敛：补 AVB footer 的 stock os_version props。
2. `uke-16k-first-boot-r16-loader--field-1798543434441` — 16K 首启、UEFI loader、r16 UEFI + AVB props、QR 日志。
3. `uke-autologin-progress-stuck--field-1798701378557` — GPU/WindowServer → 自动登录/Installer Progress 卡幕修复（7035g 首次桌面）。
4. `uke-macos-gpu-loader--field-1798696567048` — GPU loader / NativeMetal / union vs `gpu-bundle-system=0`。
5. `uke-productivity-audio-camera-battery-perf--field-1798711587174` — **当前主战场**：音频（HAL + ADSP 278 s）、电池管理/限流、摄像头不支持、性能与触摸延迟。
6. `uke-wifi-bt-userland--field-1798703717300` — Wi-Fi supplicant、Bluetooth、root 用户态/缺 unixnu userland。

## 先读这几份

- 音频/电池：`fields/...-productivity.../artifacts/t1-scout/t1-audio-battery-report.md`、`t2-probe-report.md`、`t3-seam-report.md`、`t4-invert-report.md`
- 触摸/性能：`...-productivity.../artifacts/t4-invert-report.md` 与 `evidence/live-final-t4-8.txt`、`live-ws-stall-t4-9.txt`、`logs/latency_stream.log`
- Wi-Fi：`fields/uke-wifi-bt-userland--.../artifacts/FINDINGS-spine.md`、`t4-invert-bt-and-wifi-addon-notes.md`
- 自动登录：`fields/uke-autologin-progress-stuck--.../artifacts/t2-probe-report.md`、`t3-seam-seed-login.md`、`t5-seed-fix-recipe.md`
- 16K loader：`fields/uke-16k-first-boot-r16-loader--.../artifacts/REPORT-t1-probe.md`、`t3-seam-report.md`
- GPU：`fields/uke-macos-gpu-loader--.../artifacts/t3-seam-IOGPU-trust-rootcause.md`、`t6-spine-report.md`

## 音频 HAL 源码说明

- 当前内核是 **ABI v1**；`sources/audio-hal-Allenwdk/` 是匹配的 v1 HAL（`SHENG_AUDIO_VERSION 1`，`allen_uke_tree_84197ad.json` 锁定了 commit `84197ad`）。预编译二进制在 `../tools/audio-hal/prebuilt/`。
- `sources/sheng-main/` 是 main 分支（ABI v2）快照，**不能**直接给当前内核加载（`version 1 != 2` → `loaded, not connected`）；仅作为未来升级内核/ABI 或修充电重连 bug 的参考。
- 完整上游仓库：`https://github.com/Allenwdk/UniXNU-uke`（checkout `84197ad85a0c9a952d012ae9fafd451cd2c437e1`）、`https://github.com/UniXNU/UniXNU-sheng`、`https://github.com/TongHuaQWQ/macOS-ForUke`。
