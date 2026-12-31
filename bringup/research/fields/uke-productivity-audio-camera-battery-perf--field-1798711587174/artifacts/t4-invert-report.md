# t4-invert — falsification / live-verification report

uke 7035l · macOS 27.3 26C5035r · read-only investigation (SSH + local repos) · 2026-12-31 18:07–18:35 CST
Device clock: PST; boot = 01:55:51 PST (`sysctl kern.boottime`), sampled 12–26 min uptime.
All SSH commands were read-only; the only device processes killed were audio-test children I started (`say`/`afplay` wrapper) — see §4.1.

## TL;DR

1. **Audio is not mute/volume**: `system_profiler SPAudioDataType` has **zero devices**; `ShengAudio` IOKit node is active but `ShengAudioUserClient=0`, no `Core-Audio-Driver-Service.helper`, and `/Library/Audio/Plug-Ins/HAL` has only stock `ParrotAudioPlugin.driver`. The ShengAudio HAL bundle (`ShengAudio.driver`) is absent from the 7035l addon. This matches t1/t6's root cause; `adsp=2` is sufficient (no `audio=`/`log-audio` needed). A **second, independent** killer exists: ADSP dies at ~278 s because the sensors RPC has no pack (t5); that also freezes battery telemetry.
2. **Camera: not supported, and not a config fix.** No camera/CSI/ISP/AVFoundation driver in UniXNU (core or uke repo), no upstream issue/PR, no camera firmware in `proprietary-files.txt`. Hardware is rear **OV13B10** (13 MP) + front **OV08D10** (8 MP). Stock DT only contains QCOM camera subsystem nodes. A real driver + CoreMediaIO/AVFoundation port is a weeks–months project; USB UVC webcam is the only short-term possibility (unverified).
3. **Battery**: kernel/`powerd` already provide percentage, charging, health, cycle count (25), SoH 100 %, 8850 mAh, 34 W MI FC2.0 adapter. What is missing is charge-limit **persistence/UI** (Updater has no battery code). A live/code mismatch (`ChargeLimitPct=0` vs sysctl 100) is caused by a **kernel reset bug** in the reconnect path: the limit is silently lost on ADSP reconnect (including the 278 s SSR crash) while the sysctl still reads 80. Minimal fix: `uke-sensors=0` first, then a root LaunchDaemon that (re)applies `sysctl -w kern.unixnu_charge_limit=80` periodically, or a 1-line kernel re-apply in the `transportGeneration` branch.
4. **Perf**: load at 8–12 min is real first-boot work (Spotlight on Data + first app/Safari launches + icon cache), and it **settles**: 10.0 → 2.9 (5 min) → 1.3 (15 min) → 0.4–1.4 (25–26 min), 90 %+ idle. My earlier "persistent hogs" were **contaminated by my own hung `say`** (coreaudiod 85 %) and a heavy `log show` (WS timeouts at 02:14); retracted. Steady costs: `bluetoothd` 4–6 % (7035l `bluetooth=1`), kernel_task ~3.6 %, mdworker churn on `/System/Volumes/Data` at 26 min. Genuine UI-stall evidence: 5 CoreAnimation fence/sync timeouts at 02:06:10–11, ~40 s after Safari's first launch (02:05:30). Memory is tight (7.18 GiB; compressor 128–130 k pages vs 131,072-per-segment; swap 1 GiB / ~212 Mi used) and root `/` is 96 % full (138 Mi) — the latter is a missing kernel statfs fix (`23fbbb37ed`) and breaks app installs.
5. **Wi-Fi auto-connect**: known networks **are persisted** (`/Library/Preferences/com.apple.wifi.known-networks.plist`; airportd at 02:04:03 current boot sees `iHangZhou`, `privateMAC user=off`), and the 01:50:35 "EmptyKnownNetworks" log is from the **previous** session (boottime 01:55:51) — do not attribute it to this boot. Current boot still joined manually (`WiFiNetworkJoinReason=Settings`) and airportd marks the network **`DeferredTKIP`** because it is `wpa2-personal-mixed`. Three layers: (a) live kernel baseline lacks upstream event-55 Auto-Join fix `4235392260` (t5); (b) macOS defers auto-join for TKIP/mixed APs; (c) open PR #4: post-link DriverAvailable repeats every 15 s. Best settings: fix kernel (main ≥ 4235392260 + PR #4), make AP WPA2-AES-only or WPA3 (remove TKIP), Private Wi-Fi Address off, Auto-Join on, forget/re-add once.

---

## 1. Audio — what I independently verified

Live artifacts: `live-probe-t4-1.txt`, `live-audio-hal-t4.txt`, `live-perf-audio-t4-3.txt`.

```
system_profiler SPAudioDataType
Audio:
    Devices:            # empty

ls /Library/Audio/Plug-Ins/HAL
ParrotAudioPlugin.driver      # stock only; no ShengAudio.driver
ls /System/Library/Audio/Plug-Ins/HAL
AirPlay.driver AppleAOPAudioPlugin.driver AppleAVBAudio.driver ... (11 stock, no Sheng)
ioreg -r -c ShengAudio
+-o ShengAudio <class ShengAudio, registered, matched, active, busy 0>
    "NativeSandboxGrantProcess" = "coreaudiod,com.apple.audio.Core-Audio-Driver-Service.helper"
    "IOUserClientClass" = "ShengAudioUserClient"
```

