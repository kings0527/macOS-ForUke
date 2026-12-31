# t3-seam — 生产力卡点调查报告（音频/摄像头/电池/性能/Wi-Fi）

- 时间：2026-12-31 18:06–18:25 CST（只读调查；未改设备、未刷机、未重启；SSH 只执行查询命令）
- 设备：uke / SM7675 / 8+128GB / 7035l（vendor_boot `592db856…`, payload `5d62b594…`, args 1009 B, vendor_boot-clean-addon-7035l.img）
- 方法（Seam Walker）：沿“内核驱动 ↔ 启动 addon ↔ Data 用户态 ↔ CoreAudio/powerd/airportd”边界核对文件、ABI 版本、trustcache 与启动参数；对照 upstream `TongHuaQWQ/UniXNU-uke-macOS@087311a`（本地）与 upstream main HEAD `03813f47`（12-31 09:42 UTC）、`TongHuaQWQ/UniXNU@macos`、`UniXNU/UniXNU-sheng`、`Allenwdk/UniXNU-uke`、`UniXNU/UniXNU` 文档。
- 关键结论：**音频 = 缺 macOS CoreAudio HAL 驱动包（不是静音/音量/ADSP 单点），且必须配 ABI v1 的 HAL；摄像头 = 完全未支持，只有 Linux 硬件拓扑；电池 = 内核/ powerd 数据已完整，缺“限制值持久化 + UI”；卡顿 = 21 分钟后 load 0.83、WindowServer 累计 CPU 98 s，属首启瞬态为主，余下是 3.2K/144Hz + 8GB 的固有限制；Wi-Fi 自动加入修复已在 v1.1.0，PR #4 未合并，认证被拒是 AP 侧。**

---

## 1. 音频：完全没有声音

### 1.1 现场证据（live，7035l）

- `system_profiler SPAudioDataType` 输出 `Audio: Devices:` 为空 → CoreAudio 层没有任何设备，不是静音/音量/默认输出问题。
- `/Library/Audio/Plug-Ins/HAL` 只有 stock `ParrotAudioPlugin.driver`；没有 `ShengAudio.driver`（也没有 `BTAudioHALPlugin.driver`，后者在 `/System/Library/Audio/Plug-Ins/HAL`）。
- `coreaudiod` 正在运行（pid 290）；`_coreaudiod` 的 `com.apple.audio.DriverHelper.xpc` 也存在；`log show` 中无任何 `ShengAudio` 加载/连接/错误记录（只有 `AXHearingHalPlugin` 噪声）。
- `ioreg -l -w0 -r -c ShengAudio` 显示节点 active，`NativeSandboxGrantProcess = "coreaudiod,com.apple.audio.Core-Audio-Driver-Service.helper"`、`IOUserClientClass = "ShengAudioUserClient"`；但插件不存在，所以没有客户端连接（t4 探针：`ShengAudioUserClient` 打开计数 0）。**内核侧服务已发布，没人打开它。**
- 7035l payload addon 40 项（`list_addon_7035l.py` 实测）没有任何 `audio/` 或 `Library/Audio/...` 条目；只有 GPU、Shader Cache、蓝牙、autologin、wifi supplicant、SSH。
- 7035l args 含 `adsp=2`、`timebase-hz=24000000`；**没有 `audio=12`**（但 uke 的 probe 不解析 `audio=`，仅 `adsp>=2` 启动音频 worker，见 `package/UkeAudioProbe.cpp:1045-1051`）。

### 1.2 上游设计（证据）

- `UniXNU/UniXNU` 官方文档 `docs/porting/audio.md` §4：macOS 27.3 需要 CoreAudio HAL 驱动包，放在 `/Library/Audio/Plug-Ins/HAL`。该文档明确写道：
  > On `macos-27.3-26C5035r`, set `payload.runtime.audio_target = "arm64e-apple-macos27.0"` in `board.toml`. The runtime builder compiles the CoreAudio HAL driver bundle and stages it into `/Library/Audio/Plug-Ins/HAL` via the boot addon, while preserving `BTAudioHALPlugin.driver` for Bluetooth audio routing.
- `TongHuaQWQ/UniXNU@macos` 的 `scripts/build-boot-runtime.py:264-275`：仅当配置了 `audio_tool` 才编译并把 bundle 加入 addon：
  - `audio/{name}` 旁路保留系统 HAL 插件（如 `BTAudioHALPlugin.driver`）；
  - macOS：addon 路径前缀是 `Library/Audio/Plug-Ins/HAL`，产物名 `ShengAudio.driver`；
  - `:413`/`:436`：`addon_hashes()` 会把 addon 里可执行文件的 CDHash 追加进 owner trust bundle（`trust-append-module.py`）→ AMFI/trustcache 要求。
- sheng 的 `board.toml`（`UniXNU/UniXNU-sheng`）实测配置：`audio_tool = "scripts/build-sheng-audio-hal.py"`、`audio_target = "arm64e-apple-macos27.0"`、args 含 `adsp=2 audio=12`（行 380-381；sheng args 行 89/320）。
- **uke 仓库失败点**：`board.toml [payload.runtime]`（行 186-216）没有任何 `audio_tool` / `audio_target` / `audio_system_plugins`，且 `enabled = false`（注释还是 11 月的旧状态）；全仓库无 `hal/` 目录、无 `ShengAudioPlugIn.c`、无 `ShengAudio.driver`；`userland-components.json`、`ota-catalog.json` 也没有音频用户态组件。
- 仓库只有内核侧：`package/ShengAudioService.cpp`（`ShengAudio`/`ShengAudioUserClient`，类名、3 种 memory type、`ShengAudioStartOutput/StopOutput/StartInput/StopInput/SetHostClock`）、`package/ShengAudioReach.c`、`package/UkeAudioProbe.cpp`（FS19xx 功放、TDM graphs、WCD939x mic、serve loop）。这与 live `UKE AUDIO: fs19xx found=4…`、`TDM graphs opened & mapped`、`ShengAudio service published`、`UKE MIC: WCD939x ready id=0223` 完全吻合。

### 1.3 ABI 陷阱（关键，别直接拿 sheng main 的 HAL）

