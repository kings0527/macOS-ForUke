# t2-probe 实证报告 — uke 生产力卡点（音频 / 摄像头 / 电池 / 性能 / Wi‑Fi 自动加入）

时间：2026-12-31 18:06–18:25 CST；设备：uke（SM7675，8G+128G），SSH 只读探测 `uke@192.168.0.76`（key `D:\mipad\tools\ssh\uke_ed25519`，sudo 密码 uke1234），当前 7035l，uptime 16–24 min。
本报告只读：未改设备文件、未刷机、未重启、未写 sysctl。所有 live 命令均为只读；raw 输出保存在本目录 `dmesg-live-7035l.txt`、以及各条命令引用。

---

## 0. 结论速览

| 卡点 | 根因（证据等级） | 最小修复 | 预期 |
|---|---|---|---|
| **音频完全无声** | **用户态 CoreAudio HAL 驱动包缺失**（live 已证实：`/Library/Audio/Plug-Ins/HAL` 只有 stock `ParrotAudioPlugin.driver`；`ShengAudio` IOKit 服务已发布且 `NativeSandboxGrantProcess` 已含 `coreaudiod,com.apple.audio.Core-Audio-Driver-Service.helper`，但 `ShengAudioUserClient=0`；`system_profiler SPAudioDataType` 0 设备）。内核 ADSP/TDM/功放路径在 7035k/7035l 日志里是成功的（`fs19xx found=4`、`TDM graphs opened & mapped`、`ShengAudio service published`）。 | 用 **ABI v1** 的 `hal/ShengAudioPlugIn.c`（Allenwdk/UniXNU-uke @84197ad 或 sheng v1 `763a74ecee`；**不要用 sheng main v2**）+ `build-sheng-audio-hal.py` 在 Mac/CI 编译 `ShengAudio.driver`（macOS target `arm64e-apple-macos27.0`）；把 bundle 放进 boot addon 的 `Library/Audio/Plug-Ins/HAL/`，可执行文件 CDHash 加入 `kernel.macho.trustcache`；`killall coreaudiod`。本机**无 CLT/SDK**（实测 `xcrun` 报 No developer tools、`/Library/Developer/CommandLineTools/SDKs` 不存在），不能在平板上直接编。 | `ps` 出现 `com.apple.audio.Core-Audio-Driver-Service.helper`；`log show` 出现 `ShengAudio: loaded, service connected`；`system_profiler SPAudioDataType` 出现 ShengAudio 设备（2ch 输出/1ch 输入）；`say`/`afplay` 出声。 |
| **摄像头没有** | **完全未支持**（live：`system_profiler SPCameraDataType` 空、ioreg 无 AppleCamera/CAMSS/CSIPHY 节点；repo 中 dts/proprietary-files/defconfig/board.toml/package 均无 camera/ISP/CSI 代码；上游 uke 文档无 camera 支持）。硬件：后摄 **OV13B10**（13MP，1/3.06"，CCI0 master1 0x10 → CSIPHY1），前摄 **OV08D10**（8MP，1/4"，QUPv3 i2c@880000 0x10 → CSIPHY4）；有 Linux mainline 传感器驱动与 `CAMERA_ICP.mbn` 固件依赖，但 macOS 侧无 CAMSS/IFE/ICP/MediaCapture/AVFoundation 栈。 | 不能靠装 userland 解决；需新端口：SM7675 CAMSS/CSIPHY/CCI + OV13B10/OV08D10 传感器 + 时钟/电源/GPIO + ICP 固件 + macOS MediaCapture（AVFoundation）路径。外部先例 `WQSQW/UniXNU-dby_w09` 也只有 **测试图** `H6ISP.mediacapture`（`DbyCameraProvider/DbyCameraPattern`，README 写 camera "not started"）。 | 不承诺内置摄像头。可另测 USB‑C UVC 摄像头（未验证，见 §2.4）。 |
| **电池管理** | 内核数据层已完整（live：`ShengBattery` IOPMPowerSource + `AppleSmartBatteryPack`；`pmset -g batt` 17% charging 1:02；`BatteryData` 有 CycleCount=25 / DesignCapacity=8850 / StateOfHealth=100 / Health=Good / 41.0 ℃ / 7133 mA；`AdapterDetails` 显示 MI FC2.0 34 W / 33 W max / PdVerified / FastChargeActive）。**缺**：① 充电限制不持久（无 LaunchDaemon/App；`kern.unixnu_charge_limit` 默认 100，重启/ADSP 重连即回默认）；② **发现内核 bug：`ShengBattery.cpp` 在 `up && !wasUp` 且 ADSP generation 变化时 `sheng_battmgr_init()` 把 `charge_limit_pct` 清零却未重下 `set_charge_limit()` ⇒ 实测 `ChargeLimitPct=0`/`SmartChgRaw=0` 而 sysctl 读 100，默认 100% 停微充与用户设的 80% 在重连后都可能失效**；③ `pmset` 电源策略 `displaysleep=0/sleep=0`（autologin unlock.sh 关了休眠/屏保，powerd 持 `PreventUserIdleSystemSleep`）→ 电池常亮耗电；④ `system_profiler SPBatteryDataType` 空（`ErrorCondition=CommunicationError`、`BatteryDataStale=Yes` 被观测到）；⑤ 无上游电池用户态/菜单栏/系统设置集成（Updater 无电池组件，userland-components 无 battery）。 | P0：墙充（34 W MI FC2.0，实测 7.1 A/41 ℃ 正常）+ 保持 >20%，别用 PC USB SDP 2 W；防低电 Fastboot 陷阱（issue #2）。P1：addon/Data 加 `org.unixnu.charge-limit` LaunchDaemon 周期（如 60 s）写 `sysctl -w kern.unixnu_charge_limit=80`（因 setter 每次置 `gChargeLimitDirty`，可绕过重连清零）；或修内核在 line ~824 init 后补 `set_charge_limit()` 再编译。P2：`sudo pmset -a displaysleep 5`（必要时 battery 下 sleep）；P3：健康/循环/限制 UI → 用 `pmset`/`ioreg` 或移植 `piano-status` 菜单栏 App（需适配 ShengBattery，不是现成 uke 组件）。 | 写 80 后：内核日志 `UKE BATTERY: charge_limit updated -> 80%`，ioreg `ChargeLimitPct=80`；到 80% 时 `smart=0x1/80`、`SmartChgRaw=1`、停充转旁路；掉电重连后若 `ChargeLimitPct` 回 0 即命中上述 bug。 |
| **整体卡顿** | 7035l 当前**不是持续卡死**：uptime 20 min 时 load 1.14/2.54/6.22（1 m 从 8–30 衰减到 ~1），CPU 96% idle，WindowServer/Safari/Dock/Finder 0.0%，`memory_pressure -Q` 64% free，swap 1024 M/216 M used，GPU DCVS 500 MHz busy 0%、无 therm cap；**`mdutil -s /` = "Indexing disabled"**（mds/mds_stores 0.2–0.6%）→ 当前不是 Spotlight 索引。首启 5–10 min 的 load 8–30 是启动服务/图标缓存/首启 Safari/BT 初始化等瞬态；7035e 的 WS 61%/128 s 在 7035l 未复现。剩余可见成本：`bluetoothd` 4.5–10% CPU（`bluetooth=1`，19 min 累计 1:36 CPU）、kernel_task 3.7%；8 GB 空闲 unused 仅 70–140 M（正常缓存表现，pressure 64% free），重载多任务/大 Safari 页会进 swap（仅 1 GB swapfile）。 | P0：插电静置 15–20 min 后再评；别在启动 5 min 内开 Safari/多 App。P1：不用蓝牙就把 args `bluetooth=1` 去掉/改 0（预计省 4.5–10% CPU）；`mdutil` 已关不用动；保留当前 GPU V2/args（`gpu-metal=2 gpu-power=9 gpu-dcvs=1 gpu-preempt=2 fb-gpu=1 ca-triple-buffer=1 vsync=144 cpufreq=4 edge-prime-cpu=7 uke-stall-off=1 timebase-hz=24000000 gpu-bundle-system=0`），**不要**在 128 GB UFS 3.1 上打开 MCQ（当前 `native-ufs-mcq=0` 正确）。P2：复现“慢”时抓 `top`/`vm_stat`/`memory_pressure -Q`/`sample WindowServer`/`sysctl kern.unixnu_gpu_dcvs kern.unixnu_disp_rej`；若 WS 高/GPU busy 不升 → GPU 驱动瓶颈；若 pressure 低、swap 涨 → 8 GB 内存上限。P3：若需再压，A/B 试 `vsync=120`、`ca-triple-buffer=0`、去掉 `-v -uketextconsole`/`exec-log=1`，必须前后实测。 | 20 min 后 idle CPU >90%、load1 <2、WS ≈0%；若复现时仍满负载再按 P2 定位。8 GB + 3.2K@144 Hz + Adreno 732 是硬上限。 |
| **Wi‑Fi 重启不自动连** | 本次开机 airportd 在 01:50:35 明确报 `AUTO-JOIN: No configured known networks...`、`autoJoinNotAllowedReason=33 / EmptyKnownNetworksList`；当时 `com.apple.wifi.known-networks.plist` 无 iHangZhou。用户手动经 Wi‑Fi 菜单重连后，该 plist 已写入 iHangZhou（`AddReason=WiFi Menu`、`PrivateMACAddressModeUserSetting=off`、`SystemMode=true`、`CachedPrivateMACAddress=9a:c8:3f:ca:02:f1`；文件 mtime 02:04，root 600）。更早一次会话日志显示已知网络时 airportd 仍标 `DeferredTKIP`（wpa2-personal-mixed 的可延迟项）并仅做 retry。`/var/log/unixnu-wifi.log` 的 180 B 报错是 Dec 28 21:07 的旧记录；当前 supplicant 进程在跑，`wpa_supplicant.conf` 只有 `ap_scan=1`（凭据由 native control channel/airportd/System keychain 管理；System.keychain 里有 iHangZhou AirPort 密码项）。 | 保持：私人 MAC **Off**（系统设置 0 + 该网络 UserSetting off）、Wi‑Fi Auto‑Join 开启、supplicant LaunchDaemon 保留、别手改 `wpa_supplicant.conf`；加网后等 30 s 并**用 `sudo shutdown -r now` 正常重启**（不要硬复位，避免 cfprefsd 未落盘）；重启前 `sudo plutil -p /Library/Preferences/com.apple.wifi.known-networks.plist` 确认 iHangZhou 存在；路由器若可改，把加密改成 **WPA2‑PSK AES/CCMP‑only**（避开 mixed/TKIP 的 `DeferredTKIP`）。重启后看 airportd 是否 `Known network 'wifi.network.ssid.iHangZhou'` 且 `assoc=...(auto)`。 | 本次已保存 known‑networks；**下次重启是决定性验证**（只读限制未重启）。若仍 empty：先查 mtime/内容与 airportd 日志；再考虑 fallback root LaunchDaemon 用 System keychain 取密码调 `networksetup -setairportnetwork en0`（未验证 en0 是否可用，先手测）；PR #4（open，11ax 链路状态 + 抑制链路上后重复 DriverAvailable）合并后升级可减少重评估。 |

