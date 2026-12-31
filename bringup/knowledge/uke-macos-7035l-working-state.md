# 小米平板 7 (uke) macOS 27.3 — 7035l 工作状态与 7035m/n 待验证（2026-12-31）

## 1. 当前基线 7035l（已刷，设备低电离线前）

- `boot_a` = r16 UEFI `boot-props-avb-16k-r16.img`（sha256 `b22ebef9…`；含 AVB footer + stock props）。
- `vendor_boot_a` = `vendor_boot-clean-addon-7035l.img`（sha256 `592db85678211d52e7a8f076e73ab55cbcd6914a883533246b2a15b0b553d09c`）；payload `5d62b594…`；args 1009 B：`... use_contiguous_hint=0 gpu-bundle-system=0 exec-log=1 bluetooth=1`。
- 硬件：SM7675，8GB+128GB，MAC `a6:28:40:16:88:a2`；IP 曾为 `192.168.0.76`（DHCP）；设备时钟 PST。
- 已验证：自动登录桌面、Dock/Finder、Safari（AppCryptex 链接修复）、Wi-Fi `iHangZhou`（Private MAC Off）、SSH 公钥 `uke@192.168.0.76`（密码 `uke1234` 可用 sudo；密码 SSH 未验证）、蓝牙 Controller On（FW v30619 c0，未配对测试）、墙充 33W。
- 未解决：无声音（缺 ShengAudio HAL + ADSP ~278 s 死）；电池遥测 ADSP 死后冻结（ChargeLimitPct 旧值/`BatteryDataStale=Yes`）；点击高亮跟手但动作约 1 秒、长按无效；摄像头不支持；重启后 Wi-Fi 自动加入不稳定；GUI 密码框不可靠（缺 SEP/ACM，`ACMContextCreateWithFlags rc=-5`）；SecureToken 仅标签未生效；root 用户态 stock 12-25（`/` 96% 满、无 python3/unixnu 组件）。

## 2. 候选（构建完成，尚未实机验证）

- **7035m**（音频 + ADSP 修复）：7035l + ShengAudio HAL v1（yunbim v0.1.0 预编译，CDHash `c2f5570d31cdc715ee90f82a49e55a34e03365c8`，addon 40→43，trustcache 451604 B seg3 13）+ args `uke-sensors=0`（1023 B 上限）。payload `649b5731…`，vendor_boot `dc6f8e43…`。
- **7035n**（下一步优先刷）：7035m 仅把 `touch-hid=1`→`touch-hid=2`（绝对鼠标模式）。payload `f1064ca5…`，vendor_boot `685d102b…`；args 仍 1023 B。
- 回滚：7035l（稳定）/7035m（保留音频但 digitizer 触摸）/7035k（无 bluetooth=1）。

## 3. 已确认根因/修复