- `ShengAudioUserClient` class instance count = **0** in the IOKit diagnostics blob; no `com.apple.audio.Core-Audio-Driver-Service.helper` process; `coreaudiod` (pid 290) runs.
- 7035l addon (40 entries) has no `Library/Audio/...` entry (see t1's extracted addon / `list_addon_7035l.py` result); only `GPUBundles`, `Shader Cache.app`, `bootshim`, icon-cache/shader-cache daemons, BT, AutoLogin, WiFi supplicant, SSH.
- `board.toml [payload.runtime]` has no `audio_tool`/`audio_target`; t6 found the compatible HAL in `Allenwdk/UniXNU-uke@84197ad` (`hal/ShengAudioPlugIn.c`, 46.5 KB, TARGET_OS_OSX branch) with byte-identical `ShengAudioAbi.h` (v1; 2 ch out / 1 ch in; 48 kHz; 480-frame period; 65536-frame rings).
- Core runtime builder `build-boot-runtime.py:562-585` stages the driver to `Library/Audio/Plug-Ins/HAL/<driver>` in the addon only when `audio_tool`/`audio_target` are set; this is exactly what is missing.
- **Not a mute/volume/default-device problem**: zero CoreAudio devices means applications never reach the kernel ring; `say`/`afplay` block indefinitely (my `say` ran >5 min until killed; while it hung `coreaudiod` showed 84.7 % — do not use that as steady-state).
- `adsp=2` is sufficient for `UkeAudioProbe` (`package/UkeAudioProbe.cpp:1047` requires `adsp >= 2`); there is no `log-audio` boot arg in this tree, and `audio=` is not parsed by uke's probe. Useful existing knobs: `audio-tone=1` plays a boot tone without userspace (line 1011; hardware-only validation), `uke-mic=0` disables mic (line 764).
- Kernel evidence in 7035k (t5): `UKE AUDIO: fs19xx found=4 mask=0xf ids=2900/2900/2900/2900 pins=0x3f`, `UKE MIC: WCD939x ready id=0223`, `ShengAudio service published, entering serve loop`, TDM graphs opened/mapped; ADSP stage 11 ready at 36.2 s. So both kernels and DSP path did come up initially.
- **Second root cause (t5, verified)**: at 278.36 s `UKE SSR: [sensors] rpc no file pack`, missing `/vendor/etc/sensors/sns_reg_config` and `$ADSP_LIBRARY_PATH/oemconfig.so`; `UKE ADSP: failed stage=11 error=-5`; channel lost. `SSR_PACK_WAIT_MS=240000` explains the deterministic ~276–278 s. Kills audio (even after HAL fix) AND battery manager channel. `uke-sensors=0` disables the SSR path (`UkeSensorRpc.cpp`).
- Expected verification after HAL install + ADSP stay-alive:
  - `system_profiler SPAudioDataType` lists the ShengAudio device (output + input); `ioreg -r -c ShengAudio` shows an open user client; `ps aux | grep Core-Audio-Driver-Service.helper` shows the helper.
  - `log show --predicate 'process == "coreaudiod"'` shows plug-in load; kernel log shows `UKE AUDIO: ...` and no `UKE ADSP: failed stage=11`.
  - Playback test with a hang guard: `perl -e 'alarm 8; exec @ARGV' /usr/bin/afplay /System/Library/Sounds/Ping.aiff` and `perl -e 'alarm 8; exec @ARGV' /usr/bin/say hello`; a working HAL returns promptly.
- Fix ownership: t6 (HAL build/sign/trustcache) + t1 (addon/board.toml/audio_target) + t5 (`uke-sensors=0`). I did not find `log-audio`/`adsp=3` requirements; the bootarg `adsp=2` is right.

## 2. Camera — definitive support audit

Evidence:
- `UniXNU/UniXNU` tree (3,093 entries; saved in `unixnu-core-tree.txt`): no camera/CSI/ISP/sensor driver, no AVFoundation/CoreMediaIO camera code. Core `docs/porting/video.md` covers video decode (Iris), not camera; `docs/devices/uke.md` has no camera section.
- Device repo `drivers/`: Adreno740, AdrenoMetal, AppleKeyStoreState, ArmCpu, ArmDTPlatform, Ath12kWifi, GopFramebuffer, NativeNovatekTouch, NativeUfs, QcaBluetooth, QcomDwc3, QcomIris, ShengHidInput, ShengUfs, UkePreflight — **no camera driver**. `package/` has no camera/ISP code. `proprietary-files.txt` has no camera firmware.
- Stock `uke.dtb`/`vendor_boot.img` do contain QCOM camera *subsystem* nodes (`qcom,cam-cpas@ac13000`, `qcom,cam-isp`, `cam-icp`, `csiphy0..4`, `cam_sensor_mclk*`, `cci_i2c_*`), i.e. the hardware exists and is described, but no OS-side driver uses it.
- Upstream issues/PRs: `TongHuaQWQ/UniXNU-uke-macOS` has 3 issues (5 open: a thank-you/feature request incl. performance; 2 closed battery/boot) and 2 PRs (PR #1 merged build fixes; PR #4 open Wi-Fi) — **nothing camera**. GitHub search for `uke camera` / `unixnu camera` returns no UniXNU camera work.
- Hardware (Xiaomi FAQ + `linuxgamer/uke-linux-hardware-support#1`, which documents "OV13B10 (rear) & OV08D10 (front) sensors, GPIOs, buses, and power rails"): rear **OV13B10** 13 MP 1/3.06" f/2.2 AF; front **OV08D10** 8 MP 1/4" 1.12 µm f/2.28. ([Xiaomi FAQ](https://www.mi.com/tw/support/faq/details/KA-539393/), [Xiaomi Pad 7 specs](https://www.mi.com/global/product/xiaomi-pad-7/specs/))
- What a port needs (no upstream reference): sensor drivers over CCI/I2C for OV13B10/OV08D10; CSI PHY/CSID timing; CAMSS/CPAS/ISP/ICP firmware load (ADSP/PAS is already used for audio/battery/sensors; camera has its own ICP/ISP firmware and SMMU contexts); a CoreMediaIO DAL plug-in (or DriverKit camera provider) exporting AVFoundation devices; plus photo/video pipelines. This is weeks–months, requires camera firmware/sensor init dumps from Android (not committed), and is high risk to ADSP stability (which already crashes on the sensors SSR path). **No promise of near-term built-in camera.**
- Short-term workaround: USB UVC webcam. `board.toml` prelink retains `com.apple.UVCService` (line 536) and `AppleUSBXHCI`/`IOUSBHostFamily`; but using the tablet as USB host requires role switch (`usb=4`/`usb-host=5`; current `usb=1`) and is unverified on 7035l (t5 §6 P2). Test with a UVC webcam before relying on it (check `ioreg -c UVCService` / `system_profiler SPCameraDataType` after plugging).

## 3. Battery — what exists, what is missing, and the charge-limit reset bug

Live (`live-battery-t4.txt`, `live-probe-t4-1.txt`):
- `pmset -g batt`: AC Power, 17 %, charging, 1:02 remaining. `ShengBattery` IOReg node publishes: `CurrentCapacity=17`, `IsCharging=Yes`, `ExternalConnected=Yes`, `FullyCharged=No`, `CycleCount=25`, `StateOfHealth=100`, `Health=Good`, `BatteryHealth=Good`, `DesignCapacity=8850`, `NominalChargeCapacity=8850`, `AppleRawMaxCapacity=8850`, `Temperature=4100` (41.0 °C), `Voltage=3883 mV`, `Amperage=7133 mA`, `ChargeLimitPct=0`, `SmartChgRaw=0`, `BatteryDataStale=Yes`, `ErrorCondition="CommunicationError"`, `BatteryAuthentic=Yes`, `PermanentFailureStatus=0`.
- `BatteryData` child dict: `CycleCount=25`, `StateOfHealth=100`, `Health=Good`, `DesignCapacity=8850`, `NominalChargeCapacity=8850`, `PermanentFailureStatus=0`, `Authentic=Yes`, `StateOfCharge=17`.
- Adapter: `MI FC2.0 Charger`, `LiveWatts=34`, `MaxWatts=33`, `InputCurrentLimit=4000 mA`, `AdapterVoltage=8787 mV`, `ChargePumpVoltage=8749 mV`, `PdVerified=Yes`, `FastChargeActive=Yes`, `Manufacturer=Xiaomi`.
- `kern.unixnu_charge_limit: 100`.
- **Stale caveat (t5)**: ADSP died at 278 s; `BatteryDataStale=Yes`, `BatteryDataStale` error, `refresh` stopped at 278.29 s. The 17 %/1:02/7.13 A numbers are the last snapshot; real SoC must be re-checked after `uke-sensors=0` (or sensor pack) keeps ADSP alive. Also `pmset -g` shows `sleep 0`/`displaysleep 0`/`disksleep 0` (prevented by powerd) — the autologin fix leaves screen always on; set display sleep.
- **Already complete in kernel/stock root**: powerd + IOPMPowerSource/AppleSmartBatteryPack publish percentage, charging state, health, cycle count, condition — `system_profiler SPPowerDataType` works for t5 (my earlier SPPowerDataType run hung >60 s over SSH while ADSP was dead; t5 got it working; treat long-hang as a diagnostic red flag, not proof of absence). `powerd` writes `battery-health` to nvram. No missing battery daemon/plist is needed for %/health/cycle/menu bar.
- **Missing**:
  - `UniXNU-Updater` has **no battery/charge code** (repo tree 23 entries: updater/OTA/trust only; README lists AppleAuthStore/GPU/rotation/NPU/VPN side, no battery). `userland-components.json` has no battery component.
  - No LaunchDaemon/plist to persist a charge limit across reboot or re-apply after ADSP reconnect. The limit is runtime `sysctl` only (60–100 valid, 0 = off/default, 100 = normal stop-trickle; 2 % hysteresis), or boot arg `charge-limit=<pct>` (default 100).
  - No GUI/菜单栏 control for the limit; System Settings → Battery should show health/cycle from `BatteryData` once ADSP is alive (verify).
  - **Kernel bug I found (independent of ADSP death)**: `gChargeLimitPct` defaults to 100 (`ShengBattery.cpp:73`), but `sheng_battmgr_set_charge_limit()` is called only in `startBattery` and on `charge_limitDirty`/channel-lost. The **transport-generation branch** (`ShengBattery.cpp:817-825`) calls `sheng_battmgr_init()` (memset → `charge_limit_pct=0`), sets sdp_limit/fastchg/auth, but **does not re-apply `gChargeLimitPct`**. On first channel-up (and every ADSP SSR/reconnect) `bm.charge_limit_pct` becomes 0 while `gChargeLimitPct`/sysctl still reads the old value. Live proof: `ChargeLimitPct=0` vs `sysctl=100` (the 7035l battery channel came up through this branch; t5's "no DSP response after ADSP death" also contributes to staleness). Consequence: a user-set 80 % limit or `charge-limit=80` boot arg is silently lost at the next ADSP reconnect (the 278 s SSR is deterministic), even though `sysctl -n kern.unixnu_charge_limit` still says 80.
- **Minimal complete plan** (in addition to t5's plan; no compiler needed for P1):
  1. **P0 safety/staleness**: use only the 34 W wall charger; PC USB SDP 2–3 W is net-negative. Boot with `uke-sensors=0` (or build a sensor pack) so ADSP survives; after >6 min verify: `ioreg -l -w0 -r -c ShengBattery | grep -E 'BatteryDataStale|ErrorCondition|CurrentCapacity|Amperage|ChargeLimitPct|StateOfHealth|CycleCount'` has no stale/CommunicationError and values move; `sysctl -n kern.unixnu_charge_limit`; `pmset -g batt`. Do not flash/reboot at unknown low SoC. Set `sudo pmset -a displaysleep 10` (or your preference).
  2. **P1 charge-limit daemon** (root; Data survives reboot; no trustcache needed for `/bin/sh`):
     - `/Library/Preferences/org.unixnu.charge-limit.plist`: `LimitPct` = 80 (or 100/0).
     - `/usr/local/sbin/uke-charge-limit.sh`: read LimitPct, validate 0/60–100, `sysctl -w kern.unixnu_charge_limit="$L"`, log to `/Users/Shared/uke-charge-limit.log`. Because of the reset bug and ADSP SSD, re-assert periodically (e.g. `StartInterval=60`) rather than only `RunAtLoad`; write only when `sysctl -n` differs **or** after `UKE ADSP` reconnect. `sysctl -w` is idempotent: `uke_battery_set_charge_limit` always sets dirty and wakes the inbox, so a periodic rewrite re-applies the limit after a reset.
     - `/Library/LaunchDaemons/org.unixnu.charge-limit.plist`: `Label=org.unixnu.charge-limit`, `ProgramArguments=[/bin/sh, /usr/local/sbin/uke-charge-limit.sh]`, `RunAtLoad=true`, `StartInterval=60`, `KeepAlive=false`, stdout/stderr `/Users/Shared/uke-charge-limit.log`.
     - Verify hardware effect: kernel log `UKE BATTERY: charge_limit updated -> 80%` (or `lim=` in `UKE BATTERY: cycle=`); `sysctl -n kern.unixnu_charge_limit` = 80; `ioreg ... | grep -E 'ChargeLimitPct|SmartChgRaw'` should reflect 80 and later 1 (hold) near 80 %; at ~80 % current should fall to ~0 / bypass (`XM_PROP_NIGHT_CHARGING 0x37`), resume at ≤78 %.
     - Better kernel fix (1 line): in the `transportGeneration` branch after `sheng_battmgr_init(&self->bm)`, call `sheng_battmgr_set_charge_limit(&self->bm, __atomic_load_n(&gChargeLimitPct, __ATOMIC_ACQUIRE));` (same as the channel-lost branch at line 810). Also consider publishing `ChargeLimitPct` from `gChargeLimitPct` so ioreg is truthful. This makes boot arg + sysctl survive reconnects; the daemon then becomes optional for persistence (still useful for GUI).
  3. **P2 UI**: port PianoStatus from `lenzhang/UniXNU-xiaomipad8pro` (menu-bar %/health/charge-limit; adapt sysctl name, range 60–100/0, 16K codesign/trustcache as needed), or simplest: a Shortcuts/AppleScript shell wrapper calling `sysctl -w kern.unixnu_charge_limit=80`. Updater does not cover this.
  4. **P3 observability**: log `UKE BATTERY: cycle=... pct=... chg=1 ext=1 ...` (kernel UKELLOG1) and `ioreg` snapshot once daily; if `BatteryDataStale` persists after ADSP is alive, inspect `UKE BATTERY: refresh=... errors=... timeouts=...` and `inbox up= generation= poisoned=`.
- Safety: limit only 0 or 60–100; 0 disables hold; 100 = normal; 80 is the daily choice; hysteresis 2 % (80 stops at ≥80, resumes ≤78); apply only while ADSP is healthy; keep charger/tablet ventilated; 41 °C during 7 A charge is plausible but watch for thermal (`pmset -g therm`, `UKE BATTERY ... temp=`). Do not trust the stale 17 %/remaining time until ADSP stays alive.

## 4. Performance / 8 GB — timeline, falsification, tuning

### 4.1 Measured timeline (device clock PST; boot 01:55:51)

| uptime | load avg (1/5/15) | notes |
|---|---|---|
| 12 min (02:07) | 1.59 / 7.93 / 10.01 | post-login startup; my `say`/`afplay` probe soon after |
| 18 min (02:13) | 1.06 / 3.10 / 6.90 | WS/coreaudiod/WallpaperAerials 0.0 % in ps; `log`/`top` are my probes |
| 24 min (02:19) | 0.56 / 1.44 / 4.78 | near idle |
| 25 min (02:21) | 0.91 / 1.31 / 4.41 | top: bluetoothd 5.6 %, kernel_task 3.6 %; log/top are my probes |
| 26 min (02:22) | 1.35 / 1.40 / 4.22 | mdworker_shared still spawning (new PIDs 2280/2448/2449) |

- So the user's 8–30 load at 8 min is real startup work and it decays by ~18–20 min. 7035e's WindowServer 61 %/128 s was the stuck/Setup-era boot (t5), not current steady state.
- **Retraction of my own early claim**: the 12-min `ps` snapshot showed coreaudiod 84.7 %, WindowServer 94.5 %, WallpaperAerialsExtension 126.8 %, Calendar 100.4 %. These were **not** persistent: the `say`/`afplay` children I spawned at ~02:08 hung on zero audio devices and spun coreaudiod (I killed 1390/1410/1411/1413; coreaudiod → 0.0 %, 13.7 s total CPU); `ps` `pcpu`/`etime` on this boot are also distorted by the RTC clock jump (`etime 02-05:xx` for 20-min-old processes). Use `top -l 2+` second samples or CPU-time deltas, not one-shot `ps %CPU`.
- **Genuine UI-stall evidence**: `WindowServer` logged 39 timeout lines since boot:
  - 5 at **02:06:10–11**: `[coreanimation:Render] timed out fence 725849474239`, `synchronize timed out ... req r16(0)`, `req r18(0)`. Safari (pid 1104) launched at **02:05:30** (and logged `ctkd ... ACMContextCreate failed: -5`, `LAContext.externalizedContext failed`, softwareupdate entitlement errors) → the first Safari launch coincides with CoreAnimation fence/sync timeouts ~40 s in. This is real user-facing first-launch stall (not necessarily every launch; Safari stayed running).
  - 34 at **02:14:20–21**: 1 fence + 33 `transaction NN timed out`; this coincides with **my own heavy `log show`** (pid 1755, 66 % CPU, 51 MB) and a new WindowServer client (pid 1768). Exclude this cluster from steady-state evidence; it shows the compositor stalls under CPU contention. Don't run heavy `log show` while judging UI smoothness.
- **Steady CPU after settling**: bluetoothd 4.3–5.6 % (2:10 CPU over 25 min; 7035l's `bluetooth=1` is the largest steady consumer), kernel_task ~3.6 %, everything else ≤1 %. 90 %+ idle. `bluetoothd` cost is the clearest easy win if BT is not needed.
- **Spotlight**: `mdutil -s /` = Indexing disabled; `mdutil -s /System/Volumes/Data` = **Indexing enabled**. `mds` ~14 s CPU, `mds_stores` ~20 s, `corespotlightd` ~10 s total, and `mdworker_shared` keeps spawning at 26 min (dmesg around 17–20 min shows workers exiting `status 0x9 reason 2:9`). So "Data indexing is still running at 20–26 min" is true (t2's "Spotlight not running" only holds for `/`).
- **Memory (7.18 GiB)**: PhysMem ~7.1–7.2 GB used; wired ~2.3 GB; anonymous ~130 k pages; compressor: `vm.compressor.pages_compressed` 128,377–130,058, `pages_compressed_limit` 131,072 (read-only per-segment; patch comment says 163,840/2.5 GiB total for ≤8 GiB — verify, do not sysctl-write), `swap_high_pct=60`, `vm.swapusage total=1024M used≈212M`, `memory_pressure` reports 62–64 % free (Apple's formula). `Pages occupied by compressor` ~19 k pages ≈ 300 MB. Not OOM at idle, but heavy Safari/Electron/Xcode will push compression/swap/jetsam. `vm_compression_limit` is not a sysctl (`unknown oid`); pass as boot arg if testing (documented ≤8 GiB default 163840).
- **GPU/CPU not the idle wall**: `kern.unixnu_gpu_dcvs`: idle `lvl=3 mhz=500 busy=0% active_floor=6 eff_top=9`, under load reached `lvl=9 mhz=950`, temp 48–61.5 °C, `therm_caps=0`, `early_wakes` 101→105. `kern.unixnu_cpu_sched`: d0=1900, d1=1401–2611, d2=2803, l3=1593; `d2_busy` 9–27 idle, 1000 at startup. `kern.unixnu_disp_rej: rej=0`; AGX user clients attached for WindowServer, Dock, Finder, MenuBarAgent, NotificationCenter, Assistive Control, System Settings, Siri AI. NativeMetal V2 `7035cd1f...` (gpu-build.json in addon), PR #102 Safari >2 GiB OOM fix included. No evidence DCVS/CPU frequency is stuck low; `vsync=144`, `ca-triple-buffer=1`, `fb-gpu=1`, `dpu-scanout=2`, `gpu-dcvs=1`, `gpu-power=9`, `gpu-preempt=2`, `cpufreq=4`, `edge-prime-cpu=7` are already the tuned set.
- **Inherent limits**: CPU GB6 1,302/3,925; Metal 10,561 (README); 8 GB; 8+128 GB is UFS 3.1 single-doorbell (no MCQ) → cold app/Safari launches slower than the 256 GB UFS 4.0 reference. 12 GB SKU is the real fix for heavy multitasking.

### 4.2 Root disk / install space (productivity blocker, not lag)
`df -h /`: 2.7 GiB, 2.6 GiB used, **138 MiB free, 96 %**; `/System/Volumes/Data`: 87 GiB, 8.7 GiB used, 78 GiB free. Clean-kernel baseline lacks upstream `23fbbb37ed` (rootfs statfs mirrors Data block counts; t5), which causes "not enough space" (`ASDErrorDomain Code=706`) for large app installs even though Data is 90 % free. Rebuild/cherry-pick from upstream main (local main 087311a has it).

### 4.3 Measurement commands (read-only; copy/paste-safe via SSH stdin script; see `t4-invert-verify.sh`)
```
date; uptime; sysctl -n kern.boottime; sysctl -n vm.loadavg vm.swapusage
top -l 2 -n 15 -stats pid,command,cpu,mem,time,state | tail -20
ps -Ao pid,pcpu,time,comm -r | head -20            # only alongside top; RTC makes etime/pcpu misleading
sysctl kern.unixnu_gpu_dcvs kern.unixnu_cpu_sched kern.unixnu_disp_rej
sysctl vm.compressor.swap_high_pct vm.compressor.pages_compressed vm.compressor.pages_compressed_limit
vm_stat | grep -E 'Pages free|active|inactive|wired|compressor|File-backed|Anonymous'
memory_pressure | tail -6
mdutil -s / /System/Volumes/Data; ps -Ao pid,pcpu,time,comm | grep -E 'mdworker|mds|corespotlightd'
/usr/bin/log show --start "$(date -j -f '%a %b %d %H:%M:%S %Y' "$(sysctl -n kern.boottime | sed -E 's/.*\{ sec = ([0-9]+).*/\1/' | xargs -I{} date -r {} '+%a %b %d %H:%M:%S %Y')" '+%Y-%m-%d %H:%M:%S')" --style compact --predicate 'process == "WindowServer" AND eventMessage CONTAINS "timed out"' | tail -20
# while reproducing jank only: sudo sample WindowServer 3 -file /tmp/ws.sample; sudo spindump 1 10
```
Pitfalls: use `/usr/bin/log` (zsh has a `log` builtin); complex predicates need a bash stdin script because Windows SSH strips quotes; `--last` includes pre-boot logs from the old RTC; heavy `log show` itself causes WindowServer timeouts; avoid `say`/`afplay` until the HAL exists (they hang).

### 4.4 Prioritized tuning
- **P0 — `uke-sensors=0`** (cross-cutting; t5): stops the 240 s SSR wait + ADSP death; keeps audio and battery/charge control alive. Args 1009→1022 B; drop `exec-log=1` or `bluetooth=1` if margin is needed.
- **P0/P1 — Bluetooth off when unused** (`bluetooth=0` or GUI off): eliminates the largest steady CPU consumer (4–6 %, ~2 min CPU/25 min). Trade-off: no BT keyboard/audio; 7035l just enabled `bluetooth=1`.
- **P1 — Spotlight/Data**: let it finish (mdworker churn at 26 min); for a controlled test `sudo mdutil -i off /System/Volumes/Data` (re-enable with `-i on`, `-E` rebuild); add Privacy exclusions for large trees if search is not needed. `/` is already disabled; don't expect zero mdworker activity until Data indexing completes.
- **P1 — 8 GB memory discipline**: limit Safari tabs, avoid Xcode/Electron/Docker concurrent; if testing memory policy use boot args (`vm_compression_limit=163840`, `vm_swap_high_pct` 30–90), not sysctl writes to read-only limits. 12 GB model is the real fix.
- **P1 — appearance**: use a still wallpaper (not Aerial) and enable Reduce Motion (System Settings → Accessibility → Display) for lower compositor/GPU cost; this is low risk. First login after a GPU-addon change rebuilds icon cache once (`org.unixnu.icon-cache.generation` only clears when `gpu-build.json` hash changes); after that it is skipped, so slow first login is one-time.
- **P2 — WindowServer stalls**: collect `sample WindowServer` + `kern.unixnu_gpu_dcvs` while reproducing; 5 fence/sync timeouts at Safari first launch (02:06) are the only clean signal so far. Only A/B `gpu-dcvs=0` if DCVS stays low during UI; default keep `1`. `uke-stall-off=1` only disables the stall sampler (diagnostic), no perf effect; keep `vsync=144`/`ca-triple-buffer=1`/`fb-gpu=1`/`dpu-scanout=2` unless A/B proves otherwise; keep `-v -uketextconsole` (boot handoff).
- **P2 — kernel rebuild from upstream main** (≥087311a/03813f47, v1.1.0): gains Auto-Join event 55 (`4235392260`), rootfs statfs (`23fbbb37ed`), plus optional PR #4. Preserve zz324 sensor RPC/args/GPU addon/trustcache; re-verify boot. This is the biggest non-perf win (Wi-Fi auto-connect + correct free space).
- **P3 — reduce persistent logging for daily use**: `log=1` writes ~8 KiB/s to UFS (~28 MB/h); drop `exec-log=1`/`log=1` only after diagnosis, keeping a rollback path.
- Don't: disable `gpu-dcvs`, change `vsync`/triple-buffer blindly, raise `pages_compressed_limit` (read-only), touch `uke-stall-off=1`, or run heavy `log show` while judging smoothness.

## 5. Wi-Fi auto-connect — corrections and evidence

Live artifacts: `live-wifi-perf-t4-5.txt`, `live-wifi-airportd-t4-6.txt`, `live-wifi-currentboot-t4-7.txt`.

- **Known networks are persisted**: `/Library/Preferences/com.apple.wifi.known-networks.plist` exists (also on `/System/Volumes/Data/...`); `com.apple.airport.preferences.plist` has `PrivateMACAddressModeSystemSetting=0`. At **02:04:03** (current boot; boottime 01:55:51) airportd logs:
  - `AUTO-JOIN: Known network 'wifi.network.ssid.iHangZhou' is deferrable (reason=DeferredTKIP, network=(iHangZhou ... security=wpa2-personal-mixed, privateMAC=[9a:c8:3f:ca:02:f1 (2027-12-31 01:50:36), user=off (2027-12-28 21:11:03)] ...))`
  - `AUTO-JOIN: Already associated and network transition is not allowed (...)`; `Auto-join COMPLETED ... result=1`.
  - Stats from the 02:04 session: `WiFiNetworkJoinReason = Settings`, `WiFiNetworkJoinResult = 1`, `WiFiNetworkJoinFailure = 0`, `isAssociatedAtSessionStart = 0`, `hasAssocToWiFi3 = 1`; earlier boot stats include `assoc_failure=8`, `autoJoinCount=37`, `autoJoinAbortedCount=19`, `autoJoinDidJoinPerc=0`.
- **Correction to the 01:50:35 "EmptyKnownNetworks" reading**: those lines are from the **previous session** (timestamp 01:50:35 is 5 min *before* the current boot 01:55:51; `--last 30m` includes old RTC-time logs). They do not prove the current boot lacks saved networks. Current boot's airportd sees `iHangZhou` and its known-network entry; the manual join is evidenced by `WiFiNetworkJoinReason=Settings`/`isAssociatedAtSessionStart=0` at 02:16. So the two real blockers are (a) TKIP deferral and (b) event-55/kernel autojoin trigger, not a missing known-network list.
- **DeferredTKIP** is the direct explanation for "auto-join doesn't happen at boot / delayed": macOS defers joining a known WPA/WPA2-mixed (TKIP) network. The AP's `wpa2-personal-mixed` (group cipher TKIP, shown in airportd's rsn/wpa dump: `wpa=[mcast=ccmp, ucast={ccmp}]`? actually mixed) causes this. Making the AP WPA2-PSK **AES/CCMP-only** (disable TKIP; or WPA3) removes the deferral. This is AP-side; Private MAC off is already set (`user=off`) and the current en0 MAC is the hardware-like `a6:28:40:16:88:a2`.
- **Kernel layer (t5)**: live 7035l kernel baseline predates upstream `4235392260` (Auto-Join: DriverAvailable event 55 on `kOpMode`, idle disassoc, <=4B GET...). `WifiNet.cpp:758-770` in local main re-posts event 55 every 15 s *forever* (even after link-up) to unblock airportd's Auto-Join; without event 55 airportd may never leave `DriverUnavailable`. Rebuild from main (or cherry-pick `4235392260`) is the technical fix. **PR #4** (open, `wifi/ax-link-state`, fef7f48) limits the repeat to link-not-up (plus 11ax PHY/channel/rate reporting); cherry-pick after merge for stability/11ax.
- Prior `wlan0: authenticate ... denied authentication (status 1)` at 234 s/629 s (7035k) is AP-side auth rejection (credential/Private-MAC/AP state), not a keychain CLI issue; forget/re-add + Private MAC off fixed connectivity. `security` errors over SSH are not GUI keychain evidence.
- **Most stable settings/actions**:
  1. AP: disable TKIP; use WPA2-AES (CCMP) or WPA3-SAE; keep 2.4/5 GHz same SSID if desired. This alone removes `DeferredTKIP`.
  2. macOS: System Settings → Wi-Fi → iHangZhou → Auto-Join ON; Private Wi-Fi Address OFF; forget/re-add once after the kernel change; avoid duplicate entries.
  3. Kernel: rebuild from main ≥4235392260 (ideally + PR #4); after boot verify `log show --start <boot>` has `Known network ...` without `DeferredTKIP`, `Auto-join COMPLETED ... result=1` without a user join, and `wdutil info` shows 11ax (PR #4).
  4. No `sheng-wifi-aj=1`: it only works with a `join.txt` (plaintext SSID/PSK) in the firmware container and `sheng_wifi_file` has no file service on this board (`WifiAth11k.cpp:686-692`); the Settings/airportd path is the proper one.
  5. Verify known networks: `plutil -p /Library/Preferences/com.apple.wifi.known-networks.plist | grep -i iHangZhou`; `log show --start ... --predicate 'process == "airportd"' | grep -E 'DeferredTKIP|Auto-join COMPLETED|WiFiNetworkJoinReason'`.

## 6. Prioritized cross-cutting list (my recommendation to lead)

| P | Action | Fixes | Verification |
|---|---|---|---|
| P0 | Boot args `+ uke-sensors=0` (or sensor pack) | ADSP death at 278 s → audio stays alive, battery fresh, charge limit effective | `ioreg -c ShengBattery` no `BatteryDataStale`; `UKE ADSP: failed stage=11` absent >10 min; `UKE BATTERY: refresh=` >300 s |
| P0 | Wall charger 34 W only; verify real SoC after fix; set display sleep; don't flash at unknown SoC | Battery safety | `pmset -g batt`; `UKE BATTERY: cycle=`; `pmset -g therm` |
| P0 | Install `ShengAudio.driver` HAL (Allenwdk v1 HAL, 16K sign, trustcache) at `/Library/Audio/Plug-Ins/HAL`; restart coreaudiod | Zero CoreAudio devices | `system_profiler SPAudioDataType` non-empty; `ioreg -c ShengAudio` user client opens; `afplay`/`say` under `alarm` |
| P1 | Rebuild kernel from main (event 55 `4235392260`, rootfs `23fbbb37ed`, optional PR #4) | Wi-Fi auto-connect; `/` 96 % app-install space | airportd Auto-join; `df -h /`; `wdutil info` |
| P1 | Charge-limit LaunchDaemon + plist (60–100/0; periodic re-assert) and/or kernel re-apply in `transportGeneration` branch | Persist 80 % limit across reboot/ADSP reconnect | `sysctl -n kern.unixnu_charge_limit`; `UKE BATTERY: charge_limit updated`; `ChargeLimitPct`/`SmartChgRaw`; current falls near cap |
| P1 | BT off if unused (`bluetooth=0`); let Data Spotlight finish; still wallpaper/Reduce Motion; 8 GB discipline | Steady CPU (bluetoothd 4–6 %), mdworker churn, RAM pressure, compositor load | `top -l 2`; `mdutil -s /System/Volumes/Data`; `vm_stat`/`memory_pressure`; `WindowServer` timeout count |
| P2 | AP WPA2-AES-only/WPA3; Auto-Join on; Private MAC off; forget/re-add | DeferredTKIP / AP status-1 auth | airportd: known network, no DeferredTKIP, Auto-join COMPLETED without Settings join |
| P2 | PianoStatus port for charge-limit menu bar | Battery UX | UI shows cap; sysctl matches |
| P2 | USB UVC webcam experiment (`usb=4`/`usb-host=5`; UVCService retained) | No built-in camera | `ioreg -c UVCService`; `system_profiler SPCameraDataType` — unverified |
| — | Built-in camera OV13B10/OV08D10 + CSI/CSID/ISP/ICP + CoreMediaIO/AVFoundation | Not supported; weeks–months | no upstream driver/PR; Linux hardware issue only |

## 7. Explicit unknowns / limits
- Whether the HAL bundle loads without adding its CDHash to trustcache on 26C5035r (core records say trustcache; hot-install unverified) — t6.
- Whether `uke-sensors=0` leaves ADSP fully stable >10 min and which sensor features are lost; sensor pack path needs Android dumps + path reconcile (`/private/var/root/uke-sensors.pack` vs `/private/var/ngpu/sensors/pack.bin`) — t5.
- Real SoC/health after ADSP stay-alive; 17 %/7.13 A/41 °C are the last snapshot (stale).
- Whether Safari's first-launch fence timeouts (02:06) recur on later launches or are one-time; need `sample WindowServer` during a clean reproduction with no `log show` running.
- UVC webcam support with USB host role switch.
- Impact of `bluetooth=0` vs `bluetooth=1` on BT keyboard/audio; 7035l BT controller was reported On, but steady 4–6 % CPU is the measured cost.

## 8. Provenance / artifacts
- Live: `live-probe-t4-1.txt` (first audit), `live-audio-hal-t4.txt`, `live-perf-t4-2.txt` (18 min), `live-perf-audio-t4-3.txt` (19 min), `live-gpu-log-t4-4.txt`, `live-wifi-perf-t4-5.txt` (24 min, WS timeouts, wifi prefs), `live-wifi-currentboot-t4-7.txt` (02:04 airportd, known-networks), `live-battery-t4.txt`, `live-final-t4-8.txt` (25 min), `live-ws-stall-t4-9.txt` (02:06/02:14 correlation).
- Sources: `gh-repos/UniXNU-uke-macOS` (main 087311a) `package/ShengBattery.cpp`, `ShengBattmgr.c`, `ShengAudioService.cpp`, `ShengAudioAbi.h`, `UkeAudioProbe.cpp`, `WifiNet.cpp`, `WifiAth11k.cpp`, `board.toml [payload.runtime]`, `patches/exp-16k/macos-jetsam-swap-policy.patch`, `AGENTS.md §3.5`; `UniXNU/UniXNU` `docs/porting/audio.md`, `docs/devices/uke.md` (fetched copies `core-doc-*.md`), `scripts/build-boot-runtime.py`; `UniXNU/UniXNU-sheng/hal/*`; `Allenwdk/UniXNU-uke` HAL; `TongHuaQWQ/UniXNU-Updater` tree/README; `TongHuaQWQ/UniXNU-uke-macOS` PR #4; `linuxgamer/uke-linux-hardware-support#1`.
- Peer reports used/cross-checked: `t1-scout` (audio HAL/addon/board.toml), `t5-scout/CONTEXT-REPORT.md` (ADSP sensors SSR, battery UI, provenance, perf, Wi-Fi), `t6-spine` (HAL ABI).
- Helper: `t4-invert-verify.sh` in this artifacts dir (read-only checks; run with `ssh -i D:\mipad\tools\ssh\uke_ed25519 uke@192.168.0.76 'bash -s' < t4-invert-verify.sh`).