---

## 1. 音频：为什么无声，以及怎么修

### 1.1 Live 证据（2026-12-31 02:07–02:16 PST，7035l，uptime 11–20 min）
- `system_profiler SPAudioDataType` → `Audio: Devices:`（空）。不是静音/音量：CoreAudio 层零设备。
- `ps aux | grep -E 'coreaudio|audio'`：`/usr/sbin/coreaudiod`（pid 290，_coreaudiod）在跑；`com.apple.audio.DriverHelper.xpc` 在跑；**没有** `com.apple.audio.Core-Audio-Driver-Service.helper`。
- `/Library/Audio/Plug-Ins/HAL/` → 只有 `ParrotAudioPlugin.driver`（stock，Oct 31）。`/System/Library/Audio/Plug-Ins/HAL/` 是 11 个 stock driver（AirPlay、BTAudioHALPlugin 等），**无 ShengAudio.driver**。
- `ioreg -l -w0 -rn ShengAudio`：节点 `ShengAudio` 已注册（`<class ShengAudio, id 0x1000001ee, registered, matched, active>`），属性：
  - `"NativeSandboxGrantProcess" = "coreaudiod,com.apple.audio.Core-Audio-Driver-Service.helper"`（内核已为 macOS HAL 的 helper 放行）
  - `"IOUserClientClass" = "ShengAudioUserClient"`
  - IOKitDiagnostics 类计数：`"ShengAudioUserClient"=0`（无人打开服务）；`"ShengAudio"=1`。
- `cat /private/var/ngpu/etc/wifi/...` 无关；音频侧 `ShengAudio` 服务日志在 7035k 解码日志：`UKE AUDIO: fs19xx found=4 ...`、`UKE AUDIO: TDM graphs opened & mapped handle=0xb0beab58`、`UKE MIC: WCD939x ready dev=1 id=0223 ...`、`UKE AUDIO: ShengAudio service published, entering serve loop`（`D:\mipad\logs\clean-boot-7035k.log:12,257,259,260`）。ADSP 在 36.235 s `PAS ready 366 ms`，通道 IPCRTR/fastrpcglink/adsp_apps up（同日志 211–216 行）。
  - 注：`dmesg` 现在读到的 1499 行是 `kern.msgbuf` 近期 ring（被 tcp/exec-log 等刷掉），不含开机 UKE 行；见 `artifacts/dmesg-live-7035l.txt`。开机音频证据以 7035k 解码日志 + 当前 IOKit 节点为准。

### 1.2 源码/上游证据
- `D:\mipad\gh-repos\UniXNU-uke-macOS\package\ShengAudioAbi.h`：`SHENG_AUDIO_VERSION 1`，48 kHz、2ch out / 1ch in、`SHENG_AUDIO_CLASS "ShengAudio"`；注释明确“the audio server plug-in that iOS loads (`hal/ShengAudioPlugIn.c`)，the plug-in opens the service, maps three memory types…”。`ShengAudioService.cpp` 在 macOS 分支设置 `NativeSandboxGrantProcess` 给 `com.apple.audio.Core-Audio-Driver-Service.helper`（`package/ShengAudioService.cpp:78-81` 附近）。
- 当前 repo（087311a）**没有 `hal/` 目录**（`gh api repos/TongHuaQWQ/UniXNU-uke-macOS/contents/hal` → 404），没有 `scripts/build-sheng-audio-hal.py`（git grep 0 命中；`scripts/` 无音频脚本）。`userland-components.json` 与 `ota-changelog.json` 均无 audio/HAL 条目；7035l addon 40 项亦无 audio（t3-seam 解包，见其报告）。
- 旧 uke 仓库 **`Allenwdk/UniXNU-uke`（main, @84197ad）** 有完整 v1 音频用户态：
  - `hal/ShengAudioPlugIn.c` 46,547 B（本目录 `hal-Allenwdk-ShengAudioPlugIn.c`；含 `TARGET_OS_OSX` 分支，macOS 下 `setHostClock()` 直接 `host_clock_result=-2` 不重写签名的 CoreAudio 常量；`connectService()` 用 `IOServiceMatching("ShengAudio")`、map control/out/in 三块、校验 magic/version）
  - `hal/Info.plist`（`org.unixnu.sheng.audio`，executable `ShengAudio`，`CFPlugInTypes` HAL 驱动 UUID）
  - `scripts/build-sheng-audio-hal.py`（本目录 `build-sheng-audio-hal-Allenwdk.py`）：`python3 scripts/build-sheng-audio-hal.py OUTDIR arm64e-apple-macos27.0` → `OUTDIR/ShengAudio.driver`（`Contents/Info.plist` + `Contents/MacOS/ShengAudio`，`codesign --force --sign - --pagesize 4096 --identifier org.unixnu.sheng.audio`）+ `trust.json`（可执行文件 CDHash，“for the owner trust cache”）。
  - **ABI 一致性**：Allenwdk `package/ShengAudioAbi.h` 与当前 uke `package/ShengAudioAbi.h` 逐字节相同（本目录 `ShengAudioAbi-Allenwdk.h`，`Compare-Object` 无差异）。
  - **重要版本警告**（t3-seam 独立验证）：`UniXNU/UniXNU-sheng` main 已是 ABI v2，其 `hal/ShengAudioPlugIn.c` 以 `c->version != SHENG_AUDIO_VERSION(2)` 拒绝 v1 → 编译 main 会 `ShengAudio: loaded, service not connected`。必须用 v1 源（Allenwdk @84197ad 或 sheng v1 `763a74ecee`）；v2 的反面样本见本目录 `ShengAudioPlugIn.c`（55,983 B）/`sheng-ShengAudioAbi.h`。
- 上游 core 文档 `UniXNU/UniXNU:docs/porting/audio.md` §4（本目录 `core-doc-audio-porting.md`）：
  > On `macos-27.3-26C5035r`, set `payload.runtime.audio_target = "arm64e-apple-macos27.0"` in `board.toml`. The runtime builder compiles the CoreAudio HAL driver bundle and stages it into `/Library/Audio/Plug-Ins/HAL` via the boot addon, while preserving `BTAudioHALPlugin.driver` for Bluetooth audio routing.
  `build-boot-runtime.py` 实际逻辑（本目录 `core-build-boot-runtime.py`）：`if request.get('audio_tool'): run(python, device/audio_tool, work/audio, audio_target); prefix = 'Library/Audio/Plug-Ins/HAL' if target == 'macos27' else 'audio'; bundles += [prefix/driver, audio/driver]; addon-add-dir.py candidate combined ...`；仅当 board.toml `[payload.runtime]` 有 `audio_tool`/`audio_target` 时才走。
