# uke 7035m — 音频 HAL + ADSP 修复候选（未刷机）

生成于 2026-12-31 18:3x CST（t6-spine）。**尚未刷入、尚未重启验证。**

## 1. 这次修什么

1. **CoreAudio 零设备**：7035l 的 root/addon 没有任何 `ShengAudio.driver`。内核 `ShengAudio` IOKit 服务在 37.47 s 已发布
   （`UKE AUDIO: fs19xx found=4` → `TDM graphs opened` → `ShengAudio service published`），但
   `/Library/Audio/Plug-Ins/HAL` 只有 stock `ParrotAudioPlugin.driver`，`ShengAudioUserClient` 打开数 0，
   `Core-Audio-Driver-Service.helper` 不存在，`system_profiler SPAudioDataType` 输出空。
2. **ADSP 在 ~278 s 必崩**：`UkeSensorRpc` 等不到 `/private/var/root/uke-sensors.pack`（240 s 超时）→ 空 pack →
   sensors PD 的 `sns_registry_sensor.c:27` 崩溃 → 整颗 ADSP 下线。之后 `UkeSsrStatus open=0 miss=2`、
   `UkeSsrTrace "channel went away"`、`BatteryDataStale=Yes`，电池遥测/充电限制全部冻结，音频服务也会随之失效。
   当前 7035l 实机（uptime 30 min）已确认处于此状态：`pmset` 显示 AC 17% charging 1:02，但 `CurrentCapacity=17`、
   `Amperage=7133` 是最后快照。

## 2. 7035m 相对 7035l 的改动（仅 3 个 payload 文件）

| 文件 | 7035l | 7035m |
|---|---|---|
| `EFI/UniXNU/Payloads/kernel.macho.gpuaddon` | 40 项 | **43 项**：新增 `Library/Audio/Plug-Ins/HAL/ShengAudio.driver/{Contents/Info.plist(1108,0644), Contents/MacOS/ShengAudio(53552,0755), Contents/_CodeSignature/CodeResources(2200,0644)}` |
| `EFI/UniXNU/Payloads/kernel.macho.trustcache` | 451580 B；seg3 12 项 | **451604 B**；seg3 13 项；插入 `c2f5570d31cdc715ee90f82a49e55a34e03365c8` + flags `02000000`（按升序，位于 seg3 第 10/13 项）；seg0-2 与 offsets 不变 |
| `EFI/UniXNU/unixnu.toml` | args 1009 chars | args **1023 chars** = 1009 + `" uke-sensors=0"`（DarwinBoot `CommandLine[1024]` 硬限 1023；**已到上限，不能再加参数**） |

其它 payload 文件（kernel、ADT、vroot、scratch-data.img 等）与 7035l 逐字节相同。`boot_a` 不动（仍是 r16 UEFI + AVB props）；
`vendor_boot` 头部、DTB、bootconfig、vbmeta 与 7035l 相同，只是 ramdisk 换成新 payload。所有既有 addon 项（GPU V2、Wi-Fi
supplicant、SSH、autologin 等）原样保留。

### ShengAudio.driver 的来源与校验

- 来源：`yunbim/UniXNU-uke-macos` v0.1.0（2026-12-25）release 的 `vendor_boot_uke.img`。TianoCompress 解出 192 MiB
  payload 后，其 gpuaddon 43 项中的 7-9 项即本 driver；该 release README 标注 Audio ✅ "Stereo playback through four
  speakers and recording through the built-in microphone"（`hardware_retested_after_cleanup=false`，但仍是目前唯一免编译的
  成品件）。yunbim 的 `patches/UniXNU-uke.patch` 在 board.toml 增加了
  `audio_tool="scripts/build-sheng-audio-hal.py"` / `audio_target="arm64e-apple-macos27.0"`。
- 可执行文件：Mach-O arm64e（cputype 0x100000c / cpusub 0x80000002），ad-hoc 签名（flags 0x2），CodeDirectory
  **pageSize=4096**，标识 `org.unixnu.sheng.audio`，CDHash **`c2f5570d31cdc715ee90f82a49e55a34e03365c8`**。
  Bundle Info.plist：`CFBundleSupportedPlatforms=[MacOSX]`、`LSMinimumSystemVersion=27.0`。
- ABI：driver 来自 `Allenwdk/UniXNU-uke@84197ad` 的 `hal/ShengAudioPlugIn.c`（含 `TARGET_OS_OSX` 分支，macOS 传输类型
  BuiltIn、setHostClock 在 macOS 空操作）；其 `package/ShengAudioAbi.h` 与当前 `UniXNU-uke-macOS` 的 ABI v1 头
  **逐字节相同**。当前 7035l 已带 `timebase-hz=24000000`，正好匹配 driver 的 macOS 时钟处理。
