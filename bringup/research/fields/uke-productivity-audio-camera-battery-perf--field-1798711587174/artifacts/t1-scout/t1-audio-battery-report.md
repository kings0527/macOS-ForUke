# t1-scout 报告：uke (SM7675, 8+128) macOS 27.3 音频 + 电池（含 7035l 实测）

> 只读调查；未改动设备/文件/刷机。所有 live 命令经 `ssh -i D:\mipad\tools\ssh\uke_ed25519 uke@192.168.0.76`。
> 调查时间 2026-12-31 18:06–18:30 CST（设备时钟 PST，02:0x–02:2x）；uptime 20–25 min，当前镜像 7035l。

## TL;DR

| 优先级 | 结论 | 证据 |
|---|---|---|
| P0 | **音频无声的第一根因：CoreAudio HAL 插件的 `ShengAudio.driver` 根本没安装**。内核 `ShengAudio` IOKit 服务已发布，但没有任何用户态进程打开它 → CoreAudio 零设备（不是静音/音量/默认设备问题）。 | `system_profiler SPAudioDataType` → `Devices:` 空；`/Library/Audio/Plug-Ins/HAL` 只有 `ParrotAudioPlugin.driver`；`/System/Library/Audio/Plug-Ins/HAL` 11 个 stock；`ioreg -c ShengAudio -r` active 但 `ShengAudioUserClient`=0；7035l addon 解包 40 项无 audio；`board.toml` 无 `audio_tool/audio_target`。 |
| P0 | **音频/电池的第二根因：ADSP 开机约 278 s 后必崩**（缺 `/private/var/root/uke-sensors.pack` → 240 s 超时后空 pack → sensors PD `sns_registry_sensor.c:27` 崩 → 所有 GLINK down，`UKE ADSP: failed stage=11 error=-5`）。**不先修这个，HAL 装上也只能响约 4.6 分钟**，且电池遥测/充电限制冻结。 | 7035k ukelog：36.2 s ADSP ready / 37.5 s ShengAudio published / 278.36 s `UKE SSR [sensors] rpc no file pack` / 278.46 s `failed stage=11 error=-5`；live 7035l `UkeSsrTrace="channel went away"`、`BatteryDataStale=Yes`、`ErrorCondition=CommunicationError`。t5-scout 定位 `UkeSensorRpc.cpp` + `SensorsRpc.c:1170-1231` + `SSR_PACK_WAIT_MS=240000`。 |
| P0 | 最小修传感器崩溃：boot args 加 `uke-sensors=0`（1009→1022 B，≤1023）或做 SSCPACK1 sensor pack；代价是 SSR 传感器停用（t5 报告 §1B）。 | `UkeSensorRpc.cpp:270`：`uke-sensors=0` → return，不注册 fastrpcglink / SSR；t5 实测当前 `UkeSsrStatus att=1 calls=5 open=0 miss=2`。 |
| P0 | 音频最小修复：从 **`Allenwdk/UniXNU-uke@84197ad`** 取 v1 HAL（`hal/ShengAudioPlugIn.c` + `hal/Info.plist` + `scripts/build-sheng-audio-hal.py`），macOS 目标编译 `ShengAudio.driver`，放 `/Library/Audio/Plug-Ins/HAL/`，**CDHash 进 owner trustcache**（或按 upstream `audio_tool/audio_target` 走 addon+trust 自动登记）。**不要用 `UniXNU/UniXNU-sheng` main（ABI v2，版本检查直接拒）**。 | ABI `ShengAudioAbi.h` 与 fork `package/` 逐字节相同（SHA-256 `9EF36987…`）；`ShengAudioService.cpp` 与 fork 逐字节相同（`FCE94A68…`）；upstream PR #7（merged，uke iPadOS）即该 HAL；fork 的 clean kernel 无 audio-addon mount（t5）。 |
| P1 | 电池显示/健康**已经原生工作**：`system_profiler SPPowerDataType` 有 17%/Charging/34W MI FC2.0、Cycle Count 25、Condition Normal、Maximum Capacity 100%。**缺的只有**：充电上限的持久化/UI + ADSP 恢复后的重放；Updater/userland-components 均无 battery 组件。 | live `SPPowerDataType`；`UniXNU-Updater` tree 无 battery/charge 代码；`userland-components.json` 无 battery；`ota-catalog` 无 battery。 |
| P1 | **charge-limit 重连 bug（新发现）**：`ShengBattery.cpp:846` 在 ADSP down（`!wasUp`）时也会 `exchange dirty→0`，更新被丢弃；`:823-831` generation 变化 `sheng_battmgr_init` 后没有重新 `set_charge_limit`（对比 `:810` channelLost 分支有）→ 实机 `kern.unixnu_charge_limit=100` 而 `ioreg ChargeLimitPct=0`。 | 源码行号 + live `sysctl=100` / `ioreg ChargeLimitPct=0` / `BatteryDataStale=Yes`。 |
| P1 | 充电上限语义（源码）：`0`=关闭限制（正常充）；`60..100`=上限百分比，达到后 `XM_PROP_NIGHT_CHARGING 0x37` 硬件停充转旁路，2% 回差；默认 100（满电停微充）；`kern.unixnu_charge_limit` 仅运行时、重启回 100。 | `UkeDpu9Sysctl.c:216-234`；`ShengBattmgr.c:157-167, 193-219`；`ShengBattery.cpp:73, 1044-1051`；README §3.4。 |
| P2 | 音频时基风险（未解决，需实测）：v1 HAL 在 `TARGET_OS_OSX` 下 `setHostClock()` 直接 `diag=-2` 返回，不调用内核 `ShengAudioSetHostClock`；CoreAudio 按 24 MHz 而本机 19.2 MHz，可能 25% IO 周期偏差/卡顿。fork 的 `ShengAudioService.cpp:26-68` 已实现 macOS 共享页写入；后续可让 HAL 在 macOS 调用 selector 4 验证（可能被代码签名 SIGKILL）。 | `hal/ShengAudioPlugIn.c` 76-85；`ShengAudioService.cpp:26-68`；`ShengAudioAbi.h:28`。 |