- uke-macOS `board.toml [payload.runtime]` 当前只有：`tool="scripts/build-boot-runtime.py"`, `target="macos27"`, `build="26C5035r"`, `data_gib=192`, `skip_setup=false`, `trust_components=[...]`, `bluetooth_tool="scripts/build-bluetooth-userspace.py"`, `bluetooth_target="macos27"`, `enabled=false` —— **没有 `audio_tool` / `audio_target`**。根因闭环：fork 丢了 `hal/` + 没配 audio_target，boot addon 不携带 HAL；当前 root（12-25 stock 26C5035r）+ 7035l addon 也都没有 HAL → 无声。README 的 “Audio Hardware-verified” 对应 Allenwdk/其他 seed 的构建，不是当前这套 root/addon。

### 1.3 修复路径（按可执行性）
**前提**：编译要在 macOS + Xcode SDK（`xcrun --sdk macosx`）上做；当前平板无 CLT/SDK（实测 `/usr/bin/clang` 是 stub，`xcrun --sdk macosx --show-sdk-path` 报 No developer tools；`/Library/Developer/CommandLineTools` 存在但无 `SDKs/`），Windows 主机也无 macOS SDK。因此需 **Mac 或 GitHub Actions macOS runner**（用户已有 fork `kings0527/uke-macos-build` 与 gh 登录）。

**路径 A（上游正规，改 fork + 重建 boot runtime/addon，推荐长期）**
1. 把 `Allenwdk/UniXNU-uke`（@84197ad）的 `hal/`（`ShengAudioPlugIn.c`, `Info.plist`）与 `scripts/build-sheng-audio-hal.py` 复制进 `UniXNU-uke-macOS`（或从 sheng v1 `763a74ecee` 取，保持 v1）。
2. 在 `board.toml [payload.runtime]` 加：`audio_target = "arm64e-apple-macos27.0"`（若 core 版本要求显式 tool：`audio_tool = "scripts/build-sheng-audio-hal.py"`；`core-build-boot-runtime.py` 读到 `audio_tool` 即执行，默认 driver 名 `ShengAudio.driver`）。
3. 重新生成 boot addon / `vendor_boot`（`build-boot-runtime.py` 的 GPU addon 段会编译 HAL、`addon-add-dir.py` 把 `Library/Audio/Plug-Ins/HAL/ShengAudio.driver/{Contents/Info.plist,Contents/MacOS/ShengAudio}` 打进 addon，并把 executable CDHash 加入 owner trust；`addon-add-dir.py` 只存文件，目录由内核/挂载创建；文件 0755/0644 自动按可执行位）。
4. 刷入对应 `vendor_boot`（保持现有 boot/kernel/Data；或按当前打包链 `make_vendor_boot.py` 重封），重启。

**路径 B（最小改动，沿用 7035l 镜像链，需先在 Mac/CI 编出 bundle）**
1. 在 Mac 上：`git clone --depth 1 https://github.com/Allenwdk/UniXNU-uke`（@84197ad）；`python3 scripts/build-sheng-audio-hal.py out arm64e-apple-macos27.0` → `out/ShengAudio.driver` + `out/trust.json`（记下 `cdhash`）。`codesign --verify --strict out/ShengAudio.driver` 应过。
2. 把 `ShengAudio.driver/Contents/Info.plist`、`.../Contents/MacOS/ShengAudio` 两个文件追加到 7035l `kernel.macho.gpuaddon`（addon 格式：`NGPUADD2`，24 B 头 + 每项 `<IIQQ>` (name_len, mode, size, packed) + 名称 NUL 填充 8 + zlib 数据填充 8；名字 `Library/Audio/Plug-Ins/HAL/ShengAudio.driver/Contents/Info.plist` / `.../Contents/MacOS/ShengAudio`（后者 74 字符 ≤160）；mode 0644/0755；见 `tools/make_7035k_ssh.py` 的 `read_addon/pack_addon` 与 core `core-addon-add-dir.py`）。
3. 把 `ShengAudio` 可执行文件 CDHash 追加进 `kernel.macho.trustcache` 的 owner 段（seg3，`02000000`，排序记录；参照 `tools/wifi-fix/build_candidate.py` 对 supplicant CDHash 54313832… 的追加，以及 `hal-Allenwdk-*` build 输出的 `trust.json`）。**是否必须**：上游 7035h 给 wpa_supplicant 加过 CDHash；`build-sheng-audio-hal.py` 明确输出 `trust.json` “for the owner trust cache”，且 HAL 由 `coreaudiod` 的 helper 进程加载，按上游要求加，避免 AMFI 杀 helper。
4. 用 `tools/make_vendor_boot.py` 以 stock `vendor_boot_a` 重封（同 `make_7035l_bt.py`），刷 `vendor_boot_a`；保持 args 不变（`timebase-hz=24000000` 已含，全部 1009 B）。`adsp=2`、`battery=1`、`gpu-addon=1` 已含。
5. 重启后 `sudo killall coreaudiod`（或等 launchd 重启 coreaudiod；HAL 目录扫描发生在 coreaudiod 启动/加载）。

**不建议**：只用 `say`/`afplay` 去“测试”而没装 HAL（t4 观察到无插件时 `say`/`afplay` 会挂起并把 coreaudiod 转起来，需 `kill` 清理；本次我未运行）。

### 1.4 验证命令与期望
```sh
# 1) bundle 与信任（装后）
codesign --verify --strict --verbose=2 /Library/Audio/Plug-Ins/HAL/ShengAudio.driver
ls -la /Library/Audio/Plug-Ins/HAL/ShengAudio.driver/Contents/MacOS/
# 2) 重启 coreaudiod 并确认 helper 起来
sudo killall coreaudiod; sleep 3
ps aux | grep -E 'coreaudiod|Core-Audio-Driver-Service' | grep -v grep
# 3) 设备枚举：应出现 ShengAudio（2ch 输出 + 1ch 输入）
system_profiler SPAudioDataType
# 4) plug-in 日志：应出现 "ShengAudio: loaded, service connected"（不是 not connected）
log show --last 3m --style compact --predicate 'eventMessage CONTAINS "ShengAudio"'
# 5) 内核侧：ShengAudio 服务 + 用户客户端已打开（unified log 没有 UKE 行，看 console/dmesg 或 IOKit 计数）
ioreg -l -w0 -rn ShengAudio | grep -E 'NativeSandboxGrantProcess|IOUserClientClass'
# 6) 实际发声（先 say，再 afplay）
say -v Tingting '测试音频' ; afplay /System/Library/Sounds/Glass.aiff
# 7) 麦克风（输入）：system_profiler SPAudioDataType 输入流可见，系统设置→声音→输入电平
```
- 失败分支：`log show ... "ShengAudio"` 只有 `loaded, service not connected` → 用了 v2 HAL/ABI 不匹配（必须 v1）；完全无 `ShengAudio` 日志 → helper 没加载 bundle（缺 trustcache 被 AMFI 杀 / bundle 结构或签名不对 / 不在 `/Library/Audio/Plug-Ins/HAL` / coreaudiod 未重启）；`system_profiler` 有设备但无声 → 看内核 `UKE AUDIO` 与 `ShengBattery` 争用 ADSP、`audio-tone=1` 可先证明内核/功放（bootarg，需 ≥1）；`out_late`/underrun 或爆音 → 确认 `timebase-hz=24000000`（已有；HAL macOS 分支不重写 24 MHz 常量，依赖该 bootarg；core 文档明确“要么 timebase-hz=24000000，要么做时钟修正”）。
- 关联：ADSP 在 278 s 的 `stage=11`/sensors 崩溃（t5-scout breach）会 reset DSP，影响播放；修 sensors pack 或 `uke-sensors=0`（见 t5）应与音频一起做；否则即使装了 HAL，DSP 崩溃后也会断声/重连。

---

## 2. 摄像头：完全未支持，工作量评估

### 2.1 Live 与 repo
- `system_profiler SPCameraDataType` → 空；`ioreg | grep -i 'AppleCamera|AVCapture|ISP|CSIPHY|CAMSS|camera'` 无节点。
- repo `UniXNU-uke-macOS@087311a`：`dts/*.dts` 无 camera/camss/csiphy/cci/ov13/ov08 节点；`proprietary-files.txt` 只有 GPU 三件套、Novatek 触摸固件、trustcache、uefiplat.cfg；`configs/uke-macos_defconfig` 无 CAM/ISP；`board.toml` prelink roots 无 camera 驱动；`package/` 无 camera 目录；`userland-components.json`/OTA 无 camera。上游 core `docs/devices/uke.md`（127 KB，本目录 `core-doc-devices-uke.md`）Audio 有 `implemented` 段，**无 Camera 段**；CM 只把他当游戏内“camera”提及，不是摄像头驱动。