- uke 内核的 `package/ShengAudioAbi.h` 是 **ABI v1**：`SHENG_AUDIO_VERSION 1u`、`SHENG_AUDIO_OUT_CHANNELS 2u`、`SHENG_AUDIO_IN_CHANNELS 1u`、`ShengAudioSetHostClock = 4`、`ShengAudioDiag`/`ShengAudioTrace`（`SHENG_AUDIO_DIAG_OFFSET 2048`、`SHENG_AUDIO_TRACE_OFFSET 2560`）。
- `UniXNU/UniXNU-sheng` **main 现在是 ABI v2**（`SHENG_AUDIO_VERSION 2u`，新增 `effects_mode`/`volume_gain_q24`/`in_lead_frames`/`zero_period_frames`/`out_consumed`/`ShengAudioFault` 等）；其 `hal/ShengAudioPlugIn.c:88` 明确检查：
  `if (c->magic != SHENG_AUDIO_MAGIC || c->version != SHENG_AUDIO_VERSION) { IOServiceClose(gConnect); gConnect = 0; return -1; }`
  → **用 sheng main 构建的 HAL 会因版本 1≠2 直接拒绝连接（日志出现 `ShengAudio: loaded, service not connected` 之类，仍无声）。**
- 匹配 v1 的源：
  - `UniXNU/UniXNU-sheng` 的 v1 最后一代：commit `763a74ecee`（2026-11-10 “feat(macos): smoothness work for macOS 27.3 on sheng”，已含 `834f077626` 的 macOS bundle 支持）；其 `package/ShengAudioAbi.h` 与 uke 当前 `package/ShengAudioAbi.h` **内容逐行相同**（仅 CRLF/LF 差异），`package/ShengAudioService.cpp` 也一致。其 `hal/ShengAudioPlugIn.c` 46,415 B，`scripts/build-sheng-audio-hal.py` 支持 macOS target（`xcrun --sdk macosx`；`-target arm64e-apple-macos27.0`；`codesign --pagesize 16384`；生成 `ShengAudio.driver` + `trust.json`）。（本地已存 `artifacts/sheng-v1/`。）
  - **更贴近 uke 的 v1 源**：`Allenwdk/UniXNU-uke`（commit `84197ad…`；t6 已抓取）`hal/ShengAudioPlugIn.c`（46,547 B，含 `TARGET_OS_OSX` 分支）、`hal/Info.plist`、`scripts/build-sheng-audio-hal.py`；其 `ShengAudioAbi.h` 与当前 uke 相同。其 `patches/xnu-12377/zzyd-sheng-audio-addon-mount.patch` 还展示了 audio addon 的挂载路径（iPadOS 变体：`/private/var/ngpu/audio` → `/System/Library/Audio/Plug-Ins/HAL`）。优先用 uke 自己的 fork。
- v2 的 `hal/ShengAudioVolume.h`、`hal/ShengAudioMic.h` 是 12-17 才加的；v1 插件不依赖它们。

### 1.4 第二重根因：ADSP 在 ~278 s 被 sensors RPC 拖崩

- 12-28 一次 macOS 启动日志（live `log show` 仍可检索到）：
  - `UKE ADSP: stage=11 slave=2 items=30c` → `PAS ready 376 ms` → 各 ADSP 通道 up → `UKE AUDIO: TDM graphs opened`、`ShengAudio service published`、`UKE MIC: WCD939x ready`（音频初始化在 ~34 s 已完成）。
  - 278 s：`UKE SSR: [sensors] rpc no file pack (the Data volume never came)`、`missing /vendor/etc/sensors/sns_reg_config`、`missing $ADSP_LIBRARY_PATH/oemconfig.so` → 随后 `UKE ADSP: failed stage=11 error=-5 scm=0/0 crash: err_qdi.c:1204:EF:qsh_process:0x4:sns_registry_4:0x101:sns_registry_sensor.c:27`，ADSP 所有通道 `up=0`（IPCRTR、fastrpcglink-apps-dsp、PMIC_RTR_ADSP_APPS、adsp_apps）。
- 这意味着：**即使补上 HAL，只要 sensors RPC 仍无 pack，启动约 4.6 分钟后 ADSP 仍会重启/崩溃，音频（以及走 ADSP PMIC 通道的电池管理）会中断**。t5-scout 已就 `uke-sensors` bootarg / `/private/var/root/uke-sensors.pack` 发出 breach；修复方向是提供 sensor pack 或禁用该 RPC（具体以 t5 结论为准）。
- 现有 7035l args 无 `uke-sensors=0`、也无 pack 相关条目；请把此修复与音频修复一起做。

### 1.5 修复方案

#### 方案 A（推荐，最小改动，保留 7035l 内核/数据）：构建 v1 HAL → 并入 addon + trustcache → 重打包

1. 在 Mac/CI（需 Xcode + macOS SDK + codesign；Windows 本机没有 macOS SDK，无法完成此步）：
   ```sh
   git clone https://github.com/Allenwdk/UniXNU-uke.git && cd UniXNU-uke
   git checkout 84197ad85a0c9a952d012ae9fafd451cd2c437e1   # 或当前包含 hal/ 的 HEAD
   python3 scripts/build-sheng-audio-hal.py out arm64e-apple-macos27.0
   # 期望输出: out/ShengAudio.driver + out/trust.json（executable CDHash）
   codesign --verify --strict out/ShengAudio.driver
   ```
   也可用 `UniXNU/UniXNU-sheng@763a74ecee` 的同一脚本（产物同为 `ShengAudio.driver`；**不要用 main**）。
2. 将 bundle 暂存为 `stage/Library/Audio/Plug-Ins/HAL/ShengAudio.driver/…`，并入 7035l addon（`NGPUADD2`）：
   ```sh
   python3 UniXNU-core/scripts/addon-add-dir.py old.gpuaddon new.gpuaddon Library/Audio/Plug-Ins/HAL stage/Library/Audio/Plug-Ins/HAL
   ```
   （`old.gpuaddon` 从 7035l payload 的 `/EFI/UniXNU/Payloads/kernel.macho.gpuaddon` 解出；参考 `tools/make_clean_addon_v2.py` 的 `addon-add-dir.py` 用法。）
