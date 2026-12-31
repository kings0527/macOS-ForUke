# Wi-Fi 修复的历史快照与最终状态

本目录的 `README.md` 写于 2026-12-31 16:10 左右，当时 7035h/i 只是**离线构建、尚未刷入**；后续 7035h 实测 Wi-Fi 扫描/连接成功，7035k 在其基础上增加 SSH，**7035l 是当前设备上的最终稳定版本**。

最终 7035l addon 已包含：`sbin/unixnu-wpa_supplicant`（CDHash `54313832c5dec7ecd33c58adaa7bfc96968abaae`）、`etc/wifi/wpa_supplicant.conf`、`Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`；trustcache 451580 B（seg3 12 项）。

## 最终实测状态

- `iHangZhou`（WPA2-personal-mixed）在 **Private Wi-Fi Address = Off** 且“忘记网络→重新输入密码”后可用；连上后 SSH（`192.168.0.76`）和 Safari 正常。
- 重启后自动加入不稳定；**不要**用 `networksetup -setairportnetwork` 重连（会卡住并断开 Wi-Fi/SSH）。若重启后未连上，在控制中心手动连接 `iHangZhou`（一般不用再输密码）。
- keychain 假设已被推翻，见 `../wifi-autoconnect-NOT-INSTALLED/README.md`；不要安装该目录的守护。
- 长期修复：重建内核，合入上游 main 的 Wi-Fi Auto-Join event 55（`WifiNet.cpp`/`ShengEthernet.cpp`，v1.1.0 ≥ `4235392260`），同时保留 `zz324` sensor RPC、GPU addon mount 等本 fork 补丁。

本目录中的 `.img` 文件**没有上传**；7035h/i 镜像在旧主机 `D:\mipad\build\images-clean\` 与 Release 中（如需回滚，优先用 7035g/k/l）。`candidate-7035i-report.json`、`candidate-report.json` 是 7035h/i 的旧构建报告，hash 可能与后来修订版（README 提到的 direct path）不同，以 Release 为准。