---

## 1. 音频根因 A：HAL 缺失（零设备）

### 1.1 live 证据（2026-12-31 18:20 PST，7035l，uptime 25 min）

```
$ system_profiler SPAudioDataType
Audio:
    Devices:                      # 空

$ ls -la /Library/Audio/Plug-Ins/HAL
ParrotAudioPlugin.driver          # 仅此一个；无 ShengAudio.driver
$ ls /System/Library/Audio/Plug-Ins/HAL
AirPlay.driver AppleAOPAudioPlugin.driver AppleAVBAudio.driver AppleAccessibilityAudio.driver
AppleTimeSyncAudioClock.driver AppleVirtIOSound.driver BTAudioHALPlugin.driver
ContinuityCaptureAudioPlugin.driver HearingAudioPlugin.driver MacAudio.driver usbaudiodxpc.driver

$ ioreg -c ShengAudio -r
+-o ShengAudio  <class ShengAudio, ... registered, matched, active, busy 0>
      "NativeSandboxGrantProcess" = "coreaudiod,com.apple.audio.Core-Audio-Driver-Service.helper"
      "IOUserClientClass" = "ShengAudioUserClient"
$ ioreg -c ShengAudioUserClient -r     # 空 → 打开次数 0
$ ps aux | grep Core-Audio-Driver-Service   # 无
```

- `coreaudiod` (pid 290) 在跑、CPU 0%；它从未加载 ShengAudio 插件。
- 7035l 的 `kernel.macho.gpuaddon`（从 `payload-clean-addon-7035l.img` 解包）**40 个条目，无任何 audio/HAL 条目**（完整列表见 `addon-7035l/`；含 GPU V2、BT、Wi-Fi、SSH/autologin、icon/shader cache 等）。
- fork `board.toml [payload.runtime]`（第 207–216 行）只有 `tool/target/build/data_gib/.../bluetooth_tool/bluetooth_target/enabled`，**无 `audio_tool`、`audio_target`、`audio_system_plugins`**；仓库无 `hal/` 目录。
- 内核侧没问题：`UKE AUDIO: fs19xx found=4 ...`、`ShengAudio service published, entering serve loop`，`ShengAudio` 节点 active；缺的是用户态 HAL。
- 注：README/AGENTS 的“四扬声器硬件实证”只能说明内核 TDM/amp/mic 初始化或 `audio-tone` 测试通过，**不能证明 CoreAudio 可用**；macOS 安装介质（7035l addon/seed/stock root）没有任何 audio 用户态。upstream 官方 uke 的 macOS override 也移除了 audio runtime；`userland-components.json`/OTA 无 audio 组件；fork 无 audio 相关 PR/issue。

### 1.2 缺失的 HAL 在哪（v1 ABI，唯一匹配）

- **`Allenwdk/UniXNU-uke` @ `84197ad`**（tree 里 875 文件）：
  - `hal/ShengAudioPlugIn.c` — 45,807 B，SHA-256 `7FA7DCFA975CF6237F94D800C43640CE03AD2C8EDF7182A11820A967A9FFFFC1`；含 `#if TARGET_OS_OSX`：macOS 传输类型 `kAudioDeviceTransportTypeBuiltIn`、`setHostClock` 早退。
  - `hal/Info.plist` — `CFBundleExecutable=ShengAudio`，`CFBundleIdentifier=org.unixnu.sheng.audio`，`CFBundlePackageType=BNDL`，`CFPlugInFactories 7A1C8B2E-... -> ShengAudio_Create`。
  - `scripts/build-sheng-audio-hal.py` — 支持 `OUTDIR [TARGET]`；`TARGET=arm64e-apple-macos27.0` 时生成 `ShengAudio.driver/Contents/{Info.plist,MacOS/ShengAudio}`、`CFBundleSupportedPlatforms=MacOSX`、删 `MinimumOSVersion`、写 `LSMinimumSystemVersion`，ad-hoc 签名并输出 `trust.json`（`{"cdhash": ...}`）。
  - 该 HAL 的设备：一个 "Speaker" 设备（输出 2ch / 输入 1ch，48 kHz，float32 packed），UID `ShengAudioDevice`；参考 `ShengAudioPlugIn.c:26-27, 219-230, 306-337`。