- GPU：`gpu-bundle-system=1` 走 union 缺 bindfs devvp → rootless 拒插件；改 `gpu-bundle-system=0` 后直写 `/Library/GPUBundles`，`UKE GPU4: K0`、WindowServer 正常、AMFI core dump 0。
- 自动登录：离线账号缺 last-login stamps + `autoLoginUserScreenLocked=false` 缺失 → UAU/MiniBuddy 判新用户/Installer Progress 卡幕；addon `org.unixnu.autologin-unlocked` + `dismiss-installer-progress` 脚本修复（删 MiniBuddyLaunch*、写四戳、清 panic、禁睡）。
- Wi-Fi：addon 加 `unixnu-wpa_supplicant`（CDHash `54313832…`）+ `wpa_supplicant.conf` + launchd；AP 曾因 Private MAC 拒认证，关 Private MAC + 忘记后重连可用。**keychain 假设已推翻**：SSH 里 `security show-keychain-info` 报 “User interaction is not allowed” 不能证明 GUI keychain 锁；连接 Wi-Fi 不弹 keychain。**不要**用 `networksetup -setairportnetwork`（卡死断网）；不要装 keychain 解锁/重启 airportd 守护。长期：合入上游 main Auto-Join event 55。
- SSH：addon 加 `org.unixnu.remote-access` + `enable-ssh.sh` + `authorized_keys`（公钥 `AAAAC3NzaC1lZDI1NTE5AAAAIHg8ix8HS4KsT203RrHLJpj0R/rXTnMYVAg6Ls2yNi3j`，指纹 `SHA256:xCkRAMUnxElpypIm789zUR5aOompwYKy/upIa6zk+EE`）；私钥不在公开仓库。
- Safari：AppCryptex 实际挂 `/Volumes/AppCryptex`，但 `/System/Cryptexes/App` 指向空 preboot；Data `/Applications/Safari.app` 改为符号链接 → `/Volumes/AppCryptex/System/Applications/Safari.app`；Dock 刷新后可用。重刷 seed 会丢。
- 音频根因两条：① 缺 ABI v1 ShengAudio HAL（sheng main 是 v2，`loaded, not connected`）；② 缺 `/private/var/root/uke-sensors.pack` → UkeSensorRpc 等 240 s → sensors PD 崩 → ADSP ~278 s `failed stage=11 error=-5`，音频与电池遥测一起冻结。7035m/n 用 HAL v1 + `uke-sensors=0` 修复；HAL 为 4K 页签名，16K 系统上可能被 AMFI 拒，需 16K 重签并更新 CDHash/trustcache。
- 电池：内核/IOPMPowerSource 已有 SoH 100、CycleCount 25、8850 mAh、33–34W 适配器；`kern.unixnu_charge_limit` 0=关、60–100 上限、100=满电停微充、2% 回差。内核 bug：ADSP 重连 `sheng_battmgr_init()` 清 0 后未重下 limit。Data 已装 `org.unixnu.charge-limit`（配置文件 `/Library/Preferences/org.unixnu.charge-limit.plist`，LimitPct=80；脚本 `/usr/local/sbin/uke-charge-limit.sh`；日志 `/Users/Shared/uke-charge-limit.log`；每 120 s 重写）；待 7035n 重启验证。尚无上限/健康图形 UI。
- 触摸 1 秒延迟：用户澄清不是帧率/Safari 网页慢；高亮跟手、动作 ~1 s、只能短按不能长按；31 min load 1.43、GPU 500 MHz busy 0%、无热降频；45 s 点击抓取 0 条 WindowServer fence/timeout；日志有大量 `WindowServer: hid_event_callback: Invalid event type: 11`（11 = `kIOHIDEventTypeDigitizer`）。`NativeHidInput.cpp` 注释：macOS 模式是 `touch-hid=2`（Generic Desktop Absolute Pointer，WindowServer 原生跟踪），`touch-hid=1` 发 Digitizer 会被忽略。7035n 改为 `touch-hid=2` 验证。副作用：可能失去多指手势；双指=右键、三指=输入 `unixnu`+回车。
- 摄像头：上游无 uke 摄像头/CSI/ISP/macOS 驱动；硬件 OV13B10 13MP + OV08D10 8MP；明确不支持，短期仅 USB-C UVC 可试，数周–数月驱动工程。

## 4. 下一步（设备已因“缺电了”离线，先墙充）

1. 原装/33W 墙充关机或息屏充 ≥20–30 分钟（电脑 USB 仅 2 W）。
2. fastboot 刷 7035n（`vendor_boot_a` only），启动约 3.5–5 分钟；Wi-Fi 不自动连则在控制中心手动连 `iHangZhou`（Private MAC Off）。
3. 验收：
   - 音频：`system_profiler SPAudioDataType` 出现设备；`ioreg -c ShengAudioUserClient -r` 非空；`say`/`afplay` 且用户实际听声；AMFI 拒则 16K 重签 HAL。
   - ADSP/电池：启动 >304 s 后 `dmesg | grep 'UKE ADSP'` 无 `failed stage=11`；`BatteryDataStale` 消失、`pmset` 动态更新；`sysctl kern.unixnu_charge_limit`=80、`ioreg -rc ShengBattery | grep -E 'ChargeLimitPct|SmartChgRaw'`、限流日志 `applied limit=80 ... stale=0`。
   - 触摸：Settings 开关动作是否即时、长按是否可用、`Invalid event type` 是否消失/减少；触摸是否仍可点；SSH/Wi-Fi/BT 是否仍正常。失败回滚 7035m（保留音频）或 7035l。
4. 成功后更新基线、worklog、Board、knowledge；失败按 HANDOFF §6.4 排查触摸/音频分支。

## 5. 注意