3. 把 `out/trust.json` 里的 CDHash 追加到 owner trustcache（保持段内升序/模块合法；参考 `tools/make_clean_addon_v2.py` 的校验逻辑与 `UniXNU-core/scripts/trust-append-module.py`）：
   ```sh
   python3 UniXNU-core/scripts/trust-append-module.py old.trustcache new.trustcache <cdhash>
   ```
   （新 bundle 的可执行文件 CDHash 必须在 trustcache 中，否则 AMFI 会杀 HAL helper/插件；上游 runtime 的 `addon_hashes` 正是自动做这件事。）
4. 用 `tools/make_clean_addon_v2.py` / `tools/make_autologin_payload.py` 的 pyfatfs 流程替换 `payload.img` 中 `/EFI/UniXNU/Payloads/kernel.macho.gpuaddon` 与 `.trustcache`，保留 ADT/seed/args；**同时**处理 sensors：
   - 提供 `/private/var/root/uke-sensors.pack`（按 t5 方案），或临时在 args 加 `uke-sensors=0`；否则 278 s ADSP 仍崩。
   - `audio=12` 对 uke 是 no-op（UkeAudioProbe 不解析），加不加均可；`adsp=2` 已足够；**不要用 `audio=4`**（那是 sheng AudioProbe 的直采测试）。
   - 可选：`audio-tone=1` 仅用于验证内核/功放链路（启动时 350 ms 提示音），不是修复。
5. 重打包 vendor_boot（现有 `tools/` 里 7035k/7035l 生成脚本）→ 刷 inactive slot / 重启后验证（见 1.6）。

#### 方案 B（纳入 upstream，长期正确）

- 在 `UniXNU-uke-macOS` 增加 `hal/ShengAudioPlugIn.c`、`hal/Info.plist`、`scripts/build-sheng-audio-hal.py`（从 `Allenwdk/UniXNU-uke` 或 sheng v1 `763a74ecee` 取，**pin 到 v1**），并在 `board.toml [payload.runtime]` 增加：
  ```toml
  audio_tool = "scripts/build-sheng-audio-hal.py"
  audio_target = "arm64e-apple-macos27.0"
  # 若 runtime overlay 隐藏系统 HAL 目录，再按需保留：
  # audio_system_plugins = ["BTAudioHALPlugin.driver"]
  ```
  并让 runtime addon 实际启用/重打包（注意当前 `enabled=false` 及旧注释；clean 12-30 内核已具备 owner-data 等配置）。由 macOS runner/`unixnu payload` 构建时，HAL 与 CDHash 会自动进入 addon/trustcache。不要只改 `audio=` bootarg；**HAL 才是缺件**。

### 1.6 验证命令与预期

```sh
# 已安装/可信
ls -l /Library/Audio/Plug-Ins/HAL/ShengAudio.driver/Contents/MacOS/ShengAudio
codesign --verify --strict /Library/Audio/Plug-Ins/HAL/ShengAudio.driver
# 重载 CoreAudio（或重启）
sudo launchctl kickstart -k system/com.apple.audio.coreaudiod
# 设备枚举（应出现 ShengAudio 设备/输出/输入）
system_profiler SPAudioDataType
# 插件日志：ShengAudio: loaded, service connected；不能是 "not connected"（版本/类名不匹配）
log show --last 3m --style compact --predicate 'eventMessage CONTAINS "ShengAudio" OR process == "coreaudiod"'
# 客户端已打开内核服务
ioreg -l -w0 -c ShengAudioUserClient | grep -c IOService   # 期望 >0
# 播放/录音
say "测试" ; afplay /System/Library/Sounds/Ping.aiff
# 若无声：查 AMFI 是否杀插件、ADSP 是否在 ~278s 崩
log show --last 5m --style compact --predicate 'eventMessage CONTAINS "AMFI" OR eventMessage CONTAINS "UKE ADSP" OR eventMessage CONTAINS "UKE AUDIO"'
```
- 内核侧可先用 `audio-tone=1`（重打包 args）验证 FS19xx/TDM 能发声；但这不是最终方案。
- 若 `log show` 只有 `ShengAudio: loaded, service not connected`：HAL 版本/ABI 不匹配（检查是否误用 sheng main v2）或 `ShengAudio` 类未发布；若出现 `va throw`/AMFI kill：trustcache 未包含新 CDHash。
- 已知 ABI 字段：2ch 输出 / 1ch 输入、48 kHz、period 480 frames（10 ms）、ring 65536 frames；插件把 transport 标为 Thunderbolt（`kAudioDeviceTransportTypeThunderbolt`）——这是上游已知取舍（built-in 无法从 HAL 插件表达）。

---

## 2. 摄像头：没有

### 2.1 硬件（外部证据）

- `linuxgamer/uke-linux-hardware-support` Issue #1（2026-12-12，open）给出实测拓扑：
  - 后摄：`OV13B10`（13 MP，1/3.06"，f/2.2，PDAF），Chip ID `0x0d42`，`cam_cci0@ac15000` master 1（0x10），MIPI `csiphy1@ace6000`（D-PHY）；MCLK0 = GPIO64 19.2 MHz，reset GPIO14，AVDD GPIO79 2.8 V，DVDD `pmr735a_l6` 1.2 V，DOVDD `pmxr2230_l20` 1.8 V，VAF `pmxr2230_l14` 2.8 V；mainline 驱动 `ovti,ov13b10`。
  - 前摄：`OV08D10`（8 MP，1/4"，f/2.28），Chip ID `0x5647`，`qupv3_se8_i2c` / `i2c@880000`（0x10，400 kHz；EEPROM 0x51），`csiphy4@acec000`（D-PHY）；MCLK4 = GPIO68 19.2 MHz，reset GPIO3，AVDD GPIO160 2.8 V，DVDD `pm_v6c_l3` 1.2 V，DOVDD `pmxr2230_l20` 1.8 V；mainline 驱动 `ovti,ov08d10`。
  - `qcom-camss` 需要本地提取的 `CAMERA_ICP.mbn` / `CAMERA_ICP.elf`（ICP 固件），且该 issue 自述 Linux 侧仍待完成 camss/csiphy 绑定、DTS、libcamera/媒体图与实帧验证。
  - [来源] https://github.com/linuxgamer/uke-linux-hardware-support/issues/1