- owner trust：7035l trustcache seg3 的 12 项恰好覆盖 12 个 addon Mach-O（GPU V1/V2、libvulkan、Shader Cache ×3、
  apfs_boot_util、BlueTool、bluetoothd、QcaBTType0、unixnu-absentd、wpa_supplicant）；音频 CDHash 原本缺失、现已加入。
- 同目录另存 `ShengAudio.driver/`（从 yunbim payload 原样解出）与 `candidate-7035m-report.json`。

## 3. 产物与校验和

- `D:\mipad\build\images-clean\payload-clean-addon-7035m.img`（83,886,080 B）
  sha256 `649b5731fbcad953804488f91415f45ddf4d0e7d1bed4985dbae0720b5522ff4`
- `D:\mipad\build\images-clean\vendor_boot-clean-addon-7035m.img`（100,663,296 B）
  sha256 `dc6f8e43f5f6ab41b14e792a31aa9d44ba6614676eef3d2a65b660cec4b52a56`
- `D:\mipad\build\images-clean\candidate-7035m-report.json`
- 构建脚本 `D:\mipad\tools\make_7035m_audio.py`（副本在本目录；只写新候选文件，不刷机）
- 刷机脚本 `D:\mipad\tools\flash-7035m-audio.ps1`（只刷 vendor_boot_a，先校验 sha/电量）

已做的独立校验：
- payload 内 `kernel.macho.gpuaddon` 前 40 项与 7035l 完全一致，新增 3 项、共 43 项；音频 CDHash 重算一致。
- trustcache 4 段全部升序、长度 `24+entries*24`、唯一；seg0-2 字节不变，seg3 12→13 项、+24 B；7035m 音频 hash 计数 1。
- args 重解析为 1023 字符，末尾 `" uke-sensors=0"`；`unixnu.toml` 其余不变。
- vendor_boot：magic/version/page 正确；ramdisk sha256 == payload sha256；ramdisk 之后（DTB/table/bootconfig/vbmeta 区）与 7035l 逐字节相同。
- **未验证**：未实机启动 7035m；HAL 的 4K code page 签名在 16K 系统上是否被接受、3 个 `Library/Audio/...` 项是否被
  内核 addon 写出、helper 是否通过 sandbox grant 打开 `ShengAudio`、ADSP 在关掉 sensors 后是否稳定 >5 min，均待实机。

## 4. 刷入（需重启；boot_a 不动）

在设备进入 fastboot 后，管理员 PowerShell：

```powershell
# 推荐用脚本（带 sha/电量检查，只刷 vendor_boot_a）
pwsh -NoProfile -File D:\mipad\tools\flash-7035m-audio.ps1

# 或手动：
$fb='C:\Users\kings\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'
& $fb devices
& $fb flash vendor_boot_a D:\mipad\build\images-clean\vendor_boot-clean-addon-7035m.img
& $fb set_active a
& $fb reboot
```

进入 fastboot：平板关机或强制复位后，按住 音量下 + 电源（约 10 s）；或从 macOS 侧无法直接进入时由用户按键。
回滚：把 `vendor_boot-clean-addon-7035l.img` 刷回 `vendor_boot_a`（boot_a 不变）。

## 5. 启动后的验收命令（SSH `uke@192.168.0.76`，key `D:\mipad\tools\ssh\uke_ed25519`）

```sh
# --- 音频 ---
ls -la /Library/Audio/Plug-Ins/HAL                 # 期望: ShengAudio.driver + ParrotAudioPlugin.driver
ps -axo pid,comm | grep -i 'Core-Audio-Driver-Service.helper'   # 期望: 存在
ioreg -l -w 0 | grep -i -A6 'ShengAudio' | head -30  # 期望: ShengAudio 节点 active，NativeSandboxGrantProcess 正确
system_profiler SPAudioDataType                    # 期望: 出现 ShengAudio / 输出+输入设备（不再是空）
log show --last 3m --style compact --predicate 'eventMessage CONTAINS "ShengAudio" OR process == "coreaudiod"' | tail -n 30
# 试音（先小音量；若失败看 dmesg）：
say "uke audio test"
afplay /System/Library/Sounds/Ping.aiff
dmesg | grep -E 'UKE AUDIO|UKE MIC|UKE ADSP|UKE SSR|UKE BATTERY' | tail -n 20
# 音频设备/用户态计数器（ioreg 打开数可选）：
ioreg -l -w 0 -c ShengAudio -r | head -40

# --- ADSP / 电池（P0 修复验证） ---
ioreg -l -w 0 | grep -E 'UkeSsrStatus|UkeSsrTrace|BatteryDataStale'   # 期望: 前两项不存在；BatteryDataStale 不存在
pmset -g batt                                       # 期望: 百分比与剩余时间开始变化
sysctl kern.unixnu_charge_limit                     # 期望: 80（LaunchDaemon 已设；见下）
ioreg -r -c IOPMPowerSource -l -w 0 | grep -E 'CurrentCapacity|IsCharging|Amperage|BatteryDataStale|CycleCount|MaximumCapacityPercent|StateOfHealth|DesignCapacity|AppleRawMaxCapacity|Temperature'
log show --last 5m --style compact --predicate 'eventMessage CONTAINS "UKE BATTERY" OR eventMessage CONTAINS "UKE SSR"' | tail -n 20
```