### 2.2 硬件（来自上游 Linux bring-up issue，外部证据）
`linuxgamer/uke-linux-hardware-support` issue #1 “Hardware topology: OV13B10 (rear) & OV08D10 (front) sensors…”（https://github.com/linuxgamer/uke-linux-hardware-support/issues/1）：
- 后摄：`o82_ofilm_ov13b10_wide_i`，**OV13B10**，chip id `0x0d42`，`cam_cci0@ac15000` master 1（7-bit `0x10`），`csiphy1@ace6000` D-PHY；MCLK0 = GPIO 64 @19.2 MHz；reset GPIO 14（低有效）；AVDD 2.8 V GPIO 79；DVDD 1.2 V `pmr735a_l6`；DOVDD 1.8 V `pmxr2230_l20`；VAF 2.8 V `pmxr2230_l14`。
- 前摄：`o82_aac_ov08d10_front_i`，**OV08D10**，chip id `0x5647`，`qupv3_se8_i2c` / `i2c@880000`（`0x10`, 400 kHz），`csiphy4@acec000` D-PHY；MCLK4 = GPIO 68；reset GPIO 3；AVDD 2.8 V GPIO 160；DVDD 1.2 V `pm_v6c_l3`；DOVDD 1.8 V `pmxr2230_l20`；EEPROM `0x51`。
- 固件依赖：`qcom-camss` 需 `CAMERA_ICP.mbn`/`CAMERA_ICP.elf`（从 stock vendor/odm 提取）。Linux mainline 已有 `ov13b10`/`ov08d10` V4L2 驱动（传感器初始化序列可参考），但 **macOS 侧无任何移植**。

### 2.3 上游先例与工作量
- 其他 UniXNU 设备（`WQSQW/UniXNU-dby_w09`）有 camera 实验：`package/DbyCamera/ios/DbyCameraProvider.m` + `DbyCameraPattern.c` + `scripts/build-dby-camera-plugin.py` 编译 `H6ISP.mediacapture`（一个 **测试图** provider，`Dby Camera Test Pattern`），注入 Data `/private/var/ngpu/mediacapture/` 并加 trusted CDHash；README 仍写 “Audio, network, camera | not started”。这说明连“测试图 + CoreMediaIO 插件”都需专门框架，真传感器链路（CSI→ISP→AVFoundation）远未完成。
- 要在 uke 上做内置摄像头，需要：
  1) 内核：SM7675 CAMSS/IFE（VFE）、CSIPHY1/4、CCI0/QUPv3 I2C、GDSC/时钟/电源/GPIO/reset、ICP 固件加载与 ADSP/ISP 通信；dts + prelink closure + 固件；
  2) 传感器：OV13B10/OV08D10 上电时序/寄存器初始化/流控（可借 Linux 驱动）；双摄/EEPROM/对焦（VAF）；
  3) macOS 用户态：`H6ISP.mediacapture` 风格 MediaCapture/AVFoundation provider（或 AppleCamera/AppleH13CamIn 类设备驱动），加 trustcache/Data 注入，或自写 CoreMediaIO 插件桥接实际帧；
  4) 密码学/签名/固件：ICP 固件通常签名校验，需原厂固件与可能的 ADSP 权限；无公开 uke 实现/PR。
- 估计：这不是“补一个 plist/daemon”，而是独立的摄像头 bring-up 项目，最小可用（预览/拍照）也要数周–数月量级；无上游分支/PR 可 cherry-pick。**结论：当前内置摄像头明确不支持，不能承诺短期可用。**
- 2.4 备选（未验证）：USB‑C UVC 摄像头。macOS 自带 `UVCService`/USB 主机栈在 closure 中（t3 备注；未在 uke 实测），理论上接 UVC webcam 可能被 `system_profiler SPCameraDataType` 识别；需要真的硬件测试。若用户有 UVC 摄像头，可作为“视频会议”临时方案先试，但不等于内置摄像头驱动。

---

## 3. 电池：完整管理的差距与最小方案

### 3.1 Live（7035l，02:07–02:16 PST，uptime 11–20 min）
- `pmset -g batt`：`Now drawing from 'AC Power'`；`-InternalBattery-0 (id=7340131) 17%; charging; 1:02 remaining present: true`（12% 是更早读数，现 17% 上升中）。
- `ioreg -rc ShengBattery`（完整属性见 `artifacts/live-battery-t4.txt`）：
  - `CurrentCapacity=17`，`MaxCapacity=100`，`DesignCapacity=8850`，`AppleRawCurrentCapacity=1430`，`StateOfHealth=100`，`BatteryHealth=Good`，`Health=Good`，`CycleCount=25`，`DesignCycleCount9C=1000`，`Temperature=4100`（41.0 ℃），`Voltage=3883`，`Amperage=7133`，`InstantAmperage=7133`，`IsCharging=Yes`，`ExternalConnected=Yes`，`FullyCharged=No`，`BatteryAuthentic=Yes`，`MaxChargeCurrent=7900`，`ChargeType=Fast`，`ThermalLevel=0`，`Manufacturer=Xiaomi`，`DeviceName=BP4Y`，`Battery Serial=UKE-SM7675-8850`。
  - `BatteryData = {"AppleRawMaxCapacity"=8850,"Serial"="UKE-SM7675-8850","WeightedRa"=(58),"SocDecimal"=0,"Voltage"=3883,"Health"="Good","CycleCount"=25,"StateOfCharge"=17,"DesignCapacity"=8850,"NominalChargeCapacity"=8850,"Qmax"=(8850),"StateOfHealth"=100,"Battery Serial"="UKE-SM7675-8850","MaxCapacity"=100,"PermanentFailureStatus"=0,"CellVoltage"=(3883),"Authentic"=Yes}`
  - `AdapterDetails = {"MaxVoltage"=9620,"Watts"=34,"InputCurrentLimit"=4000,"Description"="MI FC2.0","Name"="34W MI FC2.0 Charger","Current"=78,"PdVerified"=Yes,"LiveWatts"=34,"ChargePumpVoltage"=8749,"MaxCurrent"=4000,"AdapterVoltage"=8787,"MaxWatts"=33,"ChargePumpCurrent"=3866,"AdapterID"=42357,"IsWireless"=No,"FastChargeActive"=Yes,"Manufacturer"="Xiaomi"}` → **墙充 34 W MI FC2.0 正常快充**（PC USB 只有 SDP 2 W，之前 4–12% 是这个原因；非充电故障）。
  - **异常**：`BatteryDataStale=Yes`、`ErrorCondition="CommunicationError"`、`MaxErr=1`；`SmartChgRaw=0`、`ChargeLimitPct=0`，而 `sysctl kern.unixnu_charge_limit: 100`。
- `system_profiler SPBatteryDataType -json` → `{"SPBatteryDataType":[]}`（空）；`pmset` 与 ioreg 正常。
- `pmset -g custom`：Battery/AC 均 `displaysleep 0`、`sleep 0`、`disksleep 0`、`lowpowermode 0`、`powernap 1`、`standby 1`；`pmset -g assertions`：`PreventUserIdleSystemSleep=1`，pid 112 powerd “Powerd - Prevent sleep while display is on”，WindowServer `UserIsActive` 由 HID tickle；→ 屏幕永不熄、系统不睡（autologin `unlock.sh` 明确 “disables screensaver lock and sleep”，见 `tools/autologin-fix/README.md`）。
- `/usr/local/bin` 不存在；`/Applications/UniXNU Updater.app` 不存在；`/Library/Application Support/UniXNUUpdater` 不存在 → 无 Updater/无 battery userland。`userland-components.json` 无 battery 项；`UniXNU-Updater` README 无电池/充电功能。→ **“电池管理用户态”上游没有现成 uke 组件**。

### 3.2 源码发现的充电限制 bug（重要）
- `package/ShengBattery.cpp`：
  - line 73：`volatile uint32_t gChargeLimitPct = 100;`（commit `1dae483e` 12-29 “default hardware bypass charge limit to 100% (stop trickle charging when full)” 把默认从 0 改成 100）。
  - line 1038–1051：`startBattery()` `sheng_battmgr_init(&bm); ... chargeLimit=100; ... sheng_battmgr_set_charge_limit(&bm, gChargeLimitPct)`（启动时设为 100）。
  - line 820–831：每次 `up && !wasUp` 且 `sheng_adsp_generation() != transportGeneration` 时：`sheng_battmgr_init(&self->bm)`（`ShengBattmgr.c` 里 `for(i<sizeof *b) ((uint8_t*)b)[i]=0` **全清零**）→ 重新设 `sdp_limit_ua`/`fastchg_enabled`/`auth`，**没有重新调用 `sheng_battmgr_set_charge_limit()`**。之后只有 line 846 `gChargeLimitDirty` 被置位（用户写 sysctl，`uke_battery_set_charge_limit` 总会 `gChargeLimitDirty=1` 并 poke inbox）才会重下。
  - `charge_limit_pct` 被清零后，`updateStatus()` 写 `number("ChargeLimitPct", bm.charge_limit_pct)` → IOReg 0；`check_charger_control` 里 `< MIN(60)` → `want_hold=0`，于是默认 100%（以及用户设的 80%）在 ADSP generation 变化/重连后都失效，直到再次写 sysctl。**当前实机 `ChargeLimitPct=0` 与 `kern.unixnu_charge_limit=100` 的矛盾正好对上这条路径**（首次 up 时 generation 0→当前值即触发 init；或 278 s sensors/ADSP reset 触发）。
