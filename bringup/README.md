# bringup — 2026-12-31 交接包（小米平板 7 / uke / macOS 27.3）

这是把项目交接给另一台电脑/另一个 agent 的完整材料索引。**先读 [docs/HANDOFF-2026-12-31.md](../docs/HANDOFF-2026-12-31.md)**，再按本页找材料。

- 镜像 Release：https://github.com/kings0527/uke-macos-build/releases/tag/bringup-2026-12-31
- 本仓库：https://github.com/kings0527/macos-foruke （PUBLIC）
- Release 仓库：https://github.com/kings0527/uke-macos-build （PUBLIC）
- 完整工作日志：[docs/WORKLOG-2026-12-25.md](../docs/WORKLOG-2026-12-25.md)

## 一眼看状态

- **当前设备**：7035l 已刷；自动登录桌面、触摸（有 ~1 秒动作延迟）、Safari、Wi-Fi（Private MAC Off）、SSH 公钥、蓝牙控制器 On 均可用；无声音、电池遥测 ADSP ~278 s 后冻结、摄像头不支持。
- **交接时设备离线**：用户报“缺电了”，ping/SSH 失败。**先墙充**再操作。
- **下一步**：墙充 → 刷 **7035n**（音频 HAL + `uke-sensors=0` + `touch-hid=2`）→ 按 HANDOFF §6 验收（声音、ADSP/电池/限流、点击延迟与长按、SSH/Wi-Fi/BT）。
- 回滚：**7035l**（稳定基线）或 **7035m**（保留音频但 digitizer 触摸）。

## 目录

| 路径 | 内容 |
| --- | --- |
| [`knowledge/`](knowledge/) | 项目知识库：12-28 首启/AVB 结论 + **12-31 当前 7035l 状态/待验证项**（来源：D:\mipad\knowledge） |
| [`board/`](board/) | 6 个 Board topic 快照（`.board.md`）+ 状态/遗留说明 |
| [`research/README.md`](research/README.md) | 110 份研究结论（6 个 field，保留目录结构）、live 证据、关键启动/延迟日志、HAL 源码快照 |
| [`tools/README.md`](tools/README.md) | 代码与脚本索引：镜像构建、便携刷机、验收、充电守护、音频 HAL、autologin/wifi、SSH 公钥、远程运维 |
| [`manifests/`](manifests/) | 7035k/l/m/n 构建报告与 vendor_boot JSON（hash 证据） |

## 下载镜像并刷 7035n

```sh
git clone https://github.com/kings0527/macos-foruke.git
cd macos-foruke
gh release download bringup-2026-12-31 -R kings0527/uke-macos-build -D release
sha256sum -c release/SHA256SUMS.txt
```

```powershell
# 设备已进 fastboot 且墙充；只换 vendor_boot_a，Data 不动
pwsh -File bringup\tools\flash\flash-candidate.ps1 -Tag 7035n -ImagesDir release
```

详细前置检查、首次刷 `boot_a`、回滚表、readback 陷阱见 HANDOFF §4；验收命令见 HANDOFF §6。

## 交接时设备状态（7035l）

- SSH：`uke@192.168.0.76`（DHCP；用 `tools/remote-ops/scan22b.py` 扫描）；公钥与密码说明见 `tools/ssh/README.md`；私钥**不在仓库**。
- 管理员操作：SSH + `sudo`（密码 `uke1234`，建议交接后立刻改）；GUI 密码弹窗不可靠（缺 SEP/ACM）。
- Wi-Fi：`iHangZhou`，**Private Wi-Fi Address = Off**；重启后若未自动连，手动点一次；**不要**用 `networksetup -setairportnetwork`。
- 验收脚本：`tools/remote-ops/verify-device.sh`（在平板上以 root 运行）；延迟抓取：`tools/remote-ops/capture_latency.sh`。

## 安全与边界

- 仓库 PUBLIC，历史 worklog 含旧密码 `uke1234` 与局域网 IP；请改密、换 SSH 密钥。
- **未上传**：SSH 私钥（`tools/ssh/uke_ed25519`）、`data.dbr`（87 GiB auto-login seed）、`userdata-root.img`（17.6 GB）、全量历史镜像/源码克隆。需要时从旧主机 `D:\mipad` 安全拷取（见 HANDOFF §11）。
- **不要** `fastboot oem lock`；不要低电刷机；不要在 fastboot 里长时间停放低电设备；不要碰 OPPO 手机（`product:PME110`）。
- 7035m/7035n **尚未实机验证**；音频 HAL 是 4K 页签名，16K 系统上若被 AMFI 拒需重签（见 `tools/audio-hal/README.md`）。
- 摄像头（OV13B10 / OV08D10）当前上游无驱动，**不支持**；仅可试 USB-C UVC。

## 验收结果记录

完成后请把结果写回：
1. `docs/WORKLOG-2026-12-25.md`；
2. Board topic `uke-productivity-audio-camera-battery-perf`；
3. 更新 `knowledge/uke-macos-7035l-working-state.md`（或新增成功后基线条目）与 `docs/HANDOFF-2026-12-31.md`；
4. commit + push 到 `build` / `fork` 的 main；如产生新镜像，更新 Release / `SHA256SUMS.txt`。