- **不要** `oem lock`；不要在低电 fastboot 里久留（0.3 A/1.5 W 越充越掉）；`readback-clear-1231.ps1` 结束会恢复旧 vendor_boot，必须重刷目标镜像。
- args 已 1023 B 上限，再加参数需删减（如 `-v -uketextconsole`）。
- root 用户态为 stock 12-25，`/` 96% 满；修复放 Data/addon；管理员操作走 SSH+sudo，不要依赖 GUI 密码框。
- 仓库公开：已包含旧密码 `uke1234` 与局域网 IP；SSH 私钥、`data.dbr` seed、`userdata-root.img` 不上传。交接后改密换密钥。
- 完整材料：`docs/HANDOFF-2026-12-31.md`、`bringup/`、Release `bringup-2026-12-31`、`docs/WORKLOG-2026-12-25.md`。

来源: D:\mipad\docs\HANDOFF-2026-12-31.md（本仓库）+ docs/WORKLOG-2026-12-25.md 12-31 段；.pi-board fields `uke-productivity-audio-camera-battery-perf` 的 t1/t2/t4 报告；Board topics `uke-productivity-audio-camera-battery-perf`、`uke-wifi-bt-userland`、`uke-autologin-progress-stuck`、`uke-macos-gpu-loader`、`uke-16k-first-boot-r16-loader`、`flux-1798449249942`。

---

来源: docs/HANDOFF-2026-12-31.md; docs/WORKLOG-2026-12-25.md; .pi-board fields/uke-productivity-audio-camera-battery-perf; Board topics (6)


## ⚠️ CONFLICT (2026-12-31T11:56:06.197Z)

**New evidence contradicts this entry.**

2026-12-31 20:00 复盘更正（优先于上文“7035n 是下一步”）：我们当前跑的是混合栈，不是上游完整发布。证据：本 fork `origin/main`（f1c1674，12-30 01:36）相对共同祖先 fddd1c1（12-29）已有 43 个提交未合入（HEAD 另有本地线）；作者设备仓 TongHuaQWQ/UniXNU-uke-macOS 本地最新为 087311a（12-31 01:32，含 required_userland 耦合/OTA 文档）。未合入提交中直接对应我们的坑：a88438c/f1c1674（26C5035r Wi-Fi auto-join/scan cache）、07f85df（NT36532 触摸 wake/stall、电池通道重连/0x37 bypass、长睡 Wi-Fi 恢复）、1dae483（充电上限默认 100）、9c32d8f/253a8db/2a2b3ad（AppleAuthStore/process aliases）；3220993 移除实验性 camera sysfs（摄像头确未支持）。

我们实际用：r16 UEFI（williammeow0）+ zz324 package-clean run 52686946300 的 clean 12-30 内核 + 旧 GPU addon + 自建 87GiB seed（f446d4d1）+ 手工 addon；root 是 12-25 stock，未安装 userland-components（sep-sync、rotation、apple-auth-store、Updater 等）；seed 没有本机 Android 传感器 pack（上游 package/SensorsPack.h：pack 应在 RAM Data seed 中，内核从 /private/var/root/uke-sensors.pack 读取）。因此：ADSP ~278 s 死 → 音频/电池遥测冻结；GUI 密码失败是未启用 acm=3 sep=3/未装 uke-sep-tool+com.uke.sep-sync（上游明确 fail-closed）；Wi-Fi 重启自动加入缺 a88438c/f1c1674；电池重连限流缺 07f85df；触摸 1 秒延迟不应先归因 touch-hid=1：上游默认仍 touch-hid=1 且有 07f85df，7035n 的 touch-hid=2 假设很可能错。

仍属上游缺口的：ShengAudio HAL 不在 device repo/userland-components.json（音频内核验证 ≠ 用户态开箱即用）；摄像头（3220993 已移除实验性支持）；完整电池管理 UI；完整 Apple ID/iCloud（AppleAuthStore 可选，MinimalAppleSEP 不含 FairPlay/BAA/ADP）。

修正行动：保留 7035l 回退；暂不把刷 7035n 当首要下一步；优先从上游最新主线（UniXNU-uke-macOS 087311a 或更新 main）用 build-kernel-linux.yml/Updater 重建 kernel+payload+boot，按 8+128 的 seed 流程（data_gib=80、含传感器 pack、unique-chip-id 0x296d02a0）生成 Data，安装 userland-components、启用 acm=3 sep=3 并装 sep-sync，用上游当前参数；设备充电后再刷验证。详见 docs/HANDOFF-2026-12-31.md 顶部更正与 WORKLOG 12-31 20:00。

来源: docs/HANDOFF-2026-12-31.md (2026-12-31 20:00 correction); git rev-list origin/main; local UniXNU-uke-macOS 087311a; origin/main SensorsPack.h/README/AGENTS.md; userland-components.json