- 语义（`ShengBattmgr.c:157-232`、`ShengBattmgr.h:25-27`）：`0 = off`；`60..100 = stop charging & bypass at pct`（硬件 `XM_PROP_NIGHT_CHARGING 0x37`，`SMART_CHG` 0x90 状态），`2%` 滞回（≥limit 停充，≤limit−2 恢复）；`0` 或 `<60` 视为 off。sysctl 仅 root；`0` 或 `60..100`，其余 `EINVAL`（`UkeDpu9Sysctl.c` `uke_charge_limit_sysctl`）；bootarg `charge-limit=<n>` 也可（`startBattery`），但当前 args 1009 B / 上限 1023 B，直接加 ` charge-limit=80`（15 B）会超 1023，需删别的参数或走 LaunchDaemon。
- 修复建议（上游/自己编译内核）：在 `ShengBattery.cpp` 的 `up && !wasUp` + generation 变化分支 `sheng_battmgr_init()` 之后，补一行 `sheng_battmgr_set_charge_limit(&self->bm, __atomic_load_n(&gChargeLimitPct, __ATOMIC_ACQUIRE));`（`channelLost` 分支 line 807–810 已有，照抄即可）。否则任何“限制持久化”在高负载/ADSP 重连后都会丢。

### 3.3 最小完整管理方案（不刷机为先，可后续合入 addon/内核）
**P0 安全（现在）**
- 正在用原装/33 W+ 墙充（当前 MI FC2.0 34 W，7133 mA，41 ℃，ThermalLevel 0；`pmset` 1:02 到满）→ 保持，别换回 PC USB（SDP 2 W 会掉电）。当前 17%，先充到 ≥30–40% 再做大负载/重启/刷机。
- 低电 Fastboot 陷阱（上游 issue #2，本目录引用）：A 槽 retry 耗尽后 ABL 进 Fastboot 只 ~0.3 A / 1.5 W、越充越掉；恢复需原厂 `boot`+`vendor_boot`（或 recovery/charger），不要等电池耗尽。`fastboot getvar battery-soc-ok`=yes 且 voltage ≥3500 mV 再刷；尽量别在 <20% 时硬复位/切槽。避免边 41 ℃+ 高负载边快充（热保护/降流）。

**P1 充电限制持久化 + 绕过重连清零 bug（zero-rebuild 方案）**
1. 根 LaunchDaemon 周期写 sysctl（`uke_battery_set_charge_limit` 每次置 dirty，重连后一轮内恢复）：
   - `/Library/Application Support/UniXNU/Battery/charge-limit.sh`（0755）
     ```sh
     #!/bin/sh
     /usr/sbin/sysctl -w kern.unixnu_charge_limit=80 >/dev/null 2>&1 || exit 0
     ```
   - `/Library/LaunchDaemons/org.unixnu.charge-limit.plist`（0644）：
     ```xml
     <?xml version="1.0" encoding="UTF-8"?>
     <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
     <plist version="1.0"><dict>
       <key>Label</key><string>org.unixnu.charge-limit</string>
       <key>ProgramArguments</key><array><string>/bin/sh</string><string>/Library/Application Support/UniXNU/Battery/charge-limit.sh</string></array>
       <key>RunAtLoad</key><true/>
       <key>StartInterval</key><integer>60</integer>
       <key>UserName</key><string>root</string>
     </dict></plist>
     ```
   - 交付：放进 addon（`Library/LaunchDaemons/...` + `Library/Application Support/...`，非 Mach-O 无需 trustcache，仿 `toolkit/make_7035k_ssh.py`/`make_7035l_bt.py` 重打包），或直接写 Data `/Library/...`（Data 持久，但 data-reset 丢；建议 addon 固化）。
   - 立即手测（只写 sysctl，安全；当前 17% <60 不会触发 hold）：
     ```sh
     sudo sysctl -w kern.unixnu_charge_limit=80
     sysctl kern.unixnu_charge_limit           # 80
     ioreg -l -w0 -rc ShengBattery | grep -E 'ChargeLimitPct|SmartChgRaw'
     # 期望 ChargeLimitPct=80, SmartChgRaw=0（未到 80% 前不 hold）；内核 console/ueklog 可见：
     # UKE BATTERY: charge_limit updated -> 80%
     ```
     到 80% 后看 `UKE BATTERY: cycle=... pct=80.x% ... smart=0x1/80 ...`、`SmartChgRaw=1`、`IsCharging=No`/`ExternalConnected=Yes`（旁路供电）；之后 20 min 内若 `ChargeLimitPct` 回 0 即命中 §3.2 bug，DA 下一轮 60 s 会补回。验证期间在 80% 附近观察温度/电流（预期降流/停充，不要立即拔墙充；旁路下仍由墙充供电）。
2. 可选（系统不重启也生效的 one-shot）：`sudo sysctl -w kern.unixnu_charge_limit=100`（默认行为：100% 停微充）或 `=0` 关闭；持久默认 80 由 DA 负责。
3. 不建议 bootarg `charge-limit=80` 直接塞当前 args：1009+15=1024 > 1023 上限；除非替换/删参数后重算 args（需保证 ≤1023 且不破坏其他功能）。
4. 长期（下一版内核/上游 PR）：按 §3.2 修 `ShengBattery.cpp`（init 后重下 limit）；再加 `kern.unixnu_charge_limit` 持久层（或 bootarg 预算内）即可不靠轮询 DA。

**P2 电源/休眠与续航**
- `pmset` 当前 `displaysleep=0/sleep=0`。对“桌面/SSH 长连”可只改显示休眠：`sudo pmset -a displaysleep 5`（或 10），`pmset -g` 确认；`sleep 0` 先保留，避免睡眠后 Wi‑Fi/SSH 需恢复（README 声称 deep sleep，但当前自动登录修复特意禁睡）。若想电池下真正睡眠：`sudo pmset -b sleep 15` 并实测唤醒/SSH/Wi‑Fi 重连后再固化；注意 autologin `unlock.sh` 可能每次启动重写 sleep/屏保设置（检查其 pmset 行；本次未查全）。
- 可选 `sudo pmset -b lowpowermode 1`（`pmset -g cap` 支持 lowpowermode）；但 CPU 已按 cpufreq 调度，收益需实测。
- `ttyskeepawake=1`、`powernap=1` 保持默认。
- 电池寿命：日常设 80% 旁路（三星/Apple 类似）；避免长时间 100% 高温（当前 41 ℃ 正常）；每 2–4 周一次满充校准可不做（BMS 自带）。

**P3 健康/循环/限制 UI（“完整适配”的最后一公里）**
- 内核已经把数据给全了：`pmset -g batt`、`ioreg -rc ShengBattery`/`BatteryData`、`AdapterDetails`、`ChargeLimitPct`、`SmartChgRaw`。`system_profiler SPBatteryDataType` 空 + `BatteryDataStale=Yes`/`CommunicationError` 是 powerd/System Settings 读不到的原因（且 §3.2 的 stale 来自 `stale(true)` at 815/989，刷新成功 `stale(false)` 532；当前又变 stale 可能因某次 timeout/重连——与 BatteryDataStale=Yes 对应；值得上游修）。
- 没有现货 App；可选：
  1. 轻量：菜单栏已有电池百分比（`com.apple.menuextra.battery.helper`）；用 `pmset -g batt` / `ioreg` 脚本 + Shortcuts/提醒；限制值用上面的 DA（80%）或手写 sysctl。
  2. 参考移植：`mccding/Snapdragon8Elite-Hackintosh` 的 `tooling/native/piano-status`（ObjC/AppKit 菜单栏，~200 KB 源码：`main.m`、`SystemMetrics.m`、`StatusPopoverView.m`、`MenuBarRenderer.m`、`StatusPrefs.h`、`build-piano-status.sh`、plist；本目录已存 `piano-status-*`）。它有电池/功率/充电限制 UI、`kPPrefChargeLimitPct`（50..99→off/值）、`applyChargeLimit:`，但绑定的是 Piano 的 `PianoBattery`/`PianoPower`/`machdep.piano_*`，**不能直接用在 uke**；需把指标源换成 `ShengBattery`/`IOPMPowerSource`+`sysctl kern.unixnu_charge_limit`，再在 macOS/CI 编译（本机无 SDK）。可作为“菜单栏电池管理”最小蓝本。
  3. 不推荐直接装 `piano-status` 预编译二进制（硬件/power 源不同、签名/trustcache/兼容性未知）。
- `UniXNU Updater` 当前无电池模块（README/目录已查）；userland-components 无 battery；不要宣称 Updater 能管电池。

---

## 4. 性能：首启瞬态 vs 持续瓶颈（live 实测）