- ABI 对齐（逐字节）：
  - `Allenwdk@84197ad/package/ShengAudioAbi.h` == fork `package/ShengAudioAbi.h`（SHA-256 `9EF369877CFAE3D2255129F7FDF332448B71300A0FC840D6522EC83E09754B52`，`SHENG_AUDIO_VERSION 1`）。
  - `Allenwdk@84197ad/package/ShengAudioService.cpp` == fork `package/ShengAudioService.cpp`（SHA-256 `FCE94A68BE5C2552A7419F7F804D148FCC6C326689B4C2DF1B2BB1D367711AAA`）。
  - 故 HAL 与内核服务是同一 v1 对。`UniXNU/UniXNU-sheng` v1 tip `763a74ecee` 也兼容 ABI，但其 HAL **缺 macOS BuiltIn 分支**（只回 Thunderbolt），不如 84197ad 适合 macOS；sheng main 已是 v2（`SHENG_AUDIO_VERSION 2`，ABI 增至 7.5–8 KB），版本检查会 `loaded, service not connected`，**不可用**。
- 上游历史：`Allenwdk/UniXNU-uke` PR #7（merged 12-06）“4x FS19xx speaker playback ... ShengAudio HAL”、PR #9（mic，open）、PR #10（MiPPS，open）、PR #11（battery health pack，open）；fork 的 `ShengAudioService.cpp` 只在 `a6d2d67c5`（12-06 R16 Wave 1）引入，`UkeAudioProbe.cpp` 在 `66c89e55c`（12-06）加 mic/battery；之后无 audio HAL/用户态提交。**没有任何 upstream issue/PR/commit 为 macOS 27.3 提供 uke audio HAL。**
- 交付路径：clean kernel 没有 `audio-addon-mount` 补丁（无 `ngpu/audio`/`Plug-Ins/HAL` 字符串），所以不是 `/private/var/ngpu/audio` union mount；HAL 直接放 **Data 的 `/Library/Audio/Plug-Ins/HAL/ShengAudio.driver`**（`/Library` 在 Data，持久、可写；stock `ParrotAudioPlugin.driver` 已证明该目录被扫描）。addon 的 `Library/...` 文件会被写到 Data（7035l 的 `Library/LaunchDaemons/*` 即如此），所以放 addon `Library/Audio/Plug-Ins/HAL/ShengAudio.driver/...` 或刷后手动 cp 均可。
- 信任：`ShengAudio.driver` 的 Mach-O CDHash 必须在 **owner trustcache**（AMFI；hot-install 是否可绕过**未验证**——`cs-lazy=1` 是 16K 块校验懒加载，不是跳过 trust）。参考 `ShengAudioPlugIn.c` 加载失败会 `os_log_error("ShengAudio: loaded, service not connected")`。

### 1.3 可执行修复步骤（推荐 A：addon + trustcache；B：先热装验证）

**A. 构建 HAL（在 macOS + Xcode 26 上；Windows 主机不行）**
```sh
git clone https://github.com/Allenwdk/UniXNU-uke.git
cd UniXNU-uke && git checkout 84197ad85a0c9a952d012ae9fafd451cd2c437e1
# 需要 package/ShengAudioAbi.h 与 hal/、scripts/；脚本还会查 iphoneos SDK（xcrun --sdk iphoneos）
python3 scripts/build-sheng-audio-hal.py /tmp/audio-out arm64e-apple-macos27.0
# 产物：/tmp/audio-out/ShengAudio.driver/{Contents/Info.plist,Contents/MacOS/ShengAudio} + trust.json
codesign --verify --strict --verbose=4 /tmp/audio-out/ShengAudio.driver
cat /tmp/audio-out/trust.json            # cdhash
```
- 备注 1：脚本固定 `codesign --pagesize 4096`。t5 报告写“须 16K 签”；但 upstream 旧 uke 仓库（iPadOS 27，16K；PR #7 即该 HAL）与 sheng v1 的构建脚本都是 4096。**以实机 AMFI 为准**：若驱动加载被拒，重新 `codesign --force --sign - --pagesize 16384 --identifier org.unixnu.sheng.audio /tmp/audio-out/ShengAudio.driver`（先对 bundle 重签会改动 bundle 签名，需重新 `trust.json` 的 CDHash；建议先只签 `Contents/MacOS/ShengAudio` 再封 bundle），并用新 CDHash 进 trustcache。
- 备注 2：目标若因 runner 只有 macOS 26 SDK 而拒绝 `macos27.0`，可改用 `arm64e-apple-macos26.0`（bundle 仍运行于 27.3；LSMinimumSystemVersion=26.0）。
- 备注 3：`build-sheng-audio-hal.py` 用 `xcrun --sdk iphoneos --show-sdk-path` 只是为了定位头文件；没有 iPhoneOS SDK 的机器需改脚本用 macOS SDK（它复制 `AudioServerPlugIn.h`/`AudioHardwareBase.h`/`AudioHardware.h` 到临时 include）。