### 2.2 上游 UniXNU / macOS 侧

- `TongHuaQWQ/UniXNU-uke-macOS`：全仓库无摄像头驱动/ISP/CSI/AVFoundation/CoreMediaIO 代码（相机关键词只命中 USB 调试文档、ThermalProbe、WiFi、GPU/Iris 测试等）；`dts/uke.dts` 无任何 camera/CSI/ISP 节点；`proprietary-files.txt` 只有 GPU 三件套、触摸固件、trustcache，无 camera/ICP 固件；`firmware/uke-firmware.patch` 仅把 `camera_region@9b300000` 作为 UEFI 预留内存（`+  {"camera_region@9b300000", 0x9B300000, 0x00800000, …}`），不是驱动。
- `userland-components.json` / `ota-catalog.json`（本地 087311a 与 HEAD 03813f47）无任何 camera 组件。
- 仓库 issues（#2/#3/#5）与 PR（#1 merged、#4 open）无摄像头；没有 camera 分支/PR。
- 结论：**当前 uke macOS 不存在内置前/后摄支持；这不是配置/权限/缺 plist 问题，也不是装个 userland 就能解决。**
- 工作量（不要空口承诺）：
  1. XNU 侧 MIPI CSI-2 / CAMSS（CSIPHY1/4、CSID）、CCI/I2C 传感器、电源/时钟/复位与 SMMU 上下文；参考 Linux `qcom-camss` + mainline `ov13b10`/`ov08d10`，但 SM7675 绑定与 ISP 仍要逆向/实测；ICP 固件需要本地提取且 Linux 侧也未完成。
  2. macOS 用户态：CoreMediaIO DAL / AppleCamIn 类相机提供者与 AVFoundation 枚举/取流；这不是 V4L2 能直接替代的。
  3. 现实周期：数周到数月（视 ISP 路线：仅做 RAW/CSI 抓帧比完整 ISP 输出小，但要让 Safari/FaceTime/相机类 App 可用仍需完整管线）；无现成 qcom-camss XNU 驱动可抄。
- 可行替代：**USB-C UVC 外置摄像头**。内核 closure 保留了 `com.apple.UVCService`、`IOUSBHostFamily`、`AppleUSBXHCI`、`IOUSBDeviceFamily`（`board.toml:517-536`），args 有 `usb=1`；若当前 OTG 主机模式可用，外接 UVC 摄像头有机会被 macOS 原生识别（**未实机验证**，需先确认 USB host 枚举/供电；不要当作已保证）。对“生产力”而言，这是比等内置摄像头现实得多的路线。

---

## 3. 电池管理

### 3.1 现场证据（live，7035l，充电中）

- `pmset -g batt`：`Now drawing from 'AC Power'`；`InternalBattery-0 17%; charging; 1:02 remaining`（较之前 12% 已上升）。
- `ioreg -l -w0 -r -c IOPMPowerSource` 已暴露完整数据：
  - `CurrentCapacity=17`、`MaxCapacity=100`、`DesignCapacity=8850`、`AppleRawMaxCapacity=8850`、`AppleRawCurrentCapacity=1430`、`StateOfHealth=100`、`BatteryHealth=Good`、`CycleCount=25`、`DesignCycleCount9C=1000`、`PermanentFailureStatus=0`、`Authentic=Yes`；
  - `IsCharging=Yes`、`ExternalConnected=Yes`、`Voltage=3883 mV`、`Amperage=7133`、`InstantAmperage=7133`、`Temperature=4100`（41 °C）、`TimeRemaining=62`；
  - `AdapterDetails`：`Description="MI FC2.0"`、`Name="34W MI FC2.0 Charger"`、`Watts=34`、`LiveWatts=34`、`MaxWatts=33`、`MaxVoltage=9620`、`AdapterVoltage=8787`、`Current=78`、`MaxCurrent=4000`、`FastChargeActive=Yes`、`PdVerified=Yes`、`Manufacturer="Xiaomi"`、`IsWireless=No`。
- `sysctl kern.unixnu_charge_limit` → **100**（默认）。`sysctl -a | grep unixnu` 可见 `kern.unixnu_charge_limit`、`kern.unixnu_gpu_dcvs`、`kern.unixnu_cpu_sched` 等大量内核遥测。
- `pmset -g`：`sleep 0 (prevented by powerd)`、`displaysleep 0`、`lowpowermode 0`、`standby 1`。

### 3.2 已有内核机制（upstream 证据）

- `package/ShengBattery.cpp`（`IOPMPowerSource`，由 `battery=1` + `adsp=2` 启动）：上报容量/充电/电压/电流/温度/AdapterDetails/周期/健康（`BatteryData`）；`native_battery_stats` / `native_charger_stats` 遥测。
- 充电限制：
  - `ShengBattery.cpp:73` 默认 `gChargeLimitPct = 100`；`:1039-1051` 解析 bootarg `charge-limit`（非 0 时夹到 60..100）；`:810`/`:846-852` 把限制值下发给 `sheng_battmgr_set_charge_limit()`，更新时打印 `UKE BATTERY: charge_limit updated -> %u%%`；
  - `package/ShengBattmgr.h`：`CHARGE_LIMIT_MIN 60`、`MAX 100`、`HYST 2`；`charge_limit_active` 注释说明「holding night_charging=1 bypass」；
  - `package/UkeDpu9Sysctl.c` 的 `kern.unixnu_charge_limit` handler 调 `uke_battery_get/set_charge_limit()`（`uke_battery_set_charge_limit` 对非 0 且 <60/>100 返回 EINVAL；`0` 表示关闭限制）；
  - README.zh-CN.md:230-242：`80` = 80% 停充转旁路；`100` = 充满 100% 后停充旁路（不再微充，当前默认）；`0` = 关闭限制正常充电。
  - 上游 `1dae483e`（12-29）“battery: default hardware bypass charge limit to 100% (stop trickle charging when full)”；`07f85dfe`（12-29）“battery channel reconnect + 0x37 bypass charge limit”。
