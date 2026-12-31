# t5-scout — Context Scout report (uke 7035l, 2026-12-31 ~18:16–18:30 CST, read-only)

Scope: upstream history/dependencies/constraints + cross-cutting invariants; evidence + prioritized executable plan for
audio, camera, battery, performance, Wi-Fi. All live checks were read-only over SSH; no files/device state changed.

---

## 0. Clean-kernel provenance and the "missing upstream fixes" invariant (read this first)

`artifacts/uke128-clean/extracted/package.manifest.json`:
- baseline: **`clean TongHuaQWQ/UniXNU-uke-macOS main (f1c1674e14)`** (2026-12-29 17:36), device commit
  `9d1b7b3a3be...` (i.e. `zz324/UniXNU-uke-macOS-full`, local `gh-repos/zz324-full` @ `a5d2a8eb`, 12-30 19:52),
  core `daafee36`, kernel run `52682415027`.
- `zz324-full` has NO commit after `f1c1674e14` from upstream main that matters here. Verified by file content:
  - `zz324-full/package/WifiNet.cpp` has only `kEvScanCacheUpdated = 15`, **no `kEvDriverAvailable = 55`**.
  - `zz324-full/patches/xnu-12377/macos-rootfs-statfs-data-space.patch` does **not exist**; it exists in local
    `gh-repos/UniXNU-uke-macOS` (main 087311a) and its `patches/xnu/series:289-292`.
- Clean kernel binary (`artifacts/uke128-clean/extracted/kernel.macho`, 146,833,408 B) contains:
  `uke-sensors` + `/private/var/root/uke-sensors.pack` + `UkeSsrStatus`/`UkeSsrTrace` (zz324 sensors RPC), and
  **no** `ShengAudio.driver`, `Plug-Ins/HAL`, `ngpu/audio`, `BuiltinAudioPlugin`, `kEvDriverAvailable` strings.
  (`DriverAvailable` strings in the binary are Apple's WCL/IO80211 strings, not `WifiNet.cpp`.)
- Upstream main (local 087311a / GitHub main 03813f47, 12-31 09:42Z) DOES have `kEvDriverAvailable = 55` and re-posts
  event 55 on `kOpMode` (`package/WifiNet.cpp:758-761`), and the rootfs statfs patch. Neither is in 7035l.

Known upstream commits the clean baseline predates (relevant to this task):
| commit | date | what | in 7035l? |
|---|---|---|---|
| `4235392260` | 12-30 05:58 | Wi-Fi Auto-Join: DriverAvailable event 55, idle disassoc, <=4B GET, ch0 | **NO** |
| `23fbbb37ed` | 12-30 08:02 | mirror Data block counts onto `/` (fixes ASDErrorDomain 706 / false "not enough space") | **NO** (live `/` 96%, 138 MiB free) |
| `1dae483e34` | 12-29 16:33 | battery default hardware bypass limit 100% (stop trickle at full) | yes (in f1c) |
| `07f85dfe2c` | 12-29 15:17 | battery channel reconnect + 0x37 bypass limit, touch/wifi/sleep fixes | yes (in f1c) |
| `18024cde38` | 12-29 04:18 | NativeMetal 7035cd1 + PR#102 | yes (in f1c; we pack 7035cd1 V2) |
| PR #4 (`wifi/ax-link-state`, head `fef7f48`) | open | report 11ax + stop repeating DriverAvailable once linked | not merged |
| `3220993d9c` | 12-29 12:33 | remove unresolved experimental camera sysctl symbols | yes (in f1c) |

Issues on `TongHuaQWQ/UniXNU-uke-macOS`: only #2, #3 (closed), #5 (open, thanks thread). PRs: #1 merged, **#4 open**.
No audio/camera/battery/performance issue or PR exists upstream. `README`/`AGENTS.md` claims audio & fast charging
"hardware-verified"; the public repo does not carry the audio HAL or `audio_target` config (see §1).

Upstream main `board.toml` (03813f47) has `data_gib = 192` default, no `audio_tool`/`audio_target`, no `uke-sensors`.
README/AGENTS say 8+128 GB MUST use `data_gib=80`; our seed is 87 GiB. Live Data is only 10% used (78 GiB avail),
so 87 is not the current limiter, but rebuild Data with 80 GiB if you ever re-seed. The `/` 96% problem is separate
(statfs mirror patch above).

---

## 1. Audio — TWO independent root causes (both verified)

### 1A. Zero CoreAudio devices: ShengAudio HAL plug-in is absent. Not mute/volume.

Live (SSH, current 7035l boot):
- `system_profiler SPAudioDataType` → `Audio:` / `Devices:` **empty**.
- `/Library/Audio/Plug-Ins/HAL` = only `ParrotAudioPlugin.driver`; `/System/Library/Audio/Plug-Ins/HAL` = 11 stock
  drivers (AirPlay, AppleAOPAudioPlugin, AppleAVBAudio, AppleAccessibilityAudio, AppleTimeSyncAudioClock,
  AppleVirtIOSound, BTAudioHALPlugin, ContinuityCaptureAudioPlugin, HearingAudioPlugin, MacAudio, usbaudiodxpc).
  No `ShengAudio.driver` anywhere.
- `ioreg`: `+-o ShengAudio <class ShengAudio, id 0x1000001ee, registered, matched, active, busy 0>` with
  `NativeSandboxGrantProcess = "coreaudiod,com.apple.audio.Core-Audio-Driver-Service.helper"`,
  `IOUserClientClass = ShengAudioUserClient`; t4 live: `ShengAudioUserClient` count **0**, no
  `Core-Audio-Driver-Service.helper` process; `coreaudiod` pid 290 runs (and is now 0% CPU / 13.7s CPU total;
  a single `ps %CPU` sample of 85.1 was an artifact — see §4 measurement pitfalls).
- Kernel log (7035k, identical kernel): `35.686 UKE AUDIO: fs19xx found=4 mask=0xf ids=2900/2900/2900/2900 pins=0x3f`;
  `37.370 smmu bypass`; `37.374 PRM votes`; `37.381 TDM graphs opened & mapped`; `37.466 UKE MIC: WCD939x ready`;
  `37.466 UKE AUDIO: ShengAudio service published, entering serve loop`. So the kernel service is up.
- 7035l addon = **40 files, none audio** (`UKE GPU addon: stage=0 files=40 bytes=3 error=0`; mount lines only
  GPUBundles, `/private/var/ngpu/lib -> /usr/lib`, `/sbin -> /usr/sbin`, shims; no `/private/var/ngpu/audio`).
  Auto-login seed bytes contain **no** `ShengAudio`/`ShengAudio.driver`.
- `board.toml [payload.runtime]` has no `audio_tool`/`audio_target`; `userland-components.json` and
  `ota-changelog.json` have no audio component; repo has no `hal/` dir; core `docs/porting/audio.md §4` and
  `core-build-boot-runtime.py:562-585` show the audio HAL is only staged when those fields are set.
- Clean kernel has no audio-addon mount support (`Plug-Ins/HAL`, `ngpu/audio`, `BuiltinAudioPlugin` strings absent),
  so the HAL cannot be delivered through the `gpu-addon` blob; it must live directly in `/Library/Audio/Plug-Ins/HAL`
  (Data is writable and persistent; stock `ParrotAudioPlugin.driver` proves that path is scanned).

Where the HAL is (artifacts in this field dir; corroborated by t3-seam report + t6):
- `Allenwdk/UniXNU-uke` @ `84197ad` **`hal/ShengAudioPlugIn.c`** (46,547 B, has `TARGET_OS_OSX` branch),
  `hal/Info.plist`, `scripts/build-sheng-audio-hal.py` → local `artifacts/build-sheng-audio-hal-Allenwdk.py`,
  `hal-Allenwdk-ShengAudioPlugIn.c`, `hal-Allenwdk-Info.plist`. Its `package/ShengAudioAbi.h` is **byte-identical**
  to current `UniXNU-uke-macOS/package/ShengAudioAbi.h` (t6 verified) → ABI **v1** compatible with 7035l.
- **ABI trap (t3):** `UniXNU/UniXNU-sheng` **main is now ABI v2** (`SHENG_AUDIO_VERSION 2`, adds effects/volume/
  in-lead/fault fields); its `hal/ShengAudioPlugIn.c:88` rejects `c->version != SHENG_AUDIO_VERSION (2)` →
  building main yields "loaded, service not connected" and still no sound. For a v1 HAL use `Allenwdk/UniXNU-uke`
  `84197ad` (best match) or `UniXNU/UniXNU-sheng` v1 tip `763a74ecee` (2026-11-10; its ABI header matches uke).
- Core/porting docs + t3: on macOS the addon prefix is `Library/Audio/Plug-Ins/HAL` and the product must be named
  `ShengAudio.driver`; `addon_hashes()` appends executable CDHash into the owner trust bundle
  (`trust-append-module.py`), so delivering HAL via addon automatically gets trustcache. `audio_system_plugins`
  preserves stock system HAL drivers (e.g. BTAudioHALPlugin.driver). uke `board.toml [payload.runtime]` has
  `enabled=false` and no audio_tool/audio_target/audio_system_plugins; sheng board uses
  `audio_tool="scripts/build-sheng-audio-hal.py"`, `audio_target="arm64e-apple-macos27.0"`, args `adsp=2 audio=12`.
- Core docs/device records say the HAL bundle's CDHash must join the **owner trust cache** (like GPU addon; fuxi
  record: "payload addon carries hal/ShengAudio.driver under audio/ ... Its CDHash joins the owner trust cache").
  Whether `/Library/Audio/Plug-Ins/HAL` hot-install works without a trustcache rebuild on 26C5035r is **unverified**;
  expect AMFI/DriverHelper to require the CDHash in trustcache (16 KiB pagesize signing, ad-hoc).