**B. 把 HAL 加入 7035l 的 addon + trustcache（保持本地定制的 40 项 addon）**
可复用 `D:\mipad\gh-repos\UniXNU-core\scripts\addon-add-dir.py` 与 `trust-append-module.py`（本机旧 core 已有），或按 `make_clean_addon_v2.py` 的流程改：
```sh
# 1) 加 addon 条目（bundle 目录 → 前缀 Library/Audio/Plug-Ins/HAL）
python3 scripts/addon-add-dir.py \
  ADDON_IN NEW_ADDON \
  Library/Audio/Plug-Ins/HAL /tmp/audio-out/ShengAudio.driver
# 2) trustcache 追加 CDHash（严格升序；trust-append-module.py 会处理）
python3 scripts/trust-append-module.py OLD_TRUSTCACHE NEW_TRUSTCACHE <cdhash>
# 3) 替换 payload-clean-addon-7035l.img 里的 kernel.macho.gpuaddon 与 kernel.macho.trustcache（PyFatFS；
#    注意新 addon 更大，7035l payload 剩余 35,392,512 B，足够）
# 4) python tools/make_vendor_boot.py D:\uke-dump\stock\vendor_boot_a.img NEW_PAYLOAD NEW_VENDOR_BOOT
# 5) fastboot flash vendor_boot_a NEW_VENDOR_BOOT ; fastboot reboot（需要时先读 slot/电量；见安全节）
```
- 走 upstream 标准路线也可以：`board.toml [payload.runtime]` 增 `audio_tool = "scripts/build-sheng-audio-hal.py"`、`audio_target = "arm64e-apple-macos27.0"`，并把 `hal/`、`scripts/build-sheng-audio-hal.py` 放进设备仓；core `scripts/build-boot-runtime.py:264-274` 会构建 HAL、以 `Library/Audio/Plug-Ins/HAL/ShengAudio.driver` 前缀加 addon；`addon_hashes()`（:127-158）会对 addon 里所有可执行文件算 CDHash 并 `trust-append-module.py` 追加（:409-432 或 :434-443）。但当前 7035l 是本地手工合包（addon 含 Wi-Fi/SSH/icon-cache 等，`board.toml` 未启用这些 runtime 工具），直接走 CI 会丢定制；建议手工合。
- 若 addon 的 `Library/...` 安装机制不确定：刷后手动 `sudo cp -R /private/var/ngpu/...` 或直接把 bundle 放 `/Library/Audio/Plug-Ins/HAL/`（Data）——但 trustcache 仍必须已经含 CDHash。
- **注意**：`kernel.macho.gpuaddon` 的替换需要同步更新 payload FAT 内文件；`trustcache` 条目必须与 addon 中 `Contents/MacOS/ShengAudio` 的实际 CDHash 一致；改完先 `codesign --verify --strict` 与检查 `src/` 的 addon 解析/`addon_hashes` 校验。
- 备选（更快、验证成本低）：只加 `uke-sensors=0` 后再做 HAL；不要只装 HAL 不修传感器（4.6 min 后必静音）。

**C. 首次生效**
```sh
# 重启后（或若热装：sudo mkdir -p /Library/Audio/Plug-Ins/HAL && sudo cp -R ...；sudo killall coreaudiod）
system_profiler SPAudioDataType
# 预期：Speaker（BuiltIn，Output 2ch，Input 1ch，48 kHz）；默认输出设备
log show --last 5m --style compact --predicate 'eventMessage CONTAINS "ShengAudio" OR process == "coreaudiod"' | tail -n 30
# 预期含 "ShengAudio: loaded, service connected"
ioreg -l -w0 | grep -A6 ShengAudioUserClient       # 应有打开实例；或 ioreg -c ShengAudioUserClient -r
say -a "Speaker" "hello" 2>&1 || say "hello"       # 或 afplay /System/Library/Sounds/Glass.aiff
osascript -e 'get volume settings'
```
- 无输出设备/无声时先看 `log show` 是否 `ShengAudio: loaded, service not connected`（ABI/版本/打开失败）或 AMFI `Code Signature Invalid`（trust/签名）；不是调音量能解决的。

**D. 不依赖 HAL 的扬声器硬件验证（可选诊断，需重刷/重启）**
- boot args 加 `audio-tone=1`（1009+13=1022 B ≤1023）：`UkeAudioProbe.cpp:978-991, 1010-1011` 在发布服务前播约 350 ms 正弦（`serve(350)`），随后 60 ms 静音、停止。**在开机前 4.6 min 内可听**；它只验证 FS19xx/TDM/DSP 路径，不验证 CoreAudio。`audio-tone` 与 `uke-sensors=0` 同时加会 1035 B 超限，需同时删 `bluetooth=1`（−12 B → 1023 B）。
- 若 boot tone 可闻而 HAL 装好后 `say` 无声 → 问题在 HAL/CoreAudio 时基或默认输出，而非功放/DSP。

---

## 2. 音频根因 B：ADSP 在 278 s 崩溃（关联 t5-scout）