- **没有** upstream 电池用户态：`userland-components.json`（rotation/sep-sync/gunyah/dynamic-island/npu-ane/apple-auth-store/turnip-vulkan/gunyah-extra/sep-enroll）无 battery/charge 项；`ota-catalog.json`（unixnu-updater/apple-auth-store/uefi-unified/nativemetal-v2）无电池 app；`UniXNU-Updater` 仓库未检出 battery/charge 相关源码。没有现成的 `ShengBattery` 菜单栏 App / LaunchDaemon / 系统设置面板。

### 3.3 最小完整方案

1. **保留内核 `battery=1 adsp=2`**；不要改 `kern.unixnu_charge_limit` 默认 100（当前 17% 会正常充到 100）。
2. **持久化 80% 限制（最小、无需重刷）**——新建 `/Library/LaunchDaemons/org.unixnu.charge-limit.plist`，直接用 `/usr/sbin/sysctl`：
   ```xml
   <?xml version="1.0" encoding="UTF-8"?>
   <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
   <plist version="1.0"><dict>
     <key>Label</key><string>org.unixnu.charge-limit</string>
     <key>ProgramArguments</key><array>
       <string>/usr/sbin/sysctl</string><string>-w</string><string>kern.unixnu_charge_limit=80</string>
     </array>
     <key>RunAtLoad</key><true/>
     <key>KeepAlive</key><false/>
   </dict></plist>
   ```
   ```sh
   sudo install -m 644 -o root -g wheel org.unixnu.charge-limit.plist /Library/LaunchDaemons/
   sudo launchctl bootout system/org.unixnu.charge-limit 2>/dev/null || true
   sudo launchctl bootstrap system /Library/LaunchDaemons/org.unixnu.charge-limit.plist
   sysctl kern.unixnu_charge_limit          # 期望 80
   pmset -g batt                            # 17% → 充到 80% 后转旁路（显示 AC Power）
   log show --last 2m --predicate 'eventMessage CONTAINS "UKE BATTERY"'   # 期望 charge_limit updated -> 80%
   ```
   - 更彻底但需重打包：在 payload args 加 `charge-limit=80`（内核启动即生效，`ShengBattery.cpp:1044`）；可与 LaunchDaemon 二选一。LaunchDaemon 优点：不刷机、可随时 `sysctl -w` 调整、可改 plist 持久化。
   - 反向切换：`sudo sysctl -w kern.unixnu_charge_limit=100`（到 100 停充旁路）或 `=0`（关闭限制、正常浮充）。
3. **数据/健康/循环/菜单栏**：无需额外 daemon。`powerd` 已从 `IOPMPowerSource` 读取；Control Center/菜单栏电池百分比、`pmset -g batt`、以及（若 macOS 27 设置页读取 `BatteryData`）电池健康/循环信息已具备数据源（`BatteryHealth=Good`、`CycleCount=25`、`DesignCapacity=8850`、`StateOfHealth=100`）。系统设置 Battery 页实际显示项需 GUI 确认；如不显示健康/循环，可加一个只读菜单栏小工具（读 `ioreg -c IOPMPowerSource` / IOKit + 调 sysctl；上游无现成，需在 Mac 上编译并在 Data 安装 LaunchAgent），属于增强项，不是核心缺口。
4. **安全注意（当前 17%/41 °C 充电中）**：
   - 必须用原装/≥33 W 墙充；实测 34 W MI FC2.0，`+7.1 A` 左右快充、温度 41 °C。电脑 USB SDP 2 W 会掉电，别用它充电；当前就在墙充上，保持充电到至少 40–50% 再做高负载测试。
   - 现在设 80% 限制是安全的（17% < 80%，会继续充到 80% 后旁路）。
   - 旁路期间 `pmset` 可能显示 AC 但不 charging，属预期；若想恢复满电用 `=100` 或 `=0`。
   - `pmset sleep 0/displaysleep 0` 是 autologin 修复脚本为防重锁设置的；在电池上会持续耗电/发热，建议至少把 `displaysleep` 调回 5–10 min（先确认睡眠/唤醒不会出现黑屏旧帧；7035e 有 sleep/wake 旧帧记录）。
   - 不建议在 41 °C 以上同时快充 + 高 GPU 负载；先充到 30–50%。

---

## 4. 整体卡顿（8GB+128GB）

### 4.1 现场测量（7035l，uptime 21 min，充电中）

- `uptime`：`up 21 mins, load averages: 0.83 2.22 5.85`。
  - 对照：11 min 时 2.03/8.44/10.23；8 min 时曾 8–30。**负载在 21 分钟内单调回落**。
- `top`（1 次采样）：真实活跃进程仅 `bluetoothd 3.5%`、`nearbyd 0.9%`、`sharingd 0.8%`、`runningboardd 0.3%`；`WindowServer 0.0%`、Safari 0.0%（Safari 已运行 11:24）。
- 累计 CPU（`ps -o time`，自 01:55:51 启动约 21 min）：
  - `WindowServer` 1:38.26（≈98 s，平均 ~7.8%；7035e 当年 61% 瞬时/128 s 属首启早期）；
  - `bluetoothd` 1:48.81（≈109 s，~8.6% 平均）；
  - `WallpaperAerialsExtension` 1:36.37（≈96 s，~7.6% 平均）；
  - `mds_stores` 20.04 s、`Finder` 20.54 s、`mds` 13.77 s、`Safari` 7.64 s。