### 4.1 Live 数据（7035l，uptime 11–24 min；02:07–02:18 PST）
| 时刻(约 uptime) | load 1/5/15 | CPU idle | PhysMem / wired / compressor / unused | swap | WindowServer | 备注 |
|---|---|---|---|---|---|---|
| 11 min (02:07) | 1.95 / 8.32 / 10.18 | — | — | — | — | SSH 初次；`top` 首采 |
| 14 min (02:10) | 1.08 / 5.27 / 8.57 | 94.1% | 7239M / 2021M / 346M / 112M | 1024M total, 225.75M used | 0.0% (116 MB) | `top` 2nd sample；bluetoothd 5.4% |
| 16 min (02:12) | 0.95→1.16 / 3.88→3.78 / 7.59→7.50 | 96.3% | 7280M / 2287M / 310M / 69–143M | 221M used | — | bluetoothd 10.3% (one sample), kernel_task 4.8% |
| 19 min (t4, 02:14) | 1.49 / 2.93 / 6.64 | — | — | — | 0% | bluetoothd 4.5% (累计 1:36 CPU)、kernel_task 3.7%、top/log 自身高 |
| 20 min (02:15) | 1.14 / 2.54 / 6.22 | — | — | 216.38M used | WS/Safari/Dock/Finder 0.0% | — |
| 24 min (02:19) | 1.27 / 2.91 / 6.65 | 81.7% (含 log/top) | 7208M / 2303M / 303M / 143M | — | — | 采样含 `log` 82% |
- `mdutil -s /` → `/: Indexing disabled.`；`mds` 0.2–0.6%、`mds_stores` 0.3%、`corespotlightd`/`mdworker` 0%；`photoanalysisd`/`mediaanalysisd` 0% → **当前没有 Spotlight 索引在跑**（之前索引推测不成立；可能早已关或从未开）。
- `memory_pressure -Q` → `System-wide memory free percentage: 64%`（健康；unused 少是 macOS 缓存特性，不等于压力）。`vm_stat`（02:15）：free 7744 pages、active 148194、inactive 145663、wired 147484、purgeable 910、file-backed 163641；`Compressions 221118`、`Decompressions 71984`、`Pageins 463584`、`Pageouts 9809`、`Swapins 5016`、`Swapouts 18864`（页 16 KiB）。swapfile0 1 GiB（02:05 建）；`vm.swapusage` total=1024M（未见增长）、used≈216–226M；`vm.compressor.swap_high_pct=60`、`vm.compressor.pages_compressed_limit=131072`（=2 GiB @16K）；`hw.memsize=7712079872`（7.19 GiB）、`hw.pagesize=16384`。
- GPU/CPU：`kern.unixnu_gpu_dcvs: lvl=3 mhz=500 busy=0% active_floor=6 eff_top=9 temp=48.1–59.2C early_wakes=98–103 therm_caps=0`；`kern.unixnu_cpu_sched: d0=1900/1900 d1=2611/2611 d2=2803/2803 l3=1593/1593 mem_tier=2 rec_mask=0xff rec_chg=0 d2_busy=8–9`；`kern.unixnu_disp_rej: acc=5398 rej=0`；`pmset -g therm`: 无 thermal warning/CPU power 记录。→ GPU DCVS 正常降到 idle 500 MHz/0% busy；CPU 大核在 2.803 GHz、busy 低；无热限频。
- `log show --last 15m --predicate 'process == "WindowServer"' | grep -i 'error|fault|timeout|stall|slow|hang|failed'`：只有 RunningBoard 状态变化，无 error/fault/timeout/stall。
- 启动期进程：`bluetoothd`（pid 162，11 MB）稳定 4.5–10% CPU，累计 CPU 1:36（19 min）——来自 7035l 新增 `bluetooth=1`；`kernel_task` 3.7–4.8%；`nearbyd`/`sharingd`/`searchpartyd`/`locationd` 各 0.2–1.5%；`Safari`（/Volumes/AppCryptex…）0% idle；Dock/Finder 0%。
- 注意：`ps -o lstart/etime` 在本机不可靠（进程显示 Mon Dec 28 21:03 启动，而 uptime 18 min；`kern.boottime` = Thu Dec 31 01:55:51 2026 PST）；性能计时用 `top` 的 TIME/累计 CPU，不要用 etime；`log show` 里 airportd 出现 2027 年时间戳（时钟同步怪象），不影响功能。

### 4.2 解读
- **7035l 当前（uptime ≥15–20 min）是健康的空闲态**：CPU >94–96% idle、load1 ~1、WindowServer/Safari/Dock/Finder 0%、memory pressure 64% free、GPU DCVS 正常、无热限频。**首启 5–10 min 的 load 8–30**（启动服务、loginwindow/Installer Progress 清理、icon cache、LaunchServices、蓝牙初始化、Safari 首启等）是主要瞬态；1 m load 在 ~15 min 后回落到 1–1.5，5 m/15 m 滞后指标仍 2.5–3 / 6+，属正常衰减。
- **7035e 的 WindowServer 61% / 128 s**：在 7035l 空闲下未复现（0.0%，无错误）；7035e 是旧组合/自动登录幕布时期（未装当前 GPU V2 addon/gpu-bundle-system=0 之前的状态不同），现有数据不能把 7035e 读数外推到 7035l；但也没有“滑动/开 App”时的现场采样，不能排除重负载/动画时 GPU 合成仍是瓶颈。
- **不是 Spotlight**：`mdutil -s /` 明确 disabled、mds 近 0%；所以“Spotlight 在建索引”对当前 7035l 不成立（此前工作假设应撤回）。
- **不是 CPU 频率/热限**：cpufreq 正常、无 therm cap、GPU DCVS 500 MHz idle、busy 0%。
- **可见/潜在瓶颈**：① `bluetooth=1` 带来的 `bluetoothd` 4.5–10% CPU（可关）；② 8 GB 内存余量小（unused 70–140 MB、wired 2.0–2.3 GB、compressor 300–346 MB、swap 仅 1 GB）——空闲 healthy（64% free），但多 App/大 Safari 页/Safari 首启会压缩+换页；③ 3.2K@144 Hz + Adreno 732 的 GPU 渲染/合成上限（尤其重动画/滚动），以及 `ca-triple-buffer=1`/`vsync=144` 的取舍；④ `-v -uketextconsole`/`exec-log=1` 的日志开销（很小，可 A/B）；⑤ `native-ufs-mcq=0` 对 128 GB UFS 3.1 正确（不要开 MCQ，否则 OCS error 4 风暴，AGENTS §3.6）。
- **8 GB 上限**：7.19 GiB usable；XNU 给 ≤8 GB 的 `vm.compressor` 上限 2 GiB、swap 1 GiB；Safari/WebKit（PR #102 ir3 spill 修复 >2 GiB OOM）、多标签、Electron/Xcode 不现实；日常 Safari+文档+SSH+终端可行，重负载需接受换页/降级。上游 Geekbench 1302/3925、Metal 10561 是 16K kernel 基准；当前未跑分。

### 4.3 测量命令（SSH 可执行，建议“复现慢”时跑，记录前后对比）
```sh
# 负载/进程（2 个采样，间隔 3 s；看第 2 个）
top -l 3 -s 3 -o cpu -n 12 -stats pid,command,cpu,mem,time,threads | grep -E 'Load Avg|CPU usage|PhysMem|^[0-9]+ '
ps -A -o %cpu,rss,time,comm | sort -nr | head -20
# 内存/换页
vm_stat; sysctl vm.swapusage vm.compressor.swap_high_pct vm.compressor.pages_compressed_limit hw.memsize hw.pagesize
memory_pressure -Q; ls -la /private/var/vm; sysctl vm.swapin_iotier_boost
# GPU/CPU/显示/热
sysctl kern.unixnu_gpu_dcvs kern.unixnu_cpu_sched kern.unixnu_disp_rej kern.unixnu_gpu_llcc
pmset -g therm; pmset -g assertions | head -30
# Spotlight / 索引
mdutil -s /; ps aux | grep -E 'mds|mdworker|corespotlight|photoanalysis' | grep -v grep
# WindowServer / 卡顿进程现场采样（5–10 s；只读）
sample WindowServer 5 -file /tmp/ws.sample; head -40 /tmp/ws.sample
# 如某个 App 卡：sample <pid> 5 -file /tmp/app.sample
# 统一日志（正确 predicate；不要写字段名裸词）
log show --last 5m --style compact --predicate 'process == "WindowServer"' | grep -i -E 'error|fault|timeout|stall|slow|hang|failed' | tail
log show --last 10m --style compact --predicate 'eventMessage CONTAINS "UKE GPU" OR eventMessage CONTAINS "stall" OR eventMessage CONTAINS "underrun"' | tail
# 可选：powermetrics（需 root；本端口是否支持未测，先短跑 1 次）
sudo powermetrics -n 1 -i 1000 --samplers cpu_power,gpu_power 2>&1 | head -40
```
- 判据：idle 时 `load1` 应在 ~15–20 min 后 <2、CPU idle >90%、WS ≈0%、`memory_pressure -Q` >40%；若此时仍 load1 >4 或 WS 持续 >20% → 非瞬态。复现“开 Safari/动画卡”时：若 `PhysMem unused <30M + swap used 明显上升 + memory_pressure <20%` → 内存/swap 瓶颈；若 `WindowServer` CPU 高且 `kern.unixnu_gpu_dcvs busy` 高/不升、`gpu_dcvs` 1m 内 `early_wakes` 异常 → GPU 驱动/合成；若 `kernel_task` 高且 `therm_caps>0` → 热/电源；若 `bluetoothd` 高 → 蓝牙。