（详细证据与 pack 方案见 `artifacts/t5-scout/CONTEXT-REPORT.md` §1B；此处只列与音频/电池的耦合。）

- `UKE SSR [sensors] rpc no file pack (the Data volume never came)` 是 **sensors SSR 的 pack 缺失**，不是控制器硬件故障：`UkeSensorRpc.cpp:30` `kPackPath=/private/var/root/uke-sensors.pack`；`opPackSize` 打开失败返回 `SsrPackNotYet`；`SensorsRpc.c:1170-1231` 等 `SSR_PACK_WAIT_MS=240000` 后 `empty_pack`；DSP 的 sensors PD 需要 `/vendor/etc/sensors/sns_reg_config` 与 `$ADSP_LIBRARY_PATH/oemconfig.so`，拿不到 → `sns_registry_sensor.c:27` 崩 → `UKE ADSP: failed stage=11 error=-5`；`IPCRTR/fastrpcglink-apps-dsp/PMIC_RTR_ADSP_APPS/adsp_apps` 全 `up=0`。
- 当前 7035l 是**本次启动**的日志，但 UKE 行时间戳显示 `2026-12-28 21:03–21:07`：开机时 RTC 未校时（约 Dec 28 21:03），NTP 后来把墙钟跳到 Dec 31 01:55；`ps` 里 coreaudiod "Dec 28 21:03"、elapsed 2d5h 是假象。**所以 `log show --last 20m` 抓不到本次启动的 UKE 行**（它们带旧时间戳）；用 `log show --predicate 'eventMessage CONTAINS "UKE "'` 全量、或读 ukelog 回读、或 `ioreg` 状态。
- live 7035l：`UkeSsrStatus = "st=1 err=0 att=1 calls=5 open=0 miss=2 ..."`、`UkeSsrTrace="channel went away: the session is over"`、`BatteryDataStale=Yes`、`ErrorCondition=CommunicationError`、`MaxErr=1` → ADSP 已死，17% 是冻结快照。
- **修复顺序**：
  1. 立即：args 加 `uke-sensors=0`（1009→1022 B；`UkeSensorRpc.cpp:270` 直接 return；SSR 传感器/方向等停用，`uke-rotationsync` 未装、ALS 未适配）。
  2. 或做 `SSCPACK1` sensor pack（builder 参考 `lenzhang/UniXNU-xiaomipad8pro` 的 `PianoSensors/tools/make-sensor-pack.py`；需要 uke Android `/vendor/etc/sensors` + `/mnt/vendor/persist/sensors` + `/sys/devices/soc0`；注意 pack 路径注释 `/private/var/ngpu/sensors/pack.bin` 与代码 `/private/var/root/uke-sensors.pack` 不一致，t5 说按 UkeSensorRpc 代码为准）。
  3. 修好后验证 > 6 min：`UKE ADSP: failed stage=11` 不再出现；`UKE BATTERY: refresh=` 计数持续 >300 s；`ioreg -c IOPMPowerSource -l | grep -E 'BatteryDataStale|CurrentCapacity|Amperage'` 无 stale、数值随墙充上升；`UkeSsrStatus` 无（`uke-sensors=0`）或 `open>0`（pack）。
- 不修此问题的后果：HAL 装上仅能响约 4.6 分钟；之后音频服务虽然还在，但 `adsp_apps` down、DSP feeder 无响应；电池遥测与充电限制全部冻结。

---

## 3. 音频时基风险（新发现；需实机确认，勿隐瞒）

- CoreAudio 假设 host clock = 24 MHz；本机 timer 19.2 MHz。v1 HAL 用 `ShengAudioControl.ticks_per_frame_q32` 生成时间戳，但 CoreAudio IO 线程节拍仍可能偏 25%（sheng 记录 i546：每 1024 帧周期 25–40 ms、skew 到 −13052 帧、stutter）。
- kernel 侧 `ShengAudioService.cpp:26-68` 实现 `ShengAudioSetHostClock`（selector 4，`ShengAudioAbi.h:28`）：校验调用者地址在 `0x180000000..0x400000000`（dyld shared cache），取 `pmap_find_pa` 物理页、用 `phystokv` 把 24 MHz 常量改成 19.2 MHz 位型；注释说是给 macOS CoreAudio 用。
- 但 84197ad 的 `hal/ShengAudioPlugIn.c` 在 `TARGET_OS_OSX` 下直接 `diag->host_clock_result = -2; return;`，**从不调用 selector 4**（原因：早期实现从用户态写代码签名页，导致 `Core-Audio-Driver-Service.helper` 被 SIGKILL Code Signature Invalid）。`UniXNU-sheng` v1 的 HAL 同样早退。
- 结论：按原样构建 HAL，**大概率能出现设备并出声，但可能有 25% 时基偏差/周期性卡顿或录音中断**；这属于未验证项。验证：`log show` 里 `ShengAudio` 的 diag/`host_clock_result`（ShengAudioDiag 结构，内核侧），或 `sample coreaudiod`/听感/`afinfo` 时间戳。后续方案（需实验）：让 HAL 在 macOS 也计算 `AudioGetHostClockFrequency` 常量地址并调用 `ShengAudioSetHostClock`（移除早退），让内核按新实现写共享页；如果 helper 被 SIGKILL，则退回不改时基，或考虑其它 macOS HAL 时基适配（参考 sheng main v2 的 macOS 处理，但需同时把 uke kernel ABI 升到 v2，工程量大）。**这是让音频“真正可用”的剩余关键不确定性，不能承诺装上 HAL 就完美。**

