# 已放弃的实验：keychain 解锁 + 重启 airportd 自动重连

**状态：从未安装到设备，不要使用。** 这里保留仅为了说明一次被推翻的假设。

## 当时的假设（错误）

2026-12-31 通过 SSH 看到 `security show-keychain-info ~/Library/Keychains/login.keychain-db` 返回 `User interaction is not allowed`，推测自动登录后 login keychain 未解锁，导致 `wifid/airportd` 取不到已保存的 Wi-Fi 密码，于是每次重启都要手动重输密码。

## 为什么推翻

- **SSH 会话本来就不一定能访问 Aqua 会话的 keychain**；`security` 在 SSH 里的报错不能证明图形会话的 keychain 被锁。
- **连接 Wi-Fi 正常不会弹 keychain 解锁框**；keychain 不是 Wi-Fi 关联失败的原因。
- 真实原因（由 `airportd` 日志与用户操作验证）：
  - `iHangZhou` 是 WPA2-personal-mixed；启用了 Private Wi-Fi Address（随机 MAC）时 AP 曾返回 `denied authentication (status 1)`。
  - 用户把该网络的 **Private Wi-Fi Address 设为 Off**，并“忘记网络 → 重新输入密码”后，新 profile 关联成功（`assoc ... (user)`）。
- 重启后自动加入仍不稳定，是与上游 clean 内核缺少 **Wi-Fi Auto-Join event 55** 有关（见 `research/fields/uke-wifi-bt-userland--field-1798703717300/artifacts/FINDINGS-spine.md`、`t4-invert-bt-and-wifi-addon-notes.md`），不是 keychain。当前可行的办法是：Private Wi-Fi Address 保持 Off；重启后若未自动连，在控制中心手动点 `iHangZhou`（一般无需再输密码；若失败则忽略网络重连）。长期方案是重建内核，合入上游 main ≥ `4235392260`（v1.1.0）的 `WifiNet.cpp`/`ShengEthernet.cpp`（Auto-Join），同时保留 zz324/GPU 补丁。

## 文件（仅存档）

- `wifi-autoconnect.sh`：Aqua LaunchAgent，调用 `security unlock-keychain -p uke1234`，然后写 marker。
- `wifi-rejoin.sh`：root LaunchDaemon，等 marker 后 `killall airportd`。
- 两个 plist。

这两个脚本包含明文密码 `uke1234`，不要放进任何镜像/Release。**结论：不要安装 keychain 解锁或重启 airportd 的守护；它解决不了 Auto-Join 缺失，且会引入额外变量。**