### 4.4 优先级调优（先测后改，不要一次改多个）
1. **P0（零改动）**：插电静置 15–20 min 后再评；首启 5–10 min 内不要开 Safari/多 App/Spotlight 查询；当前 7035l 空闲态已达标（94–96% idle、load1 1.1–1.5、WS 0%）。先确认“慢”是否只在开机 10 min 内或 Safari 首次启动。
2. **P1（最确定的收益）**：不用蓝牙（无 BT 耳机/键盘）→ 重打包 args 去掉 ` bluetooth=1`（或 `bluetooth=0`；args 1009→997 B 同 7035k，需重封 vendor_boot 刷入；有 7035k 镜像可回滚），预计 `bluetoothd` 4.5–10% CPU 消失；若必须蓝牙，保留（4.5% 可接受）。
3. **P1（复现时定位）**：若慢出现在 Safari/多 App：按 4.3 抓 `top`+`vm_stat`+`memory_pressure -Q`+`sample Safari/WindowServer`；减少同时运行 App、关 Safari 多标签/扩展，避免 Electron；不要同时开 `top/log` 采样（它们自身 20–82% CPU，t4/我们都看到采样噪声）。
4. **P2（GPU/动画 A/B，需重封 args，逐项）**：仅在“滑动/动画/窗口拖动”实测卡时：`vsync=120`（或 60）对比 `144`；`ca-triple-buffer=1`→`0` 对比；`gpu-power=9`/`gpu-dcvs=1`/`gpu-preempt=2` 保持（上游已验证组合）；每次只改一个，跑 `top -l 3 -s 3` + `kern.unixnu_gpu_dcvs` + `disp_rej`，记录 load/WS/time；若 GPU busy=0% 且 WS 0% 则不是 GPU 瓶颈，不要盲调。144 Hz 对 8 GB+Adreno 732 是否过载，值得上游评估（t3 建议）。
5. **P2（日志/诊断开销 A/B）**：`-v -uketextconsole`、`exec-log=1`、`debug=0x14a`、`log=1`（UKELLOG1 每 2 s 写 userdata）在稳定后可按需去掉/减弱；`exec-log=1` 把 exec/exit 刷进 kern.msgbuf（占满 128 KB ring，dmesg 无法回看启动日志），对性能影响小但会妨碍诊断；`uke-stall-off=1` 保留（只关 stall 诊断）。
6. **P3（内存上限）**：8 GB 是硬上限；若要试更激进内存策略需重编内核/改 boot-arg（`vm_compression_limit`，AGENTS 提到 ≤8 GB 默认 2.5 GiB；当前读 131072 pages=2 GiB，可能内核/补丁与文档不一致；当前 args 1009/1023 仅余 14 B，加 `vm_compression_limit=163840`（25 B）超限，需删参数或改补丁，收益未验证，不建议先做）；不要动 `vm.compressor.swap_high_pct=60`；swap 文件目前 1 GiB，压力大时会否增长需观察（`ls /private/var/vm`）。
7. **P3（上游 perf）**：查 `TongHuaQWQ/UniXNU-uke-macOS` issues：仅 #5（Pad 7 用户支持）、#3（early reboot，已关）、#2（低电 Fastboot，已关）；无 perf issue/PR；v1.1.0 无性能调优项。真正追平桌面级流畅需 GPU 驱动进一步优化 + 上游评估默认刷新率/合成策略；当前无“一键性能修复”。

---

## 5. Wi‑Fi 自动加入 / 私人 MAC / 凭据：live 根因与最稳设置

### 5.1 Live 证据（02:11–02:19 PST）
- 当前连接正常：`ifconfig en0` → `inet 192.168.0.76`、`status: active`、`ether a6:28:40:16:88:a2`（ShengEthernet 虚拟接口；`networksetup -getairportnetwork en0` 报未关联是正常的，airportd `GET SSID` err=1 亦正常）。
- `/private/var/ngpu/etc/wifi/wpa_supplicant.conf` = `# Networks arrive from the native Wi-Fi control channel.\nap_scan=1`（无网络块）；`/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` → `/private/var/ngpu/sbin/unixnu-wpa_supplicant -Dsheng -ien0 -c... -q`；`ps` 有该进程；`/var/log/unixnu-wifi.log` 180 B、mtime **Dec 28 21:07**（`sheng: native INFO failed: Operation timed out / en0: Failed to initialize driver interface` ×2，旧记录，非本次）。
- `/Library/Preferences/com.apple.wifi.known-networks.plist`（root 600，1212 B，**mtime Dec 31 02:04**）root 读取（`sudo plutil -p`）：
  - `wifi.network.ssid.iHangZhou`：`AddedAt=2026-12-31 09:50:36 +0000`（=PST 01:50:36）、`AddReason="WiFi Menu"`、`JoinedByUserAt=2026-12-31 10:04:05 +0000`（=PST 02:04:05）、`UpdatedAt=02:04:05`、`PrivateMACAddressModeUserSetting="off"`（UpdatedAt 2026-12-29 05:11:03 UTC）、`SystemMode=true`、`CachedPrivateMACAddress="9a:c8:3f:ca:02:f1"`、`SupportedSecurityTypes="WPA/WPA2 Personal"`、`BSSList` 含 5G ch44 `d6:0d:ab:34:c3:12` 与 2.4G ch1 `d4:0d:ab:04:c3:12`、`CachedNetworkID=0feb69e9…`。
- `airportd` 日志（boot 01:50:35，pid 190）：`AUTO-JOIN: No configured known networks or nearby recommended networks`；`autoJoinNotAllowedReason=33, autoJoinNotAllowedReasonDesc=EmptyKnownNetworksList`；`AUTO-JOIN: Auto-join triggered ... trigger=retry (assoc)`；当时 `timeUnassocAutoJoinDisabled=3`；`autoJoinCount=37, autoJoinDidJoinPerc=0`。→ **开机时已知网络列表为空，自动加入无从发生**；用户随后经 Wi‑Fi 菜单手动加入（`AddReason=WiFi Menu`），`airportd` 更新 join status `auto=no`，known-networks 才写入 iHangZhou。
- 更早会话（airportd pid 205，01:36–01:38，同一晚前一次启动？）：`AUTO-JOIN: Known network 'wifi.network.ssid.iHangZhou' is deferrable (reason=DeferredTKIP, network=(iHangZhou ... wpa2-personal-mixed, privateMAC=[f6:28:ec:a6:68:d8 ...], assoc=... (user), addedAt=(WiFi Menu)))`；`Already associated ...`。→ 即使 known，因网络是 **wpa2-personal-mixed（含 TKIP 的 WPA/WPA2 mixed）**，airportd 把它标 `DeferredTKIP` 可延迟。
- `com.apple.airport.preferences.plist`：`PreferredOrder=[]`（空）、`PrivateMACAddressModeSystemSetting=0`、private MAC 密钥存在；`configuration` mtime Dec 28 21:03（未更新）；而 `networksetup -listpreferredwirelessnetworks en0`（t3）→ `iHangZhou`（偏好已保存，来自 known-networks/其他 store）。`preferences.plist` NetworkServices 有 Wi-Fi（AirPort）。
- 凭据：`security find-generic-password -D 'AirPort network password' -a iHangZhou` → `keychain: "/Library/Keychains/System.keychain"`，item 存在（iHangZhou）。→ 之前“登录 keychain 锁住”猜测不成立；`tools/wifi-autoconnect`（unlock login keychain + killall airportd）不是正解，不建议启用。
- 旧日志（7035k 12-31 17:14/17:31）：`wlan0: authenticate ... denied authentication (status 1)` @234 s、629 s；用户忘记重加 + 关私人 MAC 后可用 → AP 侧拒绝（auth status 1）与私人 MAC/旧凭据有关；当前 known-networks 已 off 私人 MAC。
- 上游：v1.1.0/087311a 线含 commit `42353922`（12-30 05:58 UTC）“wifi: fix 26C5035r Auto-Join (DriverAvailable event 55), idle disassoc race, <=4B GET len, ch0 underflow”（t3 查）；**PR #4（wangmxy-design，OPEN，未合并）**：`wifi: 上报 11ax 链路状态并避免重复触发 DriverAvailable` → 改 `drivers/Ath12kWifi/*` + `package/WifiNet.cpp`，仅链路未 UP 时补发 DriverAvailable，链路 UP 后不再周期触发重评估，可减少非预期重连；实机验证 11ax/5g48/160/MCS8–10/1729–2161 Mbps（说明内核/驱动支持 160 MHz/11ax 状态上报；与 boot 的 5G ch44 20 MHz 不同，受 AP/环境限制）。当前 087311a 未含 PR #4。

### 5.2 根因结论（按当前证据）
1. **直接根因**：本次开机 `known-networks` 为空（`EmptyKnownNetworksList`）→ 无自动加入候选；上一次会话虽然已知 iHangZhou，但可能因快速硬复位/未落盘而丢失，或前一次 join 不算“已保存网络”。当前已通过手动 Wi‑Fi 菜单加入并持久化（文件 02:04 写入，含 iHangZhou，PrivateMAC off）。
2. **次要阻力**：网络是 `wpa2-personal-mixed`（TKIP mixed），airportd 将 known network 标 `DeferredTKIP` 可延迟自动加入；建议 AP 改 WPA2‑PSK AES（CCMP）‑only 或 WPA3‑SAE（若路由器支持）。
3. **之前的 auth status 1**：AP 拒绝认证（与私人 MAC/旧凭据/混合加密有关），不是 keychain 读取失败；忘记重加 + 私人 MAC Off 后连接成功。
4. **`deferredTKIP`/自动加入和链路稳定性**：PR #4 修 DriverAvailable 重复触发（11ax 状态查询），可减少链路上后机场重评估/重连；未合并前无需为自动加入改 wpa_supplicant 凭据。