- **Spotlight 不是元凶**：`mdutil -s /` → `/: Indexing disabled.`；`mds` 仅 0.7% 瞬时；`mds_stores` 20 s 累计；`mdworker_shared` 空闲。
- 内存/交换：`hw.memsize 7,712,079,872`（7.19 GiB），`vm.swapusage: total=1024.00M used=214.88M free=809.12M (encrypted)`；`vm.compressor.swap_high_pct=60`，`vm.swapin_iotier_boost=1`；`vm_stat`：free 8,346 pages（~133 MB）、active 148,015（~2.31 GB）、inactive 145,207（~2.27 GB）、wired 147,070（~2.29 GB）、compressor/其他未列；无 swap 抖动迹象（空闲时）。
- GPU/CPU 遥测：
  - `kern.unixnu_gpu_dcvs: lvl=3 mhz=500 busy=0% active_floor=6 eff_top=9 temp=47.3C early_wakes=105 therm_caps=0`（空闲 500 MHz；无热降频；early_wakes 计数偏高可继续观察）。
  - `kern.unixnu_cpu_sched: d0=1900/1900MHz d1=2611/2611MHz d2=2803/2150MHz l3=1593/1593MHz mem_tier=2 rec_mask=0xff rec_chg=0 d2_busy=2`（大核可到 2.8 GHz，无降频）。
  - `kern.unixnu_gpu_llcc: en=1 … fail=0/0x0/0x0`。
- 其它：`df -h /System/Volumes/Data`：87 GiB/已用 8.7 GiB；`pmset -g`：`lowpowermode 0`、sleep 0、displaysleep 0、standby 1。

### 4.2 判断：首启瞬态 vs 固有瓶颈

- **首启瞬态（已大半过去）**：load 8–30 → 0.83；WindowServer 累计 98 s；早期 61% 是首启窗口内（WallpaperAerial、图标缓存、Shader Cache、Safari 首次 JIT/缓存、系统守护初始化）。**Spotlight 索引不是原因（已禁用）**。给设备插电静置 15–20 分钟后再评判，是当前最便宜的一步。
- **仍存在的固有/半固有因素**：
  1. 3.2K（3200×2136）144 Hz 面板 × Adreno 732：144 fps 合成压力远高于 60 fps；`vsync=144`、`ca-triple-buffer=1`（多一帧 ~27 MB 缓冲 + 延迟）、`dpu-scanout=2`；Metal V2（7035cd1，V3b + PR #102）虽解决 Safari OOM，但仍是逆向/移植栈，Geekbench Metal 10,561 属中端移动 GPU 水平，不可能等价 M 系列。
  2. 8 GB 统一内存（7.19 GiB 可用）：WindowServer + Safari + 系统服务已占 wired ~2.3 GB、active ~2.3 GB；多标签/多 App 会触发 UFS 3.1 Legacy 单队列 swap（不是 256GB 的 UFS 4.0 MCQ 3.22 GB/s；128GB 自动/强制 `native-ufs-mcq=0` 正确，但慢）。
  3. 调试/日志启动参数：`-v -uketextconsole`、`exec-log=1`、`log=1`（每 2 s 16 KiB 写 UFS）、`debug=0x14a` 都有开销；`bluetoothd` 累计 ~109 s（若空闲扫描）和动态壁纸 `WallpaperAerialsExtension` ~96 s 是肉眼可见的后台成本。
  4. 首启后仍有 `WallpaperAerialsExtension`、`bluetoothd`、`mds*` 常驻 CPU；Safari 首次启动/首次页面 JIT + shader cache 慢；后续会好，但 Safari 重页面仍受 GPU/8GB 限制。
  5. 电池 17%/41 °C 充电中，任何性能测量都应避免同时快充+高负载造成热/功耗干扰（当前 `therm_caps=0`，无热降频证据）。

### 4.3 测量命令（在设备上）

```sh
uptime
top -l 3 -s 2 -n 15 -o cpu -stats pid,command,cpu,mem
ps -A -o pid,etime,time,pcpu,comm | grep -E 'WindowServer|Safari|bluetoothd|Wallpaper|mds|iconservices|ShaderCache'
vm_stat ; sysctl vm.swapusage vm.compressor.swap_high_pct vm.swapin_iotier_boost hw.memsize
sysctl kern.unixnu_gpu_dcvs kern.unixnu_cpu_sched kern.unixnu_disp_rej kern.unixnu_gpu_llcc
mdutil -s /System/Volumes/Data 2>/dev/null; ps -A -o pid,pcpu,comm | grep -E 'mds|mdworker|corespotlight'
# 需要 sudo（密码 uke1234）：
sudo powermetrics --samplers cpu_power,gpu_power,thermal -n 3 -i 2000   # 若该端口支持
sudo sample WindowServer 3 -file /tmp/ws.sample
sudo spindump -notarget 3 -o /tmp/spindump.txt
log show --last 5m --style compact --predicate 'process == "WindowServer" AND (eventMessage CONTAINS[c] "error" OR eventMessage CONTAINS[c] "hang" OR eventMessage CONTAINS[c] "timeout")'
```
- 测量时分别在**空闲**和**主动滑动 Safari/启动 App** 两个窗口各采 30 s，记录 `kern.unixnu_gpu_dcvs` 的 `lvl/mhz/busy%`、load、`WindowServer` 瞬时 CPU、`vm.swapusage`；否则容易把首启当常态。

### 4.4 优先调优方案（从便宜/高收益到重工程）

1. **P0（零风险，先做）**：插墙充、静置 15–20 分钟到 load <2、WindowServer 空闲后复测；换成**静态壁纸**（停用 `WallpaperAerialsExtension`，实测已吃 ~96 s CPU/21 min）；不用蓝牙时可关蓝牙（实测 `bluetoothd` ~109 s/21 min）；关闭 Safari 不用的标签页/扩展，先单独启动 Safari 等它完成首次缓存；确认 `lowpowermode 0` 保持、`pmset displaysleep` 合理。
2. **P1（启动参数 A/B，改 payload，不动内核）**：
   - 显示器：`vsync=144` → 试 `vsync=120`、再试 `vsync=60`（看滑动/动画是否更顺、`kern.unixnu_gpu_dcvs` 的 busy%/温度；144 Hz 是 3.2K 下最大成本项之一）。
   - `ca-triple-buffer=1` → 试 `0`（省 ~27 MB 帧缓冲、可能降延迟；若撕裂/jank 变差再回 1）。
   - 去掉调试参数：`-v -uketextconsole`、`exec-log=1`；`log=1` 可保留仅排障时开；`debug=0x14a` 降为默认/0；保留 `gpu-metal=2 gpu-addon=1 gpu-bundle-system=0 gpu-power=9 gpu-dcvs=1 fb-gpu=1 dpu-scanout=2 timebase-hz=24000000 native-ufs-mcq=0 native-source-storage=1 native-ufs-root=1` 等已验证必需项。**每次只改 1 个变量，记录 load/WindowServer/GPU busy。**
   - 不建议为了“省电”关 `gpu-dcvs`；不建议回退 NativeMetal V2 7035cd1 到旧 V1（Safari OOM/稳定性更差）。