---

## 4. 电池：现状、缺口、最小方案

### 4.1 当前已经工作（无需额外 userland）

live `system_profiler SPPowerDataType`（18:20 PST）：
```
Model Information: Serial UKE-SM7675-8850, Manufacturer Xiaomi
Charge Information: State of Charge 17%, Charging Yes, Fully Charged No
Health Information: Cycle Count 25, Condition Normal, Maximum Capacity 100%
AC Charger: Connected Yes, ID 0xa575, Wattage 34 W, Name "34W MI FC2.0 Charger", Charging Yes
```
- `pmset -g batt`：AC Power，17% charging；`ShengBattery` 发布 `IOPMPowerSource` + `AppleSmartBatteryPack`（`BatteryHealth=Good`、`StateOfHealth=100`、`DesignCapacity/AppleRawMaxCapacity=8850`、`CycleCount=25`、`PermanentFailureStatus=0`、`Authentic=Yes`、`Temperature=4100`（41.0°C）、`AdapterDetails`：MI FC2.0 34W、`LiveWatts=34`、`PdVerified=Yes`、`FastChargeActive=Yes`）。
- 结论：**电量/充放电/健康/循环/菜单栏图标/系统设置“电池健康”所需的数据与发布机制都在 stock root 的 kernel `battery=1`+`adsp=2` 内**；不存在缺失的 battery daemon/plist。当前 17% 是 ADSP 死后的 stale 快照，真正修复是 §2 的 `uke-sensors=0`/sensor pack。

### 4.2 缺失/异常（精确到源码）

1. **无充电上限持久化/UI/daemon**：`kern.unixnu_charge_limit`（`UkeDpu9Sysctl.c:216-234`）是唯一入口；重启回默认 100；`README §3.4` 只有手工 sysctl；Updater 无 battery 代码；userland-components 无 battery 项。可选 UI 参考 `PianoStatus`（`lenzhang/UniXNU-xiaomipad8pro`，改 sysctl 名与 60–100 范围）。
2. **语义**（`ShengBattery.cpp:73, 1044-1051`；`ShengBattmgr.h/c`）：
   - `0`：关闭限制（正常充电，**不是停充**）；
   - `60..100`：上限；`SOC >= limit` 时置 `charge_limit_active=1`，走 `XM_PROP_NIGHT_CHARGING (0x37)` 硬件停充、VBUS 继续直供；`SOC <= limit-2` 恢复充电（2% 回差）；`100` 表示满电后停微充/旁路；默认 `100`；<60 非 0 被 sysctl 拒绝 `EINVAL`/内部 clamp 到 60（bootarg 路径 clamp）。
   - 启动参数 `charge-limit=` 也存在（`ShengBattery.cpp:1044`），但 7035l args 1009/1023，无法再加 ` charge-limit=80`（16 B → 1025 超限），除非删别的参数；不推荐。
3. **重连/掉线 bug（实机与源码一致）**：
   - `ShengBattery.cpp:846`：`if (__atomic_exchange_n(&gChargeLimitDirty, 0u, ...) && self->wasUp) { ... }` —— ADSP down（`wasUp=false`，当前正是）时写 sysctl：dirty 被清 0，但 limit 不应用，之后也不会重试 → **更新被静默丢弃**。
   - `:823-831`：ADSP 重连且 `generation != transportGeneration` 时 `sheng_battmgr_init(&self->bm)` 把 `charge_limit_pct` 清 0，之后没有像 `:808-810`（channelLost 分支）那样重新 `set_charge_limit(gChargeLimitPct)` → limit 丢失/显示 0。
   - live 证据：`sysctl kern.unixnu_charge_limit=100`，但 `ioreg -c ShengBattery -r` 的 `ChargeLimitPct = 0`；`BatteryDataStale=Yes`、`ErrorCondition=CommunicationError`。
   - 影响：`charge_limit_pct=0` 在 `ShengBattmgr.c` 里就是“限制关闭/正常充电”，所以一次 ADSP 重连/SSR 可能把已设的 80% 上限静默变回“不限充”；当前 ADSP 已死，任何 `sysctl -w` 都不生效。**daemon 应周期重放；根治需改内核两处。**

### 4.3 最小完整方案