预期日志（与 7035k 对照）：无 `UKE SSR: [sensors] rpc no file pack`、无 `UKE ADSP: failed stage=11 error=-5`；
`UKE BATTERY: refresh=` 在 300 s 后仍递增；`UKE AUDIO: ShengAudio service published` 之后 `ShengAudioUserClient` 有 open。

### 失败时看什么

| 现象 | 先查 |
|---|---|
| `system_profiler` 仍空、`ls /Library/.../HAL` 无 ShengAudio.driver | addon 是否写出 `Library/Audio`：`log show ... CONTAINS "GPU addon"`；`dmesg` 的 `owner Data: GPU addon 43 files`；若未写出可把本目录 `ShengAudio.driver` 用 `sudo cp -R` 到 `/Library/Audio/Plug-Ins/HAL/` 再 `sudo killall coreaudiod`（但无 trustcache 时可能被 AMFI 拒） |
| helper 不在或反复崩溃 | `dmesg | grep -i -E 'ShengAudio|Core-Audio|AMFI|Code Signature|Killed'`；`log show ... CONTAINS "AMFI"`。若是 Code Signature Invalid / Killed:9 → 4K page 签名或 CDHash 问题，需用 16K 重签或确认 trustcache；若是 sandbox deny → helper 名与 `NativeSandboxGrantProcess` 匹配问题 |
| 有设备但 `say` 无声/挂起 | `dmesg | grep -E 'UKE AUDIO|UKE MIC|UKE ADSP'`；确认 ADSP 未崩（`UkeSsrStatus` 无）；确认 `timebase-hz=24000000` 仍生效；不要同时跑多个 `say`/`afplay`（t4 曾因 coreaudiod 无 HAL 时挂起导致负载虚高） |
| 304s 后仍看到 `UKE ADSP: failed stage=11` | `uke-sensors=0` 未生效（检查 args 是否含它、ADSP 是否仍起了 SSR）；不要加回 sensors 参数 |

## 6. 电池管理（已通过 SSH 热装 LaunchDaemon，重启后继续生效）

已安装（数据卷持久）：
- `/Library/LaunchDaemons/com.uke.charge-limit.plist`（`RunAtLoad` + `StartInterval=60`）
- `/Library/Application Support/UniXNU/charge-limit.sh`、`charge-limit`（当前值 **80**，`kern.unixnu_charge_limit` 已变为 80）
- 日志 `/private/var/log/uke-charge-limit.log`

语义（`ShengBattmgr.c:157-170`、`ShengBattery.cpp:1118-1130`）：`0`=关闭限制；`60..100`=SOC 达到该值后停充并保持 VBUS 旁路供电
（2% 回差）；默认 100=充满后停涓流/旁路。当前设为 80，考虑 17% 低电量：**先用墙充 PD 27W/33W 充到 80%**，不要用电脑 USB SDP。
修改：`sudo sh -c 'echo 100 > "/Library/Application Support/UniXNU/charge-limit"'`（下一次 60s tick 生效；`0` 恢复不限）。
`BatteryDataStale` 清掉之前，`pmset`/`ShengBattery` 的百分比/电流都是旧快照，不能作为充电依据；ADSP 存活后
`ShengBattery` 已发布 `CycleCount`、`StateOfHealth`、`MaximumCapacityPercent`、`DesignCapacity`、`AppleRawMaxCapacity`、
`Temperature` 等，健康/循环无需额外 daemon（菜单栏/系统设置电池项直接读 `IOPMPowerSource`）。Low Power Mode 桥接
（`unixnu-power-bridge` / `kern.unixnu_power_mode`）在当前内核不存在，不在本候选内。

## 7. 仍待决定

- 是否现在就刷 7035m（会重启平板，约 2-4 分钟）；不刷则音频与 ADSP/电池遥测仍按现状冻结。
- 若希望保留传感器（自动旋转/ALS），后续需要构建 `uke-sensors.pack` 放 `/private/var/root/uke-sensors.pack`；
  当前 `uke-rotationsync` 未装、ALS 未适配，`uke-sensors=0` 无实际功能损失。
- 进一步把 `audio_tool`/`audio_target` 与 `hal/` 源补回 repo、用 16K 重新构建 HAL，走主线 OTA（本候选是免编译快路径）。