- ABI: plug-in opens `ShengAudio` service, maps 3 memory types (control/output/input) and starts/stops output/input
  (`ShengAudioAbi.h:1-3,24-29`); `ShengAudioService.cpp:78-81` sets NativeSandboxGrantProcess for both coreaudiod
  and `com.apple.audio.Core-Audio-Driver-Service.helper`, so the sandbox grant exists once the bundle loads.
- `ShengAudio.driver` must be 16K-signed (`codesign --force --sign - --pagesize 16384`), bundle sealed, installed at
  `/Library/Audio/Plug-Ins/HAL/ShengAudio.driver/Contents/...` (on Data: `/System/Volumes/Data/Library/...`).
  The repo's `scripts/build-sheng-audio-hal.py` is the build reference (see artifacts `hal-Allenwdk-*`).

Minimal fix path for 1A (t3's plan A = addon+trustcache, recommended; plan B = hot-install test):
1. Build the **v1** Allenwdk HAL for macOS 27.3/arm64e 16K (`scripts/build-sheng-audio-hal.py`; needs CoreAudio
   SDK headers; can be done on macOS CI or another Mac). Verify bundle `Info.plist` `AudioServerPlugInFactory` and
   executable; 16K pagesize signing.
2. Add its CDHash to owner trustcache (rebuild payload trustcache, segment sorted strictly ascending — remember
   7035b/`fix_trustcache_sort.py`) OR test hot-install first and confirm whether AMFI kills DriverHelper load.
   If using addon route: add `audio/ShengAudio.driver` + `Library/Audio/Plug-Ins/HAL` prefix and set
   `audio_tool`/`audio_target` so `addon_hashes()` registers the CDHash; rebuild payload (`vendor_boot`), reflash.
3. Install bundle to `/Library/Audio/Plug-Ins/HAL/ShengAudio.driver` on Data; `killall coreaudiod` or reboot.
4. Verify: `system_profiler SPAudioDataType` shows speakers (and mic); `ioreg -l -w0 | grep -A4 ShengAudio` shows
   `ShengAudioUserClient` open count >0; `ps -Ao comm | grep Core-Audio-Driver-Service.helper`; `say test` /
   `afplay`; `log show --last 5m --predicate 'process == "coreaudiod"'`.
   Expected kernel/service log after loading: `ShengAudioUserClient` open, ring start; no new boot args required.
   Alternative longer-term: add `payload.runtime.audio_target`/`audio_tool` to board.toml and build via core so the
   HAL is staged with the payload (this is what core docs describe; upstream uke board.toml does not set it).

### 1B. ADSP deterministically crashes at ~278 s — kills audio AND battery telemetry/charge control

Evidence (7035k readback `logs/ukelog-latest.log`; identical clean kernel in 7035l):
```
36.235876 UKE ADSP: stage=11 slave=2 items=30c
36.235889 UKE ADSP: PAS ready 366 ms SMP2P=2
37.466926 UKE AUDIO: ShengAudio service published, entering serve loop
278.361616 UKE SSR: [sensors] rpc no file pack (the Data volume never came): every open fails, the paths the DSP asks for are logged
278.374165 UKE SSR: [sensors] rpc missing stat /vendor/etc/sensors/sns_reg_config
278.374446 UKE SSR: [sensors] rpc missing $ADSP_LIBRARY_PATH/oemconfig.so
278.462146 UKE ADSP: channel=IPCRTR up=0 ...
278.462177 UKE ADSP: failed stage=11 error=-5 scm=0/0 crash: err_qdi.c:1204:EF:qsh_process:0x4:sns_registry_4:0x101:sns_registry_sensor.c:27
278.462186 UKE SSR: [sensors] rpc channel went away: the session is over
```
Timeline stops there: last `UKE BATTERY: refresh=` **278.29s** (count 1412), last ADSP channel-up 278.46s, no
`UKE AUDIO`/`UKE MIC`/`UKE ADSP` ever after; touch/GPU/Wi-Fi continue to 2280s. 19 duplicate snapshots are the same
timestamp (log window dedup), not 19 retries.

Current 7035l boot (live, 18:16–18:17):
- `UkeSsrStatus = "st=1 err=0 att=1 calls=5 open=0 miss=2 rd=0 ref=0 unk=0 fr=meta smmu=(ok=4/4) note=/vendor/etc/sensors/sns_reg_config"`
- `UkeSsrTrace = "[sensors] rpc channel went away: the session is over"`
- `pmset -g batt` = AC Power, 17% charging, 1:02 remaining, but `ioreg -c IOPMPowerSource` has
  **`BatteryDataStale = Yes`**, `CurrentCapacity=17`, `Amperage=7133`, `TimeRemaining=62`, `BatteryData` snapshot
  `StateOfCharge=17, Voltage=3883, Authentic=Yes`. The 17% is frozen (last successful DSP snapshot).

Source (clean-kernel source `gh-repos/zz324-full`, = upstream main HEAD content):
- `package/UkeSensorRpc.cpp`: `kPackPath = "/private/var/root/uke-sensors.pack"`; `uke_sensor_rpc_start()` does
  `PE_parse_boot_argn("uke-sensors", &disabled, sizeof disabled) && disabled == 0` → **return** (i.e.
  **`uke-sensors=0` disables the whole SSR path**); else registers `fastrpcglink-apps-dsp` before ADSP boots.
  `opPackSize` calls `sheng_fw_open(kPackPath)`; on failure returns `SsrPackNotYet`.
- `package/SensorsRpc.c:1170-1231`: pack phase retries `SsrPackNotYet` for `SSR_PACK_WAIT_MS`; on timeout calls
  `empty_pack(c, "the Data volume never came")` (misleading text: the pack simply does not exist, Data mounted at
  37.1s). `SensorsRpc.h:85`: **`SSR_PACK_WAIT_MS 240000`** → 36.2s + 240s ≈ **276–278s**, exactly the observed crash.
- `package/SensorsPack.h`: `SSCPACK1` format; header comment says pack built by `scripts/make-sensor-pack.py` into
  `/private/var/ngpu/sensors/pack.bin` (path differs from `UkeSensorRpc.cpp`'s `/private/var/root/uke-sensors.pack`;
  reconcile before using the pack route). `SensorsPack.c` empty pack → every open fails; DSP sensors PD then
  requests `/vendor/etc/sensors/sns_reg_config` and `$ADSP_LIBRARY_PATH/oemconfig.so` and crashes
  (`sns_registry_sensor.c:27`), taking the whole ADSP (audio, battery manager channel) down.
- `scripts/make-sensor-pack.py` is NOT in `zz324-full`/upstream uke main. Upstream analogue exists for SM8750 in
  `lenzhang/UniXNU-xiaomipad8pro` → `package/PianoSensors/tools/make-sensor-pack.py` (SSCPACK1); adapting needs
  Android `uke` `/vendor/etc/sensors`, `/mnt/vendor/persist/sensors`, `/sys/devices/soc0` (not extracted locally;
  persist calibration is device-only). The 240s wait is long enough that a pack at the right Data path would be
  found after Data mounts at 37s; but the pack route is more work and needs the path mismatch fixed.

**Recommended P0 (audio + battery lifetime):** add ` uke-sensors=0` to the boot args. 7035l args are 1009 B;
`uke-sensors=0` adds 13 B → **1022 B ≤ 1023 B** (DarwinBoot 1024 limit; 1 byte margin — validate TOML length in
`unixnu.toml` and that nothing else appends). Tradeoff: sensors served through the ADSP sensor PD stop working
(accelerometer/orientation/ALS via SSR; `uke-rotationsync` is not installed and auto-brightness is not adapted per
third-party README anyway). Alternative if sensors are needed: build `uke-sensors.pack`, place at
`/private/var/root/uke-sensors.pack` on Data (seed/addon), verify `UkeSsrStatus open>0`, `miss` only for optional
paths, and no ADSP crash; keep 1023-byte budget in mind.
Expected after `uke-sensors=0`: no `UKE SSR`/`UKE ADSP: failed stage=11`; `UKE BATTERY: refresh=` continues past
300s; `BatteryDataStale` absent; `UkeSsrStatus` absent from `ioreg`; audio service remains open >4.6 min. Without
this fix, even a working HAL would go silent at ~4.6 min and any battery/charge-limit logic using the DSP would
freeze; a LaunchDaemon setting the limit after 4.6 min would not reach the charger.

---

## 2. Cameras — not supported; real driver project, not a config fix

- Public upstream has **no** camera support: `drivers/` = Adreno740, AdrenoMetal, AppleKeyStoreState, ArmCpu,
  ArmDTPlatform, Ath12kWifi, GopFramebuffer, NativeNovatekTouch, NativeUfs, QcaBluetooth, QcomDwc3, QcomIris,
  ShengHidInput, ShengUfs, UkePreflight (no camera/ISP/CSI/CSIPHY); no AVFoundation/CoreMediaIO/camera HAL; README
  never claims camera; upstream issues/PRs none; third-party `yunbim/UniXNU-uke-macos` README table:
  **Cameras ❌ Not adapted**.
- Only remnant: commit `3220993d9c` (12-29) removed experimental camera sysctl symbols from `UkeDpu9Sysctl.c`
  (`native_cam_stats`, `native_cam_raw_ptr/len`; "SM7675 Camera Stage 1A/1B probe & RAW10 capture diagnostics",
  "captured OV13B10 RAW10 frame (2000x1500, stride 2512)") because they were unresolved and broke OTA CI. The
  experimental probe source is not in the public repo; nothing shipped/working.
- Hardware (Xiaomi FAQ + `linuxgamer/uke-linux-hardware-support` issue #1):
  - Rear: **OV13B10** 13 MP, CCI0 `cam_cci0@ac15000` master1 0x10, `csiphy1@ace6000` D-PHY, MCLK0 GPIO64 19.2MHz,
    reset GPIO14, AVDD GPIO79 2.8V, DVDD pmr735a L6 1.2V, DOVDD pmxr2230 L20 1.8V, VAF L14 2.8V.
  - Front: **OV08D10** 8 MP, QUPv3 I2C `qupv3_se8_i2c`/`i2c@880000` (0x10, 400kHz), EEPROM 0x51, `csiphy4@acec000`
    D-PHY, MCLK4 GPIO68, reset GPIO3, AVDD GPIO160, DVDD pm_v6c L3, DOVDD L20.
  - `qcom-camss` needs `CAMERA_ICP.mbn/.elf` firmware; sensor drivers ov13b10/ov08d10 exist in mainline Linux.
  - Reference implementations exist outside macOS: Linux `MCC45TR/uke-linux-hardware-support` `components/uke-camera`
    (V4L2/libcamera); Windows WOA `MuxYang/uke-woa-repository` `drivers/uke-camera` (AVStream ks.sys; verified rear
    1024x576@30 NV12, front 1600x1200@30 NV12, 29.93fps, pure-integer RAW10→NV12 software ISP; HW VFE/IFE ISP and
    AF VCM not enabled; 1,505 host assertions).
- macOS feasibility/workload: must add (1) CCI/I2C + GPIO/regulator/clocks + sensor drivers; (2) MIPI CSI D-PHY
  (csiphy1/4), CSID, SMMU, power votes and either CAMSS ISP (with ICP firmware) or software ISP from RAW10; and
  (3) a macOS camera pipeline — Apple's camera stack/AVFoundation integration is closed and heavy; a more tractable
  route is a kernel capture service (similar in spirit to ShengAudio) + a CoreMediaIO DAL virtual camera plug-in.
  None of this exists upstream; estimate **weeks-to-months of dedicated work**, not a userland install. Do not
  promise built-in camera in the short term.
- Only plausible short-term workaround: external **USB UVC webcam** (Apple UVC stack is in the kernel closure per
  board.toml comment; but current args are `usb=1` device role; `usb=4` loads AppleUSBXDCI/XHCI and `usb-host=5` is
  commented out — USB host/DWC3 role switch is unverified on uke). Treat as an experiment, not a solution.

---

## 3. Battery — native health/charge UI already works; gap is ADSP freshness + charge-limit persistence/UI

Live 7035l (`system_profiler SPPowerDataType`, `pmset -g batt`, `ioreg -c IOPMPowerSource`):
- Serial `UKE-SM7675-8850`, Manufacturer `Xiaomi`; State of Charge 17%, Charging Yes; **Cycle Count 25, Condition
  Normal, Maximum Capacity 100%**; `BatteryHealth = Good`; `BatteryData`: DesignCapacity/AppleRawMaxCapacity/
  NominalChargeCapacity=8850, CycleCount=25, StateOfHealth=100, PermanentFailureStatus=0, Authentic=Yes.
- AC adapter: **34 W MI FC2.0 Charger**, `FastChargeActive=Yes`, `PdVerified=Yes`, `LiveWatts=34`, `MaxWatts=33`,
  InputCurrentLimit 4000mA, AdapterVoltage 8787mV; `pmset -g batt` → AC Power, 17%, charging, 1:02 remaining.
  This confirms wall charger works; PC USB SDP 2–3W cannot charge (7035k log: 38.5s SDP 3W live=2W, -1064mA; at
  114–117s wall charger → PD 3.0 27W → Type-C 33W → MI FC2.0 33W live 7W, +338mA).
- **But `BatteryDataStale = Yes`** (see §1B; full t4 ioreg `live-battery-t4.txt`): ADSP death at ~278s freezes the
  IOPMPowerSource snapshot; the 17% and "charging" shown are last-known values. Extra fields:
  `ErrorCondition = "CommunicationError"`, `MaxErr = 1`, `SmartChgRaw = 0`, `ChargeType = "Fast"`,
  `ExternalChargeCapable = Yes`, and **`ChargeLimitPct = 0` while `kern.unixnu_charge_limit = 100`** — the
  published charge-limit property is 0 because no DSP response/limit update is reaching it after ADSP death.
  Do not trust the percentage/remaining time or assume a sysctl change took effect until ADSP stays alive.
- `pmset -g`: `sleep 0 (prevented by powerd)`, `displaysleep 0`, `disksleep 0`, `powernap 1`, `standby 1`,
  `lowpowermode 0` — the current autologin fix leaves the device never sleeping / screen always on (battery drain).

What stock root/Updater actually lacks:
- Kernel already provides everything `powerd`/System Settings need: `package/ShengBattery.cpp` publishes
  `IOPMPowerSource` (CurrentCapacity/MaxCapacity=100/IsCharging/ExternalConnected/Voltage/Amperage/AdapterDetails,
  CycleCount, DesignCapacity, AppleRaw*, BatteryHealth, Serial) and a child `AppleSmartBatteryPack` with
  `BatteryData` (MaximumCapacityPercent, CycleCount, DesignCapacity, PermanentFailureStatus, etc.) for macOS 27.3
  BHM. `powerd` writes `battery-health` to nvram (`[Subsystem: nvram] battery-health ... size 280`, seen at 54s).
  → No missing daemon/plist for battery %, charging, health, cycle count, or menu-bar indicator. `battery=1`+`adsp=2`
  are already in the args.
- **`UniXNU Updater` is OTA/userland only** (`gh search code battery|charge` in `TongHuaQWQ/UniXNU-Updater` → 0
  hits; description: OTA/userland updater). `userland-components.json` has no battery component. No upstream
  battery daemon/UI in the uke repo.
- **Charge limit is only a runtime sysctl**: README §3.4; `UkeDpu9Sysctl.c:216-234` exposes
  `kern.unixnu_charge_limit` → weak `uke_battery_set_charge_limit()` → `ShengBattery.cpp:810/848-852`
  (`UKE BATTERY: charge_limit updated -> %u%%`) → `ShengBattmgr.c:157-230` `sheng_battmgr_set_charge_limit()`;
  uses XM_PROP_NIGHT_CHARGING (0x37) hardware hold/bypass. Semantics: default `gChargeLimitPct = 100`
  (`ShengBattery.cpp:73`, commit 1dae483e34: stop trickle when full); `0` = disable limit / normal charging;
  valid 60–100 (`SHENG_BATTMGR_CHARGE_LIMIT_MIN/MAX=60/100`, hysteresis 2%); out-of-range clamps or rejects; not
  persisted (reboot → 100); no GUI/menu bar/LaunchDaemon. `ShengBattery` publishes `ChargeLimitPct` property and
  `BatteryData`; `ShengBattery.cpp:1045-1051` clamps boot-time setting.
- Reusable UI reference: **PianoStatus** from `lenzhang/UniXNU-xiaomipad8pro` (menu-bar telemetry/power panel,
  `chargeLimitPct` preference 50–99, `applyChargeLimit`, Aqua LaunchAgent `com.unixnu.piano-status`, built by
  `build-piano-status.sh`; fetched by t1 as `artifacts/piano-status-*`). For uke: adapt sysctl name
  `kern.unixnu_charge_limit`, UI range 60–99/100 (uke min is 60; 100 = default; 0 = off), build 16K-signed app
  bundle; may need trustcache for injected binaries; or skip the app and use a shell/Shortcuts wrapper.

Minimal complete battery plan (in order):
1. **P0 — make battery fresh:** boot with `uke-sensors=0` (or sensor pack); verify after >5 min uptime:
   `ioreg -c IOPMPowerSource -l | grep -E 'BatteryDataStale|CurrentCapacity|IsCharging|ExternalConnected'` shows no
   `BatteryDataStale`, values change with wall charging; `UKE BATTERY: refresh=` > 300 s; `UKE ADSP: failed stage=11`
   absent. Keep the 34W wall charger connected; current 17% is stale, real level unknown — don't flash/reboot until
   charging with wall charger and (if possible) battery voltage/current look sane (`UKE BATTERY: cycle=...` shows
   `chg=1`, `vbus`, `+mA`, `proto=MI FC2.0 33W`).
2. **P0 — safety:** use only the 34W wall charger for charging; PC USB SDP is 2–3W and net-negative. Avoid low-battery
   flashing. `pmset -g` shows `sleep 0` / `displaysleep 0`; set display sleep (`sudo pmset -a displaysleep 10` or
   similar) and use power-button sleep when idle to reduce drain/heat; don't disable wake/sleep.
3. **P1 — persist/apply charge limit (no compiler needed):** root LaunchDaemon + tiny shell script reading a plist:
   - `/Library/Preferences/org.unixnu.charge-limit.plist` → `LimitPct` (0 or 60–100).
   - `/Library/LaunchDaemons/org.unixnu.charge-limit.plist`: `Label=org.unixnu.charge-limit`, `ProgramArguments =
     [/bin/sh, "/usr/local/sbin/uke-charge-limit.sh"]`, `RunAtLoad=true`, `KeepAlive=false`,
     `StandardOutPath/StandardErrorPath=/Users/Shared/uke-charge-limit.log`.
   - `/usr/local/sbin/uke-charge-limit.sh` (root): read LimitPct; clamp 0/60–100; wait ~45–60 s for ADSP (or retry
     until `ioreg`/`UKE AUDIO` ready); `sysctl -w kern.unixnu_charge_limit="$L"`; log to
     `/Users/Shared/uke-charge-limit.log`; re-apply on demand or via LaunchDaemon kickstart. Since `/Library` lives on
     Data, it survives reboot; addon writes there are already supported. No trustcache needed for shell scripts.
   - Verify: `sysctl -n kern.unixnu_charge_limit`; `log show --last 5m | grep 'charge_limit updated'`; `ioreg -c
     IOPMPowerSource -l | grep -E 'ChargeLimitPct|BatteryDataStale|CurrentCapacity|Amperage|ErrorCondition'`;
     `ChargeLimitPct` should equal the set value, `BatteryDataStale` absent/false, `ErrorCondition` no longer
     CommunicationError; watch `UKE BATTERY: cycle=` show `lim=` / `smart=` / charging current fall toward 0 at
     the limit, `pmset -g batt` follow.
   - Range semantics: 80 daily (stop at 80%, bypass), 100 (default; stop trickle at full), 0 (off/default charging);
     below 60 clamps/rejects; apply a limit only while ADSP is healthy; hysteresis 2% (e.g. 80 stops at ≥80,
     resumes at ≤78).
4. **P2 — UI (optional):** port PianoStatus for a menu-bar percentage/health/charge-limit panel (or a small
   Shortcuts/AppleScript/sysctl wrapper). System Settings → Battery already shows cycle count/condition/health from
   `AppleSmartBatteryPack`; verify Health Management UI after `uke-sensors=0`. There is no need for a battery daemon
   for percentage/health; only the charge-limit control is missing upstream.
5. **P3 — clean up "stale" displays:** if `BatteryDataStale` ever persists after ADSP is healthy, check
   `UKE BATTERY: refresh=... errors=... timeouts=...` and `inbox up=0 generation=1 poisoned=0` lines, and the
   `07f85dfe2c` battery channel reconnect logic; `ShengBattery` retries incomplete snapshots.

---

## 4. Performance — first-boot/indexing + 8 GB memory pressure, not an idle GPU/CPU wall

Live 7035l over SSH:
- 18:13 (18 min uptime): load `1.06 3.10 6.90`; 18:16 (21 min): `0.66 2.09 5.71`. User's 8 min reading 8–30 was
  startup indexing/cache; 7035e's WindowServer 61% CPU/128 s belonged to the stuck/Setup-era boot (7035e before
  7035g autologin fixes), not current steady state. t4 at 19 min saw load fall 10.0 → 2.9 (5m avg) → 1.5; at 24 min
  (`live-wifi-perf-t4-5.txt`) load `0.56 1.44 4.78`.
- `top -l 3 -s 1`: CPU usage 1.15% user / 5.62% sys / **93.21% idle**; then 4.68% user / 11.5% sys / 84.26% idle.
  WindowServer 0.0% now (1:38 CPU total over ~21 min ≈ 7.8% average); coreaudiod 0.0% (13.7s CPU total; the
  earlier 85.1% ps sample was self-inflicted by t4's hung `say`/`afplay` children spinning coreaudiod — t4 killed
  pids 1390/1410/1411/1413 — plus the ps/etime artifact below; do not use it as steady-state evidence);
  mds 0.0–0.2%; 5 `mdworker_shared` processes alive at 17–21 min at 0.0% (Spotlight on Data).
  Highest steady daemon: **bluetoothd 4.3–7.3% CPU** (1:50 CPU total ≈ 9% avg over 21 min) — 7035l newly enabled
  `bluetooth=1`; opendirectoryd 3.9%, notifyd 3.5%, launchd 2.2% are transient.
  t4's `live-wifi-perf-t4-5.txt` also counted **`WS_TIMEOUTS 54`** (WindowServer timeout-ish log lines) — open lead:
  inspect `log show --last 10m --predicate 'process == "WindowServer"'`/`sample` while reproducing animation jank;
  not yet established as compositor hitches.
- dmesg live (t=1041–1239 s): `mdworker_shared` exits with `status 0x9 reason 2:9 flags 0` ×6 in the window;
  mdworker churn is still happening at 17–20 min (Spotlight indexing; `/` indexing disabled, `/System/Volumes/Data`
  enabled per `mdutil -s`). `dmesg` window has no `UKE ADSP`/`UKE BATTERY` lines (already dead since 278 s).
- Memory: `hw.memsize=7,712,079,872` (7.18 GiB); `PhysMem 7205M used (2301M wired, 303M compressor), 145M unused`;
  `vm_stat`: active 147881, inactive 145462, wired 147135, compressor-stored 129185 pages (16K pages); swapfile0 =
  1.0G, `vm.swapusage total 1024M used 214.5M free 809.5M` (24 min: 213.88M used, compressor occupied 19358 pages
  ≈ 302 MB); `swap_high_pct=60`, `pages_compressed_limit=131072`
  (2.0 GiB observed; patch comments say 163840/2.5 GiB for ≤8 GiB — verify, but 131072 is READ-ONLY per patch, do
  not try to sysctl-write it). 8 GB is the real ceiling; 12 GB SKU is the real fix for heavy multitasking.
- GPU/CPU: `kern.unixnu_gpu_dcvs` idle `lvl=3 mhz=500 busy=0% active_floor=6 eff_top=9 temp=47.7–61.5C
  early_wakes=105 therm_caps=0` (no thermal caps); `kern.unixnu_cpu_sched`: d0=1900/1900, d1=2611–2572/1401–2611,
  d2=2803/2803, l3=1593, d2_busy low (9–27) → idle CPU fine. Args already carry `gpu-power=9 gpu-dcvs=1
  gpu-preempt=2 cpufreq=4 edge-prime-cpu=7 ca-triple-buffer=1 vsync=144 uke-stall-off=1 fb-gpu=1 dpu-scanout=2`;
  `gpu-bundle-system=0` is set (fixes GPU trust; direct `/Library/GPUBundles`, no union overhead). Kernel 16K +
  NativeMetal 7035cd1 + PR102; no evidence of GPU driver bottleneck at idle. 8 GB + nearly full RAM + 1 GiB swap
  + Spotlight + Bluetooth daemon explains user-perceived slowdowns; Safari/first app launch also does one-time work.

Disk/space (productivity, not lag):
- `df -h /`: `/dev/disk3s1 2.7Gi, 2.6Gi used, 138Mi avail, 96%`; `/System/Volumes/Data`: `87Gi, 8.7Gi used, 78Gi avail,
  10%`. Root `/` shows 96% because clean baseline lacks `23fbbb37ed` (mirror Data block counts); upstream commit
  exists for this exact symptom (ASDErrorDomain Code=706 "Not enough space" when installing large apps). 7035l's
  root-space fix is missing; rebuild kernel from main or cherry-pick the patch. Data 87 GiB seed is above the 80 GiB
  recommendation but has 78 GiB free; not the current limiter.

Measurement commands (read-only, run on device via SSH; note pitfalls):
```
uptime
top -l 3 -s 1 -n 10 -o cpu -stats pid,command,cpu,mem,time,state
vm_stat; sysctl vm.swapusage vm.compressor.swap_high_pct vm.compressor.pages_compressed_limit vm.swapin_iotier_boost
sysctl kern.unixnu_gpu_dcvs kern.unixnu_cpu_sched kern.unixnu_disp_rej kern.unixnu_dpu9_ubwc_diag
ps -Ao pid,pcpu,time,comm -r | head -15          # NB: see pitfall below
sample WindowServer 3 -file /tmp/ws.sample      # while reproducing stutter (may need sudo)
sudo spindump 1 10 -file /tmp/spin.txt          # if available
log show --last 10m --style compact --predicate 'process == "WindowServer"' | tail -50
log show --last 10m --style compact --predicate 'process == "bluetoothd"' | tail -30
mdutil -s /System/Volumes/Data
log show --last 10m --style compact --predicate 'eventMessage CONTAINS "UKE BATTERY" OR eventMessage CONTAINS "mdworker"'
powermetrics -i 1000 -n 5 --samplers cpu_power,gpu_power,thermal  # if present
```
**Measurement pitfall:** device RTC/time jumped; `ps` shows `etime 02-05:13` for processes of a 21-min boot and a
single `ps %CPU` sample reported coreaudiod 85.1%. Use `top -l 2+` (second sample) or `ps -Ao time` deltas, not
one-shot `ps %CPU`/`etime`; `top` showed coreaudiod 0.0% and 13.7s total CPU. `log show --last` can also include
old persisted kernel logs from 12-28 because of the clock jump — check timestamps.

Prioritized tuning:
- **P0** `uke-sensors=0` (stops 240s SSR wait + 19x snapshot burst + ADSP death; keeps battery fresh + audio live).
  Then remeasure at 20 min; this is the main cross-cutting fix.
- **P0/P1** If Bluetooth is not needed, test `bluetooth=0` (or turn BT off): bluetoothd is the largest steady CPU
  consumer (4–7%, 1:50 CPU/21min). Tradeoff: no BT keyboard/audio; 7035l only just re-enabled `bluetooth=1`.
- **P1** Spotlight: first boot on `/System/Volumes/Data` is genuinely indexing (`mdworker_shared` churn, exits
  status 0x9). For a controlled test only: `sudo mdutil -i off /System/Volumes/Data` (re-enable later with
  `sudo mdutil -i on /System/Volumes/Data`, `mdutil -E` to rebuild); or add Privacy exclusions for big non-indexed
  trees. Do not permanently disable if you rely on Spotlight.
- **P1** 8 GB memory discipline: Safari tab limits, avoid Xcode/Electron/heavy Docker; 12 GB model is the real fix.
  Current 1 GiB swap + 303M compressor + 2.3G wired leaves ~145M unused; heavy sessions will compress/swap/jetsam.
  Don't raise `pages_compressed_limit` (READ-ONLY); if testing memory policy, use boot args per AGENTS.md
  (`vm_compression_limit=163840` is the documented ≤8 GiB default), not blind sysctls.
- **P2** Verify `WindowServer`/compositor under real interaction: `sample WindowServer`, `kern.unixnu_gpu_dcvs`
  while animating, check `early_wakes`/`therm_caps`. Only if DCVS stays at low level during UI would `gpu-dcvs=0`
  (fixed perf) be worth an A/B; default keep `1` (upstream enabled it to avoid old jank).
- **P2** Daily args: `uke-sensors=0` fits at 1022 B. To keep margin or reduce logging overhead, drop `exec-log=1`
  (or `bluetooth=1` if unused) and add `uke-sensors=0`; `log=1` writes UKELLOG1 every 2s (16 KiB → 8 KiB/s to UFS,
  ~28 MB/h) — useful for diagnosis, optional to drop for daily. **Do not drop `-v -uketextconsole` without testing**:
  BRINGUP doc says it is required to skip `gc_graphics_boot` and hand off from WindowServer; removal may break boot.
- **P2** Rebuild kernel from upstream main (≥087311a/03813f47, or v1.1.0) while preserving zz324's sensor RPC and
  our GPU addon/trustcache/args: gains Auto-Join event 55, rootfs statfs mirror, and PR#4 if cherry-picked. Biggest
  non-perf win: Wi-Fi auto-connect + correct free-space for installs. Validate boot/GPU (`gpu-bundle-system=0`) and
  revisit `uke-sensors=0` after the rebuild (upstream main still has no `uke-sensors` default).
- **P3** Optional: `pmset -a displaysleep 10` to stop always-on screen; keep `sleep 0` prevention only if sleep/wake
  is still fragile (worklog shows sleep/wake works with power button).
- Data seed: leave 87 GiB unless rebuilding Data; upstream recommendation for 128 GB is 80 GiB.

---

## 5. Wi-Fi auto-connect — missing Auto-Join event-55 fix in clean kernel; plus prior AP auth denial

Evidence:
- 7035k/7035l uses addon supplicant (`unixnu-wpa_supplicant`, `/etc/wifi/wpa_supplicant.conf`, LaunchDaemon
  `org.unixnu.wifi.supplicant.plist`), `uke-wifi=3`; `wifi-net: attached to ShengEthernet en0, mac a6:28:40:16:88:a2`,
  `en0` is a virtual ShengEthernet interface (not AirPort) → `networksetup -getairportnetwork en0` "not associated"
  is expected and not a fault. SSH 192.168.0.76 works.
- Clean kernel 7035l: `WifiNet.cpp` has **no `kEvDriverAvailable = 55`** (local zz324-full; baseline f1c1674e14
  12-29 17:36 predates commit 4235392260 12-30 05:58). Kernel binary has only Apple's DriverAvailable strings.
  Local main 087311a `WifiNet.cpp:758-761` explains: airportd creates en0 with `node->isDriverAvailable=0` and waits
  for `APPLE80211_M_DRIVER_AVAILABLE` (event 55) before allowing Auto-Join; because airportd opens its event socket
  after `sheng_wifi_net_start()`, event 55 must be re-posted (rate-limited) when airportd queries `kOpMode`.
  Without that, Auto-Join does not start at boot; clicking the SSID manually joins. This is the most likely
  technical root cause of "reboot requires manual reconnect" on 7035l, independent of keychain/Private MAC.
- Prior auth failures in 7035k log: `234.13 wlan0: authenticate …`, `234.15 denied authentication (status 1)` and
  again at `629.06/629.08`; scans increased (18 scans, BSS 18–44), strong RSSI `2462 MHz -31 dBm`. Status-1 denial
  is from the AP during auth (Private MAC/credential/AP state), not missing keychain; after user forgot/re-added and
  disabled Private MAC, connection worked. `security` CLI errors from SSH are not GUI keychain evidence.
- **t4 live `airportd` log adds a second layer** (`live-wifi-airportd-t4-6.txt`): at 01:50:35 airportd logs
  `AUTO-JOIN: No configured known networks or nearby recommended networks`, `autoJoinNotAllowedReason=33`,
  `autoJoinNotAllowedReasonDesc=EmptyKnownNetworks`; `Auto-join triggered (trigger=retry (assoc))`; then
  `AutoJoin: WiFi is associated to a network...`; stats `WiFiNetworkJoinReason = Settings`, `WiFiNetworkJoinResult = 1`,
  `hasAssocToWiFi3 = 1`, `autoJoinAbortedCount=19`, `autoJoinAbortedPerc=51`, `autoJoinAbortedRetryCount=8`.
  So at that boot the join was **initiated manually in Settings** and airportd's known-network list was empty;
  after the user re-added iHangZhou, that known-network entry must be verified as persisted. Also
  `/etc/wifi/wpa_supplicant.conf` contains only `ap_scan=1` ("Networks arrive from native Wi-Fi control channel");
  credentials/known networks live in SystemConfiguration (`/Library/Preferences/SystemConfiguration/
  com.apple.wifi.plist`, `preferences.plist`), not in the supplicant file — so forget/re-add + Private MAC off
  in the GUI is the right lever. Three contributing factors/distinguish: (a) clean kernel lacks event-55 Auto-Join
  trigger, (b) known-network list was empty/join reason=Settings at that boot, (c) PR #4 notes repeated
  DriverAvailable after link-up can cause unexpected re-evaluation/reconnect. Fix (a) via kernel, verify (b) via
  `airportd` log showing a known network and Auto-Join without `EmptyKnownNetworks`; (c) optional PR #4.
- Upstream PR #4 (`wifi/ax-link-state`, open, commits 7d03a7f/fef7f48): report 11ax PHY/channel/rate via Apple80211
  (`wdutil info` showed `PHY Mode: 11ax`, `Channel: 5g48/160`, `NSS: 2`, `MCS 8–10`, `Tx 1729–2161 Mbps` on test
  kernel); and **stop repeating DriverAvailable once linked** (only re-post before link-up, re-arm after disconnect)
  — current main 4235392260 re-posts every 15s even after link-up, which can cause airportd to re-evaluate/unexpected
  reconnect. For stability, merging PR #4 is desirable but not required for basic Auto-Join.

Most stable settings/actions:
1. GUI: System Settings → Wi-Fi → iHangZhou → Auto-Join **ON**, Private Wi-Fi Address **OFF**; forget/re-add once
   (or toggle off/on) after kernel change; "Ask to join networks" can stay off; avoid duplicate saved entries.
   After re-add, confirm airportd sees a known network (no `EmptyKnownNetworks`) and `WiFiNetworkJoinReason` is not
   only `Settings` on the next boot.
2. Kernel: rebuild from TongHuaQWQ main ≥ `4235392260` (v1.1.0) — or cherry-pick `package/WifiNet.cpp` +
   `package/ShengEthernet.cpp` changes from that commit onto zz324-full — to get event-55 Auto-Join; optionally add
   PR #4 for 11ax reporting + no post-link event-55 repeats. Verify `airportd` log shows DriverAvailable, saved
   network joins automatically after reboot without GUI click; `wdutil info` (if present) shows 11ax.
3. Don't use kernel `sheng-wifi-aj=1` as the fix: it only runs when a `join.txt` (SSID line 1, PSK line 2) exists in
   the firmware container (`WifiNet.cpp:1110-1130`; board.toml keeps it commented); plaintext PSK in payload/sidecar
   and unattended-test-only design. Not needed once event 55 is fixed.
4. If still joining manually after kernel rebuild: inspect `log show --last 10m --predicate 'process == "airportd"'`
   and `UKE WIFI CTL`/`UKE WIFI NET` kernel lines; confirm event 55 re-post is in the kernel (strings / code), and
   verify Private MAC off. AP-side status 1 may still require re-adding the network.

---

## 6. Prioritized cross-cutting action list (short)

| P | Action | Fixes | Evidence/command |
|---|---|---|---|
| P0 | Boot args `+ uke-sensors=0` (1009→1022 B; or drop `exec-log=1`/`bluetooth=1` to keep margin) | ADSP death at 278s → keeps audio alive, battery fresh (`BatteryDataStale`), charge limit effective | UkeSensorRpc.cpp `uke-sensors`; `SSR_PACK_WAIT_MS=240000`; live UkeSsrStatus + stale 17% |
| P0 | Charge only with 34W wall charger; wait/verify real SoC before flashing; set display sleep | Safety + battery | system_profiler 34W MI FC2.0; SDP 2W net-negative |
| P0 | Build/install Allenwdk `ShengAudio.driver` HAL at `/Library/Audio/Plug-Ins/HAL`, 16K sign, CDHash into trustcache; kill/restart coreaudiod | Zero CoreAudio devices | ABI identical; HAL absent from addon/seed; SPAudioDataType empty |
| P1 | Rebuild kernel from upstream main (Auto-Join 4235392260 + rootfs statfs 23fbbb37ed; optional PR#4) | Wi-Fi auto-connect at boot; `/` 96% / app install space | clean baseline f1c; WifiNet no event55; `df /` 96%, Data 78Gi free |
| P1 | Charge-limit LaunchDaemon (`sysctl -w kern.unixnu_charge_limit=80`) + prefs plist | Persist charge limit 80/100/0 | sysctl default 100 now; runtime only; Updater has no battery code |
| P1 | Test `bluetooth=0`/BT off; let Spotlight finish or temporarily disable Data indexing; 8GB discipline | Perf/bluetoothd 4–7%, mdworker churn, RAM pressure | top 84–93% idle; bluetoothd 1:50 CPU; mdworker_shared; swap 1G |
| P2 | PianoStatus port for menu-bar charge-limit UI | Full battery management UX | lenzhang/UniXNU-xiaomipad8pro piano-status; adapt sysctl/min 60 |
| P2 | USB UVC webcam experiment only | No built-in camera | needs USB host role switch (usb=4/usb-host=5), unverified |
| — | Built-in camera (OV13B10/OV08D10 + csiphy1/4 + CSID/ISP + CoreMediaIO) | Not supported; weeks-months | no upstream driver/PR; Linux/Windows references only |

## 7. Explicit unknowns / unverified
- Whether `/Library/Audio/Plug-Ins/HAL/ShengAudio.driver` loads without adding its CDHash to trustcache on 26C5035r
  (core records say trustcache; hot-install unverified).
- Whether `uke-sensors=0` leaves ADSP fully stable (no other crash path) and exactly which sensor features are lost;
  verify with a boot log >10 min. Alternative sensor pack path needs Android sensor dumps + path fix.
- Actual battery SoC/health now (17% is stale); real value will appear only after ADSP stays alive with wall charger.
- Charge-limit hardware effect after ADSP death (DSP charger-control loop stops); re-test after `uke-sensors=0`.
- Exact cause of `mdworker_shared status 0x9 reason 2:9` (sandbox/entitlement vs normal exit) and whether Data
  indexing completes; low CPU at 21 min suggests transient.
- Whether interactive jank (animations/Safari) reproduces when load is 0.66; needs `sample WindowServer` while
  reproducing. No evidence of thermal caps or DCVS floor at idle.
- Camera experimental Stage 1A/1B probe source not public; no claim beyond removed sysctl stub.
- PR #4 unmerged; not evaluated on device.