**方案 1（不改内核，立即可用）root LaunchDaemon + 脚本 + 配置 plist**（文件已放同目录，可直接改用）：
- `/Library/Preferences/org.unixnu.charge-limit.plist` → `LimitPct`（0 或 60–100；示例 80）。
- `/Library/LaunchDaemons/org.unixnu.charge-limit.plist` → `RunAtLoad=true`、`StartInterval=120`，跑 `/bin/sh /usr/local/sbin/uke-charge-limit.sh`；日志 `/Users/Shared/uke-charge-limit.log`。
- `/usr/local/sbin/uke-charge-limit.sh`：读 LimitPct → 校验 0/60–100 → 等 `BatteryDataStale != Yes`（最多 90 s，ADSP 健康）→ `sysctl -w kern.unixnu_charge_limit=$LIMIT` → 写日志；每 120 s 重跑，覆盖 ADSP 重连后丢 limit 的情况。
- 安装（Data 持久；也要进 addon/seed，否则下次重刷会清掉——`/Library` 在 Data，重刷 vendor_boot 不擦 Data）：
  ```sh
  sudo install -d -m 755 /usr/local/sbin
  sudo install -m 755 uke-charge-limit.sh /usr/local/sbin/uke-charge-limit.sh
  sudo install -m 644 org.unixnu.charge-limit.plist /Library/LaunchDaemons/org.unixnu.charge-limit.plist
  sudo defaults write /Library/Preferences/org.unixnu.charge-limit LimitPct -int 80   # 先充到 >80 再设 80
  sudo launchctl bootout system/org.unixnu.charge-limit 2>/dev/null
  sudo launchctl bootstrap system /Library/LaunchDaemons/org.unixnu.charge-limit.plist
  sudo launchctl kickstart -k system/org.unixnu.charge-limit
  ```
- 验证：`sysctl -n kern.unixnu_charge_limit` → 80；`log show --predicate 'eventMessage CONTAINS "charge_limit updated"'` → `UKE BATTERY: charge_limit updated -> 80%`；`ioreg -c ShengBattery -r | grep -E 'ChargeLimitPct|BatteryDataStale|ChargeType'` → `ChargeLimitPct=80`、无 stale（ADSP 健康时）；`pmset -g batt` 跟随；到 80% 时 `smart=`/`lim=` 不涨、`ChargeType` 变化（日志 `UKE BATTERY: cycle=`）。

**方案 2（推荐长期；随下次内核重建）修内核重连逻辑**：
```c
// ShengBattery.cpp:846 —— 未 up 时不要清 dirty
if (__atomic_exchange_n(&gChargeLimitDirty, 0u, __ATOMIC_ACQ_REL)) {
    if (self->wasUp) { ...原逻辑... }
    else __atomic_store_n(&gChargeLimitDirty, 1u, __ATOMIC_RELEASE);
}
// ShengBattery.cpp:823-831 —— generation 变化 init 后重新下发
sheng_battmgr_init(&self->bm);
self->bm.sdp_limit_ua = self->sdpLimit;
self->bm.fastchg_enabled = self->fastchgEnabled;
sheng_battmgr_set_charge_limit(&self->bm, __atomic_load_n(&gChargeLimitPct, __ATOMIC_ACQUIRE));  // 新增
```
配合 daemon（或把 `LimitPct` 放 `/Library/Preferences`，daemon 在 boot 时下发）即可“开机自动 + 重连不丢 + UI 可改”。**未在设备上编译/实测**，需构建后验证。

**方案 3（可选 UI，P2）**：菜单栏 AppKit 应用（`NSStatusItem`）显示 SoC/健康/循环/上限，并提供 60–100/0/100 选择；写 `/Library/Preferences/org.unixnu.charge-limit.plist` 后 `kickstart` daemon。参考 `PianoStatus`（`lenzhang/UniXNU-xiaomipad8pro`）：`chargeLimitPct` 50–99 → 改为 60–100；`applyChargeLimit` 调 `kern.unixnu_charge_limit`（uke）；需 16K 签名/可能进 trustcache。若只要“能用”，系统设置“电池”+ 脚本/快捷指令已足够；不必为 UI 引入未验证 App。

### 4.4 安全注意（当前 17% 是 stale，真实电量未知；墙充 34W 在连）

- **只用原厂 34W 墙充/PD 快充**；PC USB SDP 2W 净负（-1064 mA，worklog 7035k 日志）；不要在电脑 USB 下刷机/重启。
- 当前 `BatteryDataStale=Yes`，17%/1:02 是冻结值；不要据此判断已充到 80%。**先修复 ADSP（P0）并充到可见 >80% 再设 `LimitPct=80`**；不要一上来就设 60/80 停充。
- `LimitPct=80` 在 `SOC>=80` 时停充、VBUS 直供；`100` 只影响满电后的涓流；`0` 无限制；<60 无效/拒绝；监控温度（当前 41.0°C，正常；`irog Temperature` 单位 0.1°C）与 `ChargeType`。
- `pmset -g` 显示 `sleep 0`/`displaysleep 0`（autologin 修复导致不休眠，耗电+发热）；建议 `sudo pmset -a displaysleep 10`（或按需），避免边充边常亮；不要 disable power-button sleep。
- 改动内核/daemon 前先把 `org.unixnu.charge-limit` 限制设 0 或 100 并保留可回退；启动参数上限 1023 B（7035l 1009 B，余 14 B）；加 `uke-sensors=0` 后为 1022 B，**余 1 B**，不要同时加其它参数。
- 不开 `LimitPct` daemon 时 `sysctl` 只在运行时生效，重启回 100；ADSP 死后写 sysctl 会被丢弃（见 §4.2）。