3. **P2（监控+定位）**：主动操作时若 `kern.unixnu_gpu_dcvs` 长期 `lvl=9 / busy ~100%`，说明是 GPU 合成瓶颈 → 降刷新率/减少透明动画/动态壁纸最有效；若 `vm.swapusage` 接近 1 GB 且持续增长、`WindowServer`/`Safari` sample 大量在 page fault/压缩 → 8 GB 内存瓶颈 → 减 App、关 Safari 标签、避免并行 Xcode/VM；若 `WindowServer` sample 在 Metal 提交/GL 驱动 → 驱动固有；若 `bluetoothd`/`mds`/`Wallpaper` 高 → 关对应功能。
4. **P3（设计/上游）**：144 Hz 默认值对 8 GB+Adreno 732 是否合适值得上游评估（建议默认 60/120 或按负载切换）；`uke-stall-off=1` 只是关 stall 诊断，保留无妨；真正要追平桌面级流畅度需 GPU 驱动进一步优化（目前无上游 perf issue/PR；v1.1.0 只修 UFS 3.1/根卷空间/Apple ID/Wi-Fi 自动加入/电池旁路，没有性能调优项）。8 GB 是上游主硬件验证 SKU，日常轻办公/Safari 可用，但多任务+3.2K144 不能按 MacBook 预期。

---

## 5. Wi-Fi 重启自动连接（附带）

### 5.1 现场

- `ps`：`/private/var/ngpu/sbin/unixnu-wpa_supplicant -Dsheng -ien0 -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf -q`；运行中。
- `/private/var/ngpu/etc/wifi/wpa_supplicant.conf` 仅 67 B：`# Networks arrive from the native Wi-Fi control channel.` + `ap_scan=1` → **凭据不在 wpa_supplicant.conf**，由 native Wi-Fi 控制通道/airportd 下发（改 `/etc/wifi/wpa_supplicant.conf` 不会生效；实际路径在 `/private/var/ngpu/etc/wifi/`）。
- `/Library/Preferences/com.apple.wifi.known-networks.plist`（root 600，1212 B，02:04 更新）保存已知网络；`networksetup -listpreferredwirelessnetworks en0` → `iHangZhou`（偏好已保存）。
- `ifconfig en0`：`inet 192.168.0.76`、`status: active`（en0 是 ShengEthernet 虚拟口，MAC a6:28:40:16:88:a2）；`networksetup -getairportnetwork en0` 报 “not associated” 是正常的，不能作为失败判据（worklog 已记录）。
- 之前失败证据：`airportd` 日志 `wlan0: authenticate … denied authentication (status 1)`（234.13/629.06 s）→ AP 拒绝认证；用户忘记网络重加 + 关闭“私人 Wi-Fi 地址”后连接成功。SSH 的 `security` 报错不代表 GUI 钥匙串（已排除）。
- 当前 GUI 已连接；`known-networks.plist` 中 Private MAC/自动加入字段需 `sudo plutil -p /Library/Preferences/com.apple.wifi.known-networks.plist` 查看（root-only；本次未改）。

### 5.2 上游修复/已知问题

- `TongHuaQWQ/UniXNU-uke-macOS` commit `42353922`（12-30 05:58 UTC）“wifi: fix 26C5035r Auto-Join (DriverAvailable event 55), idle disassoc race, <=4B GET len, ch0 underflow”，属于 v1.1.0/087311a 线；`a88438c5`、`f1c1674e` 为前置修复。**自动加入机制本身在 v1.1.0 已修**。
- **PR #4（open，12-30 12:56 UTC 更新，未合并）**：`wifi: 上报 11ax 链路状态并避免重复触发 DriverAvailable`。它修两件事：(1) `wdutil` 可读 11ax PHY/信道/带宽/MCS/NSS/GI；(2) 链路 UP 后不再周期性重发 `DriverAvailable`（事件 55），避免 airportd 反复重评估/重连；链路断开后仍补发以恢复自动入网。head `fef7f48`，CI 绿，实机 `wdutil` 11ax 验证过。**当前 087311a / 7035l 内核不含此 PR**；若重启后偶发“已连又重评估/重连”，这是已知待合并修复，不是配置问题。
- 无 upstream issue 专门记录“私人 MAC”；AP 侧 `status 1` 拒绝更符合私人 MAC/旧凭据/AP 策略，重加+关私人 MAC 后恢复与之一致。

### 5.3 最稳妥设置与验证

1. GUI（系统设置 → Wi‑Fi → iHangZhou → 详细信息）：
   - **关闭“私人 Wi‑Fi 地址/Private Wi‑Fi Address”**（对 iHangZhou 单独关；这是本次修复关键）；
   - **打开“自动加入/Auto-Join”**；关闭“低数据模式/限制 IP 地址跟踪”可选；
   - 忘记网络（Forget）→ 重新输入 WPA2 密码加入（确保旧 key 不残留）；避免在 5 GHz 弱信号（-72 dBm）与 2.4 GHz 强信号（-31 dBm）同 SSID 间抖动。
2. 保持 `/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` 随 addon 生效（7035l addon 已含）；重启后确认 `pgrep -lf wpa_supplicant` 有 `-Dsheng -ien0 -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf`；不要手动改 `/etc/wifi/…`（不存在/不是实际路径）。
3. 重启后验证：
   ```sh
   sleep 30
   ifconfig en0 | grep -E 'inet |status'
   ping -c1 -W2 192.168.0.1
   log show --last 3m --style compact --predicate 'process == "airportd"' | grep -iE 'iHangZhou|join|auth|assoc|connected|status|denied'
   log show --last 3m --style compact --predicate 'eventMessage CONTAINS "UKE WIFI" OR eventMessage CONTAINS "wlan0"'
   ```
   期望：`ifconfig en0` 有 192.168.0.76、`airportd` 出现 join/connected；若出现 `denied authentication (status 1)` → 仍是 AP 拒绝（检查私人 MAC 是否真的关了、重新忘记重加、换 2.4GHz SSID）；若 `control connect` 都没发生 → 查内核 Wi-Fi/`uke-wifi=3`、supplicant 守护是否运行。
