# bringup/tools — 代码与运维脚本索引

这里是从旧主机 `D:\mipad\tools\` 与 `.pi-board` artifacts 中整理出的**当前链路所需脚本**（原始 433 个文件/370 MB 大部分是历史候选、临时镜像和一次性探测）。大镜像不在这里，见 GitHub Release `bringup-2026-12-31`。

> **重要**：历史构建脚本是旧主机快照，普遍硬编码 `ROOT = D:\mipad`、`C:\Users\kings\...python...site-packages`、`D:\uke-dump\stock\vendor_boot_a.img`。在新主机上先改这些路径再运行。刷机优先用本目录的便携脚本 `flash/flash-candidate.ps1`；原 `flash-*.ps1` 仅作历史对照（硬编码 fastboot/stock recovery 路径）。

## 目录

| 路径 | 内容 |
| --- | --- |
| `image-build/` | 镜像/候选构建脚本：`make_clean_addon_v2.py`（在 clean payload 上追加 addon/args）、`make_7035k_ssh.py`（SSH 自动启用）、`make_7035l_bt.py`（+bluetooth=1）、`make_7035m_audio.py`（+ShengAudio HAL + trustcache + `uke-sensors=0`）、`make_7035n_touch2.py`（`touch-hid=2`）、`make_7035d_autologin.py`、`make_autologin_payload.py`、`make_vendor_boot.py`、`fix_trustcache_sort.py`、`make_clean_seeded.py`、`make_clean_initial.py`、`make_charge_safe_payload.py` 等 |
| `flash/flash-candidate.ps1` | **推荐**：便携刷 `vendor_boot_a`（可选 `-Boot` 同时刷 r16 UEFI 到 `boot_a`），校验 SHA-256、`battery-soc-ok`、电压 ≥3600 mV |
| `flash/flash-clean-addon-v2-7035{g,k,l,m,n}.ps1`、`flash-7035m-audio.ps1`、`flash/readback-*.ps1` | 旧主机原始脚本（7035k/7035l 由 7035n 脚本改名生成；注释里的旧参数/seed 说明可能过时）。`readback-clear-1231.ps1` 结束后会把 `vendor_boot_a` 恢复成旧 r16 镜像，**必须再刷目标 vendor_boot** |
| `autologin-fix/` | 7035g 自动登录/Installer Progress 修复（4 个 plist/脚本 + README）。已打进 7035k/l/m/n addon |
| `battery-charge-limit/` | `uke-charge-limit.sh` + LaunchDaemon + 配置模板 + 安装/验证说明。已通过 SSH 装到 7035l Data，待 7035n 重启验证 |
| `audio-hal/` | 预编译 ABI v1 `ShengAudio.driver`（yunbim v0.1.0，CDHash `c2f5570d…`）与源码/重签说明；7035m/n 构建依赖它 |
| `wifi-fix/` | 7035h/i 的 Wi-Fi supplicant 构建脚本与报告（历史快照，**不含大镜像**）；最终版在 7035k/l/m/n 里 |
| `wifi-autoconnect-NOT-INSTALLED/` | 一次被否决的 keychain 自动重连实验，**从未安装，不要使用**；原因见其 README |
| `remote-ops/` | SSH 远程脚本：状态/音频/电池/Wi-Fi/触摸延迟采集、`scan22b.py` 扫局域网 SSH、`verify-device.sh`（7035n 刷后一体检查）、`capture_latency.sh`（45 s 日志抓取） |
| `ssh/` | 只包含公钥 `uke_ed25519.pub` 与接管说明；**私钥不在此仓库** |
| `enable-location-best-effort.sh` | 重建“打开定位服务”的尽力脚本（原操作命令未留存，未跨重启验证） |

## 构建链（当前 7035l → 7035m/n）

- `7035l` = 7035k（= 7035g + SSH） + ` bluetooth=1`，args 1009 B；payload sha `5d62b594…`，vendor_boot sha `592db856…`。
- `7035m` = 7035l + ShengAudio HAL（addon 43 项，trustcache 451604 B，seg3 13）+ ` uke-sensors=0`，args 1023 B；payload `649b5731…`，vendor_boot `dc6f8e43…`。
- `7035n` = 7035m 仅把 `touch-hid=1` → `touch-hid=2`；payload `f1064ca5…`，vendor_boot `685d102b…`。
- 各候选报告在 `../manifests/`。

脚本依赖（旧主机）：
- Python 3.13 + `pyfatfs`（脚本把 site-packages 绝对路径插入 `sys.path`）；
- `D:\uke-dump\stock\vendor_boot_a.img`（stock vendor_boot 备份，`make_vendor_boot.py` 用它重建 vendor_boot）；
- `tools/ssh/uke_ed25519.pub`（`make_7035k_ssh.py` 读取）；
- `t6-yunbim/extracted/driver/ShengAudio.driver`（`make_7035m_audio.py` 的 `ART` 路径；可改用 `audio-hal/prebuilt/` 下的驱动）；
- PowerShell 7 + fastboot（刷机）、macOS + Xcode（重建/重签 HAL）。

`make_7035k_ssh.py` 中 `ROOT / 'tools' / 'ssh' / 'uke_ed25519.pub'` 指的是仓库根的 `tools/ssh`，不是 `bringup/tools/ssh`；新主机需把公钥放到对应位置或改脚本路径。所有 `make_*` 脚本只写新候选文件，不刷机、不重启。

## 常用远程命令（在平板可达时）

```sh
# 旧主机（公钥）
ssh -i D:\mipad\tools\ssh\uke_ed25519 -o IdentitiesOnly=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL uke@192.168.0.76

# 上传并运行检查（把 verify-device.sh 放上去）
scp -i <key> remote-ops/verify-device.sh uke@192.168.0.76:/tmp/
ssh -i <key> uke@192.168.0.76 'echo uke1234 | sudo -S -p "" bash /tmp/verify-device.sh'
```

- 找不到设备：先确认同一 Wi-Fi/局域网，再 `python scan22b.py`（扫描 192.168.0.1–254 的 22 端口，输出 SSH banner）；`.76` 只是 DHCP 当时地址。
- **不要**用 `networksetup -setairportnetwork` 重连 Wi-Fi：实测会卡住并断开 Wi-Fi/SSH。
- 重启：`echo uke1234 | sudo -S -p '' /sbin/shutdown -r now`（用脚本上传执行，避免 PowerShell/zsh 引号问题）。