---

## 5. 验证命令速查（只读）

```sh
K='ssh -i D:\mipad\tools\ssh\uke_ed25519 uke@192.168.0.76'
# 音频设备/驱动/进程
$K 'system_profiler SPAudioDataType'
$K 'ls -la /Library/Audio/Plug-Ins/HAL /System/Library/Audio/Plug-Ins/HAL'
$K 'ioreg -c ShengAudio -r; ioreg -c ShengAudioUserClient -r'
$K 'ps aux | grep -E "coreaudiod|Core-Audio-Driver-Service" | grep -v grep'
# 音频实时（注意 UKE 行时间戳是 RTC 未校时前的旧值，--last 可能抓不到）
$K 'log show --style compact --predicate "eventMessage CONTAINS \"ShengAudio\" OR eventMessage CONTAINS \"UKE AUDIO\" OR eventMessage CONTAINS \"UKE MIC\"" | tail -40'
$K 'say -a "Speaker" hello' ; $K 'afplay /System/Library/Sounds/Glass.aiff'
# ADSP/传感器/电池
$K 'ioreg -l -w0 | grep -E "UkeSsrStatus|UkeSsrTrace|BatteryDataStale|ChargeLimitPct|ErrorCondition|CurrentCapacity|Amperage"'
$K 'sysctl kern.unixnu_charge_limit; pmset -g batt'
$K 'log show --style compact --predicate "eventMessage CONTAINS \"UKE ADSP\" OR eventMessage CONTAINS \"UKE BATTERY\"" | tail -30'
# 电池健康/适配器
$K 'system_profiler SPPowerDataType | sed -n "1,45p"'
```
预期（修好后）：
- `SPAudioDataType`：`Speaker`，Output 2ch / Input 1ch，48 kHz；`say` 有声；`ShengAudio: loaded, service connected`；`ShengAudioUserClient` 有打开实例。
- `UKE ADSP: failed stage=11` 不出现；`BatteryDataStale` 不存在；`UKE BATTERY: refresh=` 持续 >300 s；`ChargeLimitPct` 与 sysctl 一致；`UKE BATTERY: charge_limit updated -> 80%`。
- 未修传感器崩溃时：即使 HAL 正常，约 278 s 后 `UKE ADSP: failed stage=11 error=-5`、`adsp_apps up=0`、`BatteryDataStale=Yes`，音频/电池冻结。

---

## 6. 明确未验证/风险（不要当成已完成）

1. `/Library/Audio/Plug-Ins/HAL` 的 **hot-install 是否绕过 trustcache**：未验证；按 upstream 设计预期需 CDHash 进 owner trustcache（`build-boot-runtime.py` 的 `addon_hashes`），先按 addon+trust 走。
2. `ShengAudio.driver` 用 `--pagesize 4096` 还是 `16384` 才能在这台 16K macOS 上被 AMFI 接受：upstream 脚本 4096、PR #7 在 uke iPadOS 16K 验证；macOS 27.3 需实机确认；失败则 16K 重签并更新 CDHash。
3. host clock 24 MHz/19.2 MHz 的偏差是否导致可感知卡顿：HAL 当前早退，尚未在 macOS 上测试；需实测/后续改 HAL 调 selector 4。
4. `uke-sensors=0` 是否让 ADSP 在 >10 min 完全稳定（没有其它崩溃路径）：需按 t5 P0 验证；或做 sensor pack（需 Android 传感器文件 + 修 pack 路径不一致）。
5. 电池重连补丁（§4.3 方案 2）未经编译/实机；当前 17% 真实 SoC 未知；先修复 ADSP 再确认。
6. `Allenwdk/UniXNU-uke` 的 84197ad 是旧仓（12-20 后无更新），fork `UniXNU-uke-macOS` 的 16K 内核/服务虽同 ABI/同 `ShengAudioService.cpp`，但未有人把 HAL 接入 macOS 27.3 并公开验证；本报告给出的是最接近可用的路径，不是已验收功能。

## 7. 复用工件

- 本报告：`artifacts/t1-scout/t1-audio-battery-report.md`
- 充电限制 daemon 模板：`artifacts/t1-scout/uke-charge-limit.sh`、`org.unixnu.charge-limit.plist`、`org.unixnu.charge-limit.prefs.plist`
- 官方 uke 音频源码/构建脚本：`artifacts/t1-scout/allen_hal__ShengAudioPlugIn.c`、`allen_hal__Info.plist`、`allen_scripts__build-sheng-audio-hal.py`、`allen_patches__xnu-12377__zzyd-sheng-audio-addon-mount.patch`、`allen_package__ShengAudioService.cpp`、`allen_package__ShengAudioAbi.h`
- 7035l addon 解包与 live 证据：`artifacts/t1-scout/addon-7035l/`（40 项）、`payload-7035l/`、`live-audio-battery.txt`、`core_build-boot-runtime.py`
- t5 的传感器/电池/性能/相机/Wi-Fi 全量报告：`artifacts/t5-scout/CONTEXT-REPORT.md`