4. 长期：等 PR #4 合并进主线后升级内核（或自行 cherry-pick `fef7f48` 构建），可减少链路 UP 后重复 `DriverAvailable` 引发的重评估；不要为了自动加入去改 `wpa_supplicant.conf` 凭据（由 airportd/known-networks 管理）。
5. 备注：`networksetup -getairportnetwork en0` 永远可能报未关联；用 `ifconfig en0`/ping/SSH 判断。`wpa_supplicant` 日志/`UKE WIFI` 内核日志（`UKE WIFI CTL`/`UKE WIFI STATS`）在 7035k 已证明扫描/连接控制可用。

---

## 6. 汇总优先级（建议执行顺序）

| 优先级 | 事项 | 动作 | 风险/备注 |
|---|---|---|---|
| P0 | 电池安全 | 保持墙充（34 W MI FC2.0，17%→80%）；不要用 PC USB 2 W 充；避免 41 °C 下高负载 | 现在设 80% 安全 |
| P0 | 电池管理 | 安装 `org.unixnu.charge-limit.plist`（`sysctl -w kern.unixnu_charge_limit=80`）；验证 `sysctl`/`pmset`/`log` | 无需刷机；已有数据/健康/循环/适配器，无上游电池 App |
| P1 | 音频（核心） | 在 Mac 上用 **v1** HAL 源（`Allenwdk/UniXNU-uke` 或 sheng `763a74ecee`）构建 `ShengAudio.driver`；并入 addon + trustcache；重打包/刷入；同时上 sensors pack 或 `uke-sensors=0` | **不要用 sheng main（ABI v2）**；Windows 无法构建 macOS bundle；新 CDHash 必须进 trustcache |
| P1 | 音频验证 | `system_profiler SPAudioDataType` 出现设备；`log show` `ShengAudio: loaded, service connected`；`say`/`afplay`；检查 ADSP 278 s 不崩 | 若只有 "service not connected" 查版本；`audio-tone=1` 可先证内核/功放 |
| P1 | 性能 | 插电静置 20 min 后复测；换静态壁纸、关不用蓝牙；逐步 A/B `vsync=120/60`、`ca-triple-buffer=0`、去 `-v -uketextconsole/exec-log/debug` | 先测再改；8GB + 3.2K144 + Adreno 732 是上限；无 thermal cap |
| P2 | Wi‑Fi | 保持私人 MAC 关闭 + Auto-Join + 忘记重加；确认 supplicant 守护；关注 PR #4；重启后用 `ifconfig`/`airportd` 日志验证 | 自动加入已在 v1.1.0；`status 1` 是 AP 拒绝；`en0` 非 AirPort |
| P2 | 摄像头 | 内置 OV13B10/OV08D10 无 macOS 驱动 → 不承诺；可测试 USB-C UVC 外置摄像头（`UVCService`/`IOUSBHostFamily` 在 closure 中，未验证） | 内置摄像头需 CAMSS/CSI/ISP + CoreMediaIO/AVFoundation 大工程，Linux 侧也还在 bring-up |
| P3 | 上游化 | 把 v1 HAL + `audio_tool`/`audio_target`、sensors 修复、性能参数建议整理成 fork PR | 参考 `build-boot-runtime.py` 与 `sheng board.toml` |

## 7. 明确未确认/不要过度声称

- 摄像头：没有在 uke macOS 上做任何驱动尝试；“USB-C UVC 可作替代”只是基于 closure 保留 UVC/USB 主机族的**待验证假设**，不是已保证。
- 音频修复：尚未实机构建/刷入验证（本次只读）；`ShengAudio.driver` 用 Allenwdk v1 源还是 sheng v1 `763a74ecee` 需在 Mac 上编译确认（两者 ABI v1，后者与 uke `ShengAudioAbi.h`/`ShengAudioService.cpp` 内容一致；前者为 uke fork 且含 `TARGET_OS_OSX`）。
- 当前设备是否已经在 278 s 崩过 ADSP：live `log show` 中可检索到的是 12-28 启动记录；7035l 的运行期是否复发需读 UKELLOG1 或现场 `UKE ADSP` 日志确认（t5 负责）。无论如何 sensors 修复应与音频一起做。
- 性能：没有在“主动滑动/启动 App”窗口采样 `WindowServer`/GPU busy；上述为 21 min 空闲+累计 CPU 证据；`powermetrics` 在该端口是否可用未测。
- 电池健康/循环是否在 macOS 27 设置 UI 中显示：数据已在 `IOPMPowerSource`/`BatteryData`，但未 GUI 目视确认；无上游电池 UI。

## 8. 可复用文件（本次 artifacts）

- `artifacts/build-boot-runtime.py` — `TongHuaQWQ/UniXNU@macos` 构建脚本（audio 段在 264-275，trust 在 413/436）。
- `artifacts/sheng-v1/` — sheng v1（`763a74ecee`）的 `ShengAudioAbi.h`、`ShengAudioService.cpp`、`hal/ShengAudioPlugIn.c`、`hal/Info.plist`、`scripts/build-sheng-audio-hal.py`；及 v2/其他 ref 对照。
- `artifacts/sheng-ShengAudioAbi.h`、`artifacts/ShengAudioPlugIn.c`、`artifacts/ShengAudioPlugIn-Info.plist` — sheng main v2（反面样本）。
- `artifacts/list_addon_7035l.py` — 解包 7035l payload addon 40 项（证明无 audio/HAL）。
- `artifacts/core-doc-audio-porting.md` — 官方 audio porting 文档副本。
- `artifacts/sheng-board.toml` — sheng 的 `audio_tool`/`audio_target`/`audio=12` 配置参考。
- `artifacts/t6-aw-*`（t6 产出）— Allenwdk/UniXNU-uke 的 v1 HAL、Info.plist、build 脚本、addon-mount patch。