### 5.3 最稳设置与验证（不改文件/不重启前提下的建议；重启验证由用户做）
1. 保持：**私人 MAC Off**（系统设置 + 该网络 off；当前 known-networks `PrivateMACAddressModeUserSetting=off`，系统 0）；Wi‑Fi **Auto‑Join 开**；supplicant LaunchDaemon 保留；密码存 System keychain（已有）；不要手改 `/private/var/ngpu/etc/wifi/wpa_supplicant.conf`。
2. 加网后**等 30 s**，确认写入：
   ```sh
   sudo plutil -p /Library/Preferences/com.apple.wifi.known-networks.plist | grep -E 'iHangZhou|AddedAt|JoinedByUserAt|PrivateMAC|SystemMode|AddReason'
   ls -la /Library/Preferences/com.apple.wifi.known-networks.plist
   ```
   然后用 **`sudo shutdown -r now`** 正常重启（不是长按电源/硬复位，避免 cfprefsd 未 flush）；重启后：
   ```sh
   ifconfig en0 | grep -E 'inet |status'
   log show --last 5m --style compact --predicate 'process == "airportd"' | grep -i -E 'iHangZhou|AUTO-JOIN|Known network|DeferredTKIP|assoc=|denied|EmptyKnown'
   ```
   期望：出现 `Known network 'wifi.network.ssid.iHangZhou'`，auto-join 触发并 `assoc=...(auto)`（而非 `EmptyKnownNetworksList`）；`ifconfig en0` 有 192.168.0.76；SSH 可达。
3. 若重启后仍 `EmptyKnownNetworksList`：对比重启前后 plist mtime/内容（可能被 boot 期覆盖/丢弃）；检查 `preferences.plist` 的 NetworkServices Wi‑Fi 服务、`networksetup -listpreferredwirelessnetworks en0`；确认没有 `wifi-autoconnect`/`wifi-rejoin` 旧 LA 在改动 keychain/airportd（当前 `/Library/LaunchDaemons` 无它们；只有 autologin、dismiss-installer、icon-cache、remote-access、shader-cache、wifi.supplicant）。
4. 若 AP 可改：**WPA2‑PSK AES/CCMP only**（或 WPA3）可消除 `DeferredTKIP`；改完忘记重加一次（Private MAC Off）。
5. 若机场日志出现 `denied authentication (status 1)`：AP 侧拒绝——查路由器 MAC 过滤/黑名单/加密模式/信道；尝试 2.4G vs 5G SSID 分离；不要先怀疑 macOS keychain（System keychain 有密码）。
6. Fallback（未验证，仅当 known‑networks 仍丢）：root LaunchDaemon 在开机 +30 s 后若 `ifconfig en0` 无 IPv4 且 airportd 报空，从 System keychain 取 PSK 调 `airportd`/`networksetup -setairportnetwork en0 "$SSID" "$PSK"`（先手测；注意 `networksetup -getairportnetwork en0` 在 ShengEthernet 上本就报错，set 是否走通需实测；不要把 PSK 写进脚本/plist）。旧的 `tools/wifi-autoconnect/*` 基于“解锁 login keychain”假设，证据不支持，别用。
7. 长期：等 PR #4 合并后升级内核（或 cherry-pick `fef7f48` 重编），减少链路上后 DriverAvailable 重评估；`unixnu-wpa_supplicant`/`UKE WIFI CTL` 已证明扫描/连接控制可用（t3/7035k 日志）。

---

## 6. 明确未确认 / 风险边界
- **音频**：本次只读，未实际编译/刷入 `ShengAudio.driver`；`build-sheng-audio-hal.py` 的 Mac 构建结果需在 Mac/CI 验证；trustcache 是否绝对必需未做 A/B（上游脚本与 7035h 先例要求加）；`ShengAudioPlugIn.c`（Allenwdk v1）与当前 7035l 内核 ABI 一致（ABI 头逐字节相同），但 HAL 的 macOS 分支 `setHostClock` 返回 -2、依赖 `timebase-hz=24000000`（已有）；ADSP/sensors 278 s 崩溃（t5）未在本次 live 复现（`dmesg` 已被刷掉），修 sensors pack 或 `uke-sensors=0` 是音频稳定的前置；未做电源/ADSP 重连后的音频恢复测试。
- **摄像头**：内置摄像头无任何 uke macOS 驱动；工作量估计为“数周–数月”，无上游分支可抄；UVC 外置摄像头仅假设、未在 uke 实测；不应向用户承诺内置摄像头可用。
- **电池**：`ChargeLimitPct=0`/`SmartChgRaw=0` 与 sysctl=100 矛盾已用代码路径解释（`ShengBattery.cpp:820-831` init 清零未重下 limit），但未在设备上写 sysctl 验证（只读约束）；`ErrorCondition=CommunicationError`/`BatteryDataStale=Yes` 的触发原因（timeout/重连 stale 标记）未完全追；`system_profiler SPBatteryDataType` 为空未修；`pmset` 屏不休眠是否由 `unlock.sh` 每次重写、以及修改后是否影响 SSH/自动登录未实测；低电 Fastboot 风险来自 upstream issue #2 + 本机 worklog 历史（12-28 亏电事故），必须遵守“墙充、别耗尽”。
- **性能**：未在“主动滑动/启动 App/大 Safari 页面”现场采样，只有 idle 与 `top` 累计数据；`powermetrics` 在 16K 端口未测；7035e 的 61% WS 与 7035l 的差异原因未精确归因（只知 7035l 未复现）；`ps etime`/airportd 年份异常是时钟/兼容怪象，未追根；8 GB 上限与 144 Hz/3.2K 的定量关系未 benchmark。
- **Wi‑Fi**：本次未重启，因此“known-networks 已保存 ⇒ 下次自动加入成功”是待验证推断（证据：当前文件已含 iHangZhou 且 PrivateMAC off；开机日志显示此前为空）；`DeferredTKIP` 对自动加入的阻断程度未定量；UVC/`networksetup` fallback 未测；PR #4 未合并（087311a 当前无）。

## 7. 本目录可复用文件
- `hal-Allenwdk-ShengAudioPlugIn.c` / `hal-Allenwdk-Info.plist` / `build-sheng-audio-hal-Allenwdk.py` / `ShengAudioAbi-Allenwdk.h`（v1 HAL，ABI 与当前 uke 相同）
- `hal-rootstockos-ShengAudioPlugIn.c`（另一 v1 变体，52,951 B，参考）
- `dmesg-live-7035l.txt`（当前 kern.msgbuf 快照；注意不含开机 UKE 行）
- `piano-status-*`（菜单栏电池/功率 UI 参考源码：main.m、StatusPrefs.h、plist、build 脚本）
- `core-doc-audio-porting.md`、`core-build-boot-runtime.py`、`core-addon-add-dir.py`、`core-doc-devices-uke.md`、`README-Allenwdk.md`
- 其他 peer 产出：`t3-seam-report.md`（音频/电池/WiFi 汇总）、`live-battery-t4.txt`、`live-perf-*.txt`、`t5/t6` 的 sensors/HAL 文件。

## 8. 参考链接
- https://github.com/Allenwdk/UniXNU-uke （hal/、scripts/build-sheng-audio-hal.py、@84197ad）
- https://github.com/UniXNU/UniXNU/blob/main/docs/porting/audio.md （§4 audio_target）
- https://github.com/UniXNU/UniXNU/blob/main/scripts/build-boot-runtime.py （audio_tool staging）
- https://github.com/UniXNU/UniXNU/blob/main/scripts/addon-add-dir.py
- https://github.com/TongHuaQWQ/UniXNU-uke-macOS （087311a / v1.1.0；PR #4）
- https://github.com/linuxgamer/uke-linux-hardware-support/issues/1 （OV13B10/OV08D10 拓扑）
- https://github.com/WQSQW/UniXNU-dby_w09 （H6ISP.mediacapture 测试图先例）
- https://github.com/mccding/Snapdragon8Elite-Hackintosh/tree/main/tooling/native/piano-status （电池/功率菜单栏参考）
- Xiaomi Pad 7 规格/FAQ（后摄 OV13B 13MP、前摄 8MP）
- 本机 `C:\Users\kings\WorkBuddy\2026-12-25-11-51-10\macos-foruke\docs\WORKLOG-2026-12-25.md`（7035k/7035l、电池、Wi‑Fi、充电证据）
- 本地 `D:\mipad\gh-repos\UniXNU-uke-macOS`（087311a）、`D:\mipad\logs\clean-boot-7035k.log`
