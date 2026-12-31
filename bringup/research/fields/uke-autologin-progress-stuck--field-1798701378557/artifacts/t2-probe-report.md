# t2-probe 报告：auto-login seed 卡在开机进度条——seed 取证、12-19 对照、`exec-log=1` 诊断与可执行实验

日期：2026-12-31 15:20–15:45 CST。只读调研（未改仓库、未刷机；只在字段 artifacts/t2 与 WSL `/tmp/seedwork` 写取证文件）。
证据分级：**[实测]** 本地原始字节/日志/APFS 挂载；**[上游]** 官方源码/PR/issue/文档；**[推断]** 明确标注。

## 0. TL;DR

1. **屏幕上的进度条是 userspace `Installer Progress`，不是内核进度表；交接没问题。** 7035e `kPEDisableScreen 1`(83.404, L1208)=`handOffConsole()` 停内核 meter；`validateSwap #1..#16 acc=1 reason=0`；`GPU2: S InstalP0 x185 c183`(83.695, L1232)→`x380`(89.889)；之后 `iconseP0`/`mediaaP0`/`VTDecoP0` 打开插件，`M … o1→o5 n1→n6`，0 次 `AMFI: Denying core dump`，无 panic。**GPU/scanout/插件/握手全部正常**；7035c 同一内核+addon 正常显示 Language Chooser→Setup Assistant，差异只在 seed。
2. **最可能根因（两枚独立上游已知的 macOS 27 离线 auto-login 坑，我们的 seed 两枚都没打补丁）：**
   - **A（主）新账户首登 → UserAccountUpdater/MiniBuddy 占住 session，loginwindow Boot 阶段永不完成。** 7035e 唯一有 `AMFI … com.apple.ScreenTimeUAUTool`(107.7747, L1849)——UAU 的 ScreenTime 插件工具；UAU 由 loginwindow 在“上一版本 ≠ 当前/新用户”时启动并 waitpid；首次登录会跑 MiniLauncher 等新用户插件→MiniBuddy(reason 13)→`loginwindow` 不启动 Dock/Finder，`Installer Progress`（SkyLight level 994）不收到 `Done with Phase "loginwindow Boot"` 不退出。`Dock[`/`Finder[`/`com.apple.finder` 在 7035e 全文 **0 次**（实测），而 `MenuBarAgent[552]` 103.45、`WindowManager[539]` 102.02、`WallpaperAgent[544]` 102.87、`DockControls[682]` 137.45 已起（uid-501 session 在跑）。上游：trycua/cua PR #4027（macOS 27 日志：`UAU Session: -(-)->27.0(26A428)` → `MacBuddyX Running MiniBuddy because this is a new user account` → reason 13；修法=写 `~/Library/Preferences/loginwindow.plist` 的四个 last-login stamp）、issue #7573、已合并 PR #10156（修法 2：用户+系统 `com.apple.SetupAssistant.plist` 写当前 build/version 的 `LastSeen*`/`DidSee*`/`selectedFDEEscrowType=DeclinedFDE` + ByHost `MiniBuddyLaunch=false` + `AccountInfo` 去 `FirstLogins`）、xnulinux `tools/hosted/gui-user.py`、nfzerox/macOSOniPad `stage_account.py`（均写 user `MiniBuddyLaunch=false` + 当前 build 的 SetupAssistant 偏好 + `.skipbuddy`）。
   - **B（次）自动登录落在锁屏。** seed 系统 `/Library/Preferences/com.apple.loginwindow.plist` **只有** `autoLoginUser=uke`，无 `autoLoginUserScreenLocked=false`。上游 UniXNU PR #275 `scripts/make-macos-autologin-addon.py` 专门读并写 `autoLoginUserScreenLocked -bool false`，注释：“otherwise leaves an automatically logged-in account behind the lock screen”；sheng-mataht 文档列为自动登录到桌面必需；jholt13/autologin-lock-guard、macrun.dev、OmniWM #1135 均证实缺它→session 起来但被锁。7035e 的 `SecurityAgent`(82.907, L1196)+`authorizationhost`(83.556, L1222)+`AKS sel=84→verify_password→sel=42/15/3`(84.57–85.65, L1240-1242,1271-1272) 与 LoginWindow 鉴权/锁屏/钥匙串路径一致。**两种机制画面相同**（都是 Installer Progress 顶在最上层+桌面在后面）；种子补丁应同时解决 A+B。且本机 AKS 无 `sep/acm`（`args` 无 `sep=`/`acm=`），`KeyStoreProbe.cpp:178-180` 对 `sep<3` 返回 `kIOReturnUnsupported` → **锁屏/SetupAssistant 的密码框在 uke 上无论如何过不去**，只能避免进入它们。
3. **12-19“黄金”不能反驳 A/B：** 上游 11-15 `make-macos-data-seed.py`(cf3cf30b) 与当前 fork 脚本的 `add_home`/`add_auto_login` 完全一样——只写 `.skipbuddy` + `autoLoginUser` + `kcpassword`，**同样没有** ScreenLocked、last-login stamp、user SetupAssistant 偏好、`DisabledTags;SecureToken`。12-19 成功更可能来自旧 4K 内核/旧 userland（无 UAU 路径差异的当时树、旧 AKS）或当时手工追加过的设置；不能据此认为当前 seed 已“对齐黄金”。**[推断]**
4. **最有价值的新诊断：`exec-log=1`。** 12-30 clean 内核已编译 `macos-exec-log.patch`（`profiles/os/macos-27.3-uke/patches/xnu/series:32`；二进制含 `exec-log` 与 `exec: pid %d %s`），会 printf **每次镜像激活**和**每次退出（含 wait status/exit reason）**到 msgbuf→UKELLOG1。7035f args 986 B，加 ` exec-log=1` = **997 B ≤1000**；7035e 首启 args 1010+11=1021 ≤1023。无需重建/刷内核，改 TOML 重打 vendor_boot 即可。**它能直接回答“UAU/ScreenTimeUAUTool/SetupAssistant/Dock/Finder 谁跑了、哪个 launchd boot task 失败/退出”**，也是 7035g 之后验证 A/B 是否修好的硬指标（`ScreenTimeUAUTool`/`Setup Assistant` 应消失，`Dock`/`Finder` 应出现）。
5. **不要走 addon 注入路线**：`M a5.0/0.ffffffff` = addon2 stage 0/status -1 → addon 的 `Library/LaunchDaemons`/`LaunchAgents`/`Library/User Template/.skipbuddy` **未挂载**（`docs/RECOVERY-LOG.md:156`；`macos-addon-sbin.patch:33`）。PR #275 的 addon LaunchDaemon 在 uke 不会运行；seed（Data 卷）是唯一注入点。同理，30 文件 addon 多出的 LaunchDaemons/manual-session 实际不生效；`iconseP0` 108–181s 的 26k 次 GPU 调用是**首次用户登录重建图标缓存**（7035c 无 user login 故无 iconseP），不是 addon 的 icon-cache daemon。19 文件 addon/9ab2d5af 回退对登录阶段几乎无影响，降级。

---

## 1. Seed 取证（[实测] WSL `fsapfsmount` 挂载 87 GiB APFS 原始镜像；DBRDISK1 解包后只读挂载）

镜像：`artifacts/seed-autologin/extracted/data.dbr`（21,831,824 B，sha256 `f446d4d1…`）；另有 `artifacts/seed/data.dbr`（21,340,304 B，sha256 `6d75b124…`，12-25 run 51750741869）。

### 1.1 12-31 auto-login seed f446d4d1 实际内容（`fsapfsinfo` Volume UUID `bb2462e2-040e-4f82-9c69-cacb7a872551`，Data）
- `/private/var/db/.AppleSetupDone`：0 B，root:root 0644 ✓。
- `/Library/Managed Preferences/com.apple.SetupAssistant.managed.plist`：`SkipSetupItems` 29 项（Accessibility…Welcome）✓。
- `/Library/Preferences/com.apple.loginwindow.plist`：**`{'autoLoginUser': 'uke'}` 仅此一键**。无 `autoLoginUserScreenLocked`、无 `autoLoginUserUID`、无 `GuestEnabled`、无 `AccountInfo`、无 `lastUser/RecentUsers`。
- `/private/etc/kcpassword`：12 B `08e2 3712 e08f e9ea a3b9 1f7d`，root:root 0600；按 key `7d895223d2bcddeaa3b91f` 解码 = `"uke1234\0"`+4 个 NUL（明文 padding 后 XOR，正确方案；trycua PR #3913/当前 Lume 注释同款）✓。
- `/Users/uke`：root 下存在 `.CFUserTextEncoding(3B)`、`.skipbuddy(0B)`、Desktop/Documents/Downloads/Library/Movies/Music/Pictures/Public；`Library/Preferences/` **只有** `.GlobalPreferences.plist`、`com.apple.scheduler.plist`、`com.apple.screensaver.plist`、`com.apple.symbolichotkeys.plist`。
  - **没有** `Library/Preferences/loginwindow.plist`（last-login 四 stamp）。
  - **没有** `Library/Preferences/com.apple.loginwindow.plist`（`MiniBuddyLaunch`）。
  - **没有** `Library/Preferences/com.apple.SetupAssistant.plist`（`LastSeen*`/`DidSee*`）。
  - `com.apple.screensaver.plist` 模板值含 `askForPassword=1`,`askForPasswordDelay=300`（t5 已核；与锁屏/空闲再锁相关）。
- `/private/var/db/dslocal/nodes/Default/users/uke.plist`：uid 501/gid 20/home `/Users/uke`/shell `/bin/zsh`；`authentication_authority=[';ShadowHash;HASHLIST:<SALTED-SHA512-PBKDF2>']`，`ShadowHashData` 仅 `SALTED-SHA512-PBKDF2`；**无 `;DisabledTags;SecureToken`**（上游 12-24 commit `3f02e3456d` 才加；fork 脚本 `TongHuaQWQ/UniXNU@macos` 停在 11-10）。
- 无 `/Library/Preferences/com.apple.SetupAssistant.plist`（系统域）、无 `/private/var/db/.AppleDiagnosticsSetupDone`、无 `/Users/uke/Library/Preferences/ByHost/com.apple.loginwindow.*`（UUID 在 UEFI 生成，seed 无法预知）。
- `/Library/User Template/Non_localized` 下**没有** `.skipbuddy`（该文件是 addon 在开机时“想”写进去的，但 addon2 未挂载 → 实际不生效；对 uke 无影响，因为 `/Users/uke/.skipbuddy` 已在 seed 里）。

### 1.2 12-25 seed 6d75b124 是“纯 seed”，不是 auto-login
- 原始字节扫描：`autoLoginUser=0`、`SkipSetupItems=0`、`AppleSetupDone=0`、`.skipbuddy=0`、`SALTED-SHA512-PBKDF2=0`、`kcpassword=0`；`uke` 仅 2 次（无关模板串）。
- 12-25 run 51750741869 日志无 `seed extra args` 行，`573 template files copied`；12-31 run 52916542728 有 `--skip-setup --user uke:uke1234 --auto-login`、`575 template files copied`（+`.AppleSetupDone`+user plist）。→ **7035d 用的 6d75b124 不可能 auto-login**（`tools/make_7035d_autologin.py` 的注释/文件名误导）；真正的 auto-login 实验只有 7035e/7035f。
- 7035c 的 80 GiB seed（`payload-clean-addon-7035c.img` 的 scratch 0x296d02a0 / sha 4067df78…）是 plain seed → Setup Assistant 路径（已由 7035c 日志证实）。

### 1.3 12-19 文档所写 seed 与当前脚本对比（[上游]）
- 12-19 文档 `docs/BRINGUP-MACOS27-UKE-20261219.md:36-52` 的命令：`make-macos-data-seed.py "$OS_IMAGE" … --gib 192 --volume-uuid BB2462E2-… --skip-setup --user "<USER>:<PASS>" --auto-login`。
- 12-19 时官方 `UniXNU/UniXNU@main` 脚本 = `cf3cf30b2b`（11-15）；与 fork `TongHuaQWQ/UniXNU@macos`（11-10，即 12-31 run 用的）diff：仅 interactive account/real_name/输出目录 chown 差异；**`add_home` 都只 touch `.skipbuddy`，`add_auto_login` 都只写 `autoLoginUser`+`kcpassword`**；`3f02e3456d`(DisabledTags;SecureToken, 12-24)、`44ed3bf26d`(seed 挂载方式, 12-27) 之后才出现。
- 结论：12-19 与 12-31 的 seed 在“系统登录窗/SetupAssistant 偏好/legacy stamp”上**一样缺失**；12-19 成功不能证明当前 seed 足够。可能的差异：12-19 用 4K 内核+12-19 设备树/旧 AKS（见 §2.3）或当时手工加过偏好（文档未记）。**[推断]**

---

## 2. 7035e vs 7035c 时间线（[实测] `logs/clean-boot-7035e-only.log` / `clean-boot-7035c.log` 行号）

### 2.1 7035e（auto seed；完整 40.66–381.92 s）
| t (s) | 事件 |
| --- | --- |
| 46.67 | `loginwindow` 启动（pid 110，之后一直未重启，142.56 仍在 sleep 通知列表 L2551） |
| 55.25–73.60 | `GPU2: S WindowP0` x45→x49（WindowServer 开插件；o1） |
| 82.83–83.35 | NVRAM `IASInstallPhaseList` 439 B / `IASCurrentInstallPhase` 10 B→16 B（L1194-1202）：`IOKit Boot`→`loginwindow Boot`；**之后无完成/无第三阶段** |
| 82.907 | `SecurityAgent` 启动（L1196，唯一 7035e 有） |
| 83.404 | `kPEDisableScreen 1`（L1208；= handOffConsole 停内核 meter，不是 bug） |
| 83.556 | `authorizationhost` 启动（L1222，唯一 7035e 有） |
| 83.695→89.889 | `GPU2: S InstalP0` x185→x380（L1232/1275/1374）；`f22`=并发中方法数，不是帧数 |
| 84.574–85.649 | AKS：`sel=84`(FvOwnersExist) rc=e00002c7 (L1240)；`verify_password sep=0 scIn=5 h=-501 len=20 acm=0` (L1241)；`sel=42`(VerifyPassword) rc=e00002c7 (L1242)；`sel=15`(ChangeSecret) rc=e00002c7 (L1271)；`sel=3`(SaveBag) rc=e00002c7 (L1272) |
| 85.89+ | `/Users/uke/...` 进程（homed、corespeechd、CommCenter、routined、secd…）→ uid-501 session 已起 |
| 102.02 / 102.87 / 103.45 / 106.30 | `WindowManager[539]`(L1523)、`WallpaperAgent[544]`(L1529)、`MenuBarAgent[552]`(L1538)、`LoginUserService[572]` |
| 107.775 | `AMFI … com.apple.ScreenTimeUAUTool`（L1849）→ **UserAccountUpdater 在跑**（首次登录 helper；loginwindow waitpid；ScreenTime 插件工具） |
| 108.84–181.38 | `GPU2: S iconseP0` x538→x25995（首次用户登录重建 icon cache；7035c 无此 client） |
| 137.45 | `DockControls[682]`（L2331；是 Widget 扩展，不是 Dock.app） |
| 142.56→144.26 | 用户按电源：`UKE SLEEP: power button sleep requested`（L2495）；144.261 唤醒；145.768 `wake gate released ms=1506 flips=0`；之后无新帧提交（`H316 … r1fb7/1fb7` L4479 @378.74；最后 `M` o4 @350.72） |
| 187.38 / 192.66+ | `mediaaP0 x26003`；`VTDecoP0 x3051→x6945`（视频 wallpaper 解码；与 7035c 同样的 VTDeco，非异常） |
| 全文 | `Dock[`=0、`Finder[`=0、`com.apple.finder`=0、`Setup Assistant[`=0、`MiniBuddy`=0；`AMFI: Denying core dump`=0；无 panic；`GPU3 M` o1→o2→o4→o5→o4（共 5 次 open：WindowServer/Installer Progress/iconservicesagent/mediaanalysisd/VTDecoderXPCService） |

### 2.2 7035c（plain 80 GiB seed → Language Chooser/Setup Assistant；[实测]）
- `WindowP0` 48.81（L992）→ `kPEDisableScreen 1` 77.876（L1257）→ `S LanguaP0 x71 c69` 97.677（L1357）→ `VTDecoP0` 99.68…（74 条到 572s）。**无 SecurityAgent/authorizationhost/ScreenTimeUAUTool/iconseP/InstalP0**，`Setup Assistant`/`MiniBuddy` 字符串亦 0。
- 同内核/ADT/addon/核心 args（仅 seed 与 data-reset 不同）→ **WindowServer+Metal+handoff 正常；卡点是 loginwindow/UAU/锁屏，不是 GPU**。

### 2.3 AKS/12-19 对照（[实测]+[上游]）
- 12-19 内核用 `UniXNU/AppleKeyStoreState@6ff4f11d`（core feeds 钉的 submodule，12-19 时 `drivers/AppleKeyStoreState` 尚未入树）；其 `NativeKeyStoreEvents.cpp`（本地 `artifacts/t2/AKS-12-19.cpp`）默认 `kIOReturnUnsupported`，**没有** sel 42/15/3/84 的处理（只有 0/4/5/9/12/13/26/27/55/101/102/7/14/17/35/10/11/23/40/160）。→ 12-19 若走同样调用也会 e00002c7。
- 12-25 commit `643641d6fa` 才把 `drivers/AppleKeyStoreState`（`AKS@2051df3`）加进设备树；新代码有 keybag/soft-lock（sel 8/9/32、42、15、74/76/84/85…），但 `keybagModeEnabled()` 需 `aks-keybag` 或 `native_aks_keybag_enabled()>0`（`NativeKeyStoreEvents.cpp:143-151`），我们 args 无 `aks-keybag`、无 `sep=`/`acm=` → sel=42 走 `KeyStoreProbe.cpp:159-180` 的 `sep<3` 分支返回 unsupported（L1241 的 `sep=0` 即证）。
- 7035e **没有** sel=8/9/32 的报错（`UKE AKS: sel=` 只出现 3,15,42,78,84,142）→ 新 AKS 的 soft-lock latch 未被触发；`verify_password` 失败是“无 SEP/ACM/keybag 时的预期”，**不是新回归**，也不足以单独解释（12-19 同样环境）。
- 但 A/B 两条路（UAU 新用户 / 锁屏）在 uke 上都**无法靠 AKS 密码框通过**，所以正确做法是 seed 端规避。

### 2.4 addon2/30 文件 addon/19 文件黄金（[实测]+[上游]）
- `GPU3 M a5.0/0.ffffffff`（7035e L2993 等）= addon1（Extensions/GPUBundles）stage5/status0；**addon2（LaunchDaemons/sbin 视图）stage0/status -1 未挂载**；`docs/RECOVERY-LOG.md:156` 明确 `a5.0/5.0` 才是 LaunchDaemons 视图可见。
- 30 文件 addon 的 11 个额外项：`Library/LaunchDaemons/{icon-cache.generation,shader-cache.install}.plist`、`Library/LaunchAgents/org.unixnu.ShaderCache.register.plist`、`sbin/{BlueTool,QcaBluetooth.runtime,bluetoothd}`、`lib/QcaBTType0.dylib`、`firmware/qca/*3`、`bin/unixnu-absentd`、`Library/User Template/Non_localized/.skipbuddy`；其中 LaunchDaemons/LaunchAgents/UserTemplate 在 uke 上未挂载 → 不生效；因此 `test/share/manual-session=1` 触发的 icon-cache 清理 daemon **没跑**，`iconseP0` 洪峰是登录后重建；降级 19 文件/9ab2d5af 不会改变 loginwindow/UAU。
- 12-19 19 文件推定 = 18 文件 V1（`artifacts/addon/gpuaddon-macos27.bin`：V1 bundle5+marker1+ShaderCache5+LaunchAgent1+bootshim1+absentd1+.skipbuddy1+LaunchDaemons2+manual-session1）− {bootshim,absentd,.skipbuddy,manual-session} + V2 bundle4+marker1 = 19；其中 bootshim 在 uke 上由 `apfs-boot-shim=1` 可能经其他路径生效（`test/share/manual-session` 不在黄金里，进一步印证 icon daemon 与 12-19 无关）。

---

## 3. 可执行实验（按优先级）

### E0（零重编、最强诊断，建议与 E1 同轮或先做）：`exec-log=1`
- 依据：`gh-repos/UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu/series:32` 含 `../xnu-12377/macos-exec-log.patch`；`gh-repos/UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu-12377/macos-exec-log.patch:18,38`：`printf("exec: pid %d %s\n", …)`；`printf("exit: pid %d %s status %#x reason %u:%llu flags %#llx…")`。clean 内核二进制 `artifacts/uke128-clean/extracted/kernel.macho` 含 `exec-log` 1 次 + `exec: pid %d %s`。
- 预算：`payload-clean-addon-7035f.img` 的 args=986 B；追加 `" exec-log=1"`（11 B）= **997 B ≤1000**（`unixnu` 自检≤1000，DarwinBoot 1024）；首启版 7035e args 1010+11=1021 ≤1023（>1000 仅越过 unixnu 自检，手动改 TOML 可接受；或直接用日常版+另跑 data-reset 一次）。
- 做法（只读建议，未执行）：复制 `payload-clean-addon-7035f.img` → 改 `/EFI/UniXNU/unixnu.toml` 的 `args` 追加 ` exec-log=1` → `python tools\make_vendor_boot.py D:\uke-dump\stock\vendor_boot_a.img <payload> <vendor>`（参考 `tools/make_autologin_payload.py` 的 PyFatFS 流程）→ 刷 `vendor_boot_a`（保持 boot r16、Data 卷不动）→ 启动 3–5 分钟 → 读回 `ukelog`。
- 判读（p_comm 约 16 字节，超长截断）：grep `exec: pid|exit: pid`。关键：`ScreenTimeUAUTool`、`Setup Assistant`（若 UAU 继续到 MiniBuddy）、`Dock`、`Finder`、`loginwindow`、`SecurityAgent`、`authorizationhost`；`exit: … reason …` 可指出 UAU 里等不到/失败的插件（如 ScreenTimeUAUTool 的退出码）。若 UAU 被 skip：`ScreenTimeUAUTool` 消失、`Dock`/`Finder` exec 出现；若锁屏：`SecurityAgent`/`authorizationhost` 仍在且无 Dock/Finder；若 UAU 卡住：只剩 UAU/ScreenTimeUAUTool 无后续。
- 附带：`exec-log=1` 会增加日志量，UkeLastLog 每条 16 KiB/2s 可能丢行；建议同轮对比 `exec-log=0` 的基线；若日志被挤，可再配合 `-v -uketextconsole` 屏幕照片/串口（WSL/UEFI 日志接口）。

### E1（P0 修复，t5 `t5-seed-fix-recipe.md` §1 已给 CI 补丁；这里补充“合并版 Lume + 上游 12-24”要点）：重建 seed（87 GiB，data-reset=1 首启）
在 fork `kings0527/uke-macos-build` `.github/workflows/build-data-seed.yml` 的 seed 构建前 patch `scripts/make-macos-data-seed.py`（或用上游 `UniXNU/UniXNU@main` 脚本 + 补丁；fork 版缺 12-24 SecureToken 修复）：
1. `add_auto_login`：`/Library/Preferences/com.apple.loginwindow.plist` 增加
   `autoLoginUserScreenLocked=False`（PR #275 / sheng-mataht；**必做**）；
   可选（合并版 Lume PR #10156 的 `configureAutologin`）：`autoLoginUserUID=501`、`GuestEnabled=False`、`lastUser='loggedIn'`、`lastUserName=name`、`RecentUsers=[name]`、`SHOWFULLNAME=False`、`AccountInfo={'MaximumUsers':1,'OnConsole':{}}`（**不含** `FirstLogins`——Lume 注释：存在该键会在 `.AppleSetupDone` 存在时仍启动 Setup Assistant）。
2. `add_home`（在 `chown -R` 之前写，自动获 uid/gid 501:20）：
   - `home/Library/Preferences/com.apple.screensaver.plist`：`askForPassword=False, askForPasswordDelay=0, idleTime=0`（避免空闲/休眠后再次锁屏；模板当前 `askForPassword=1, delay=300`）。
   - `home/Library/Preferences/loginwindow.plist`：四个 last-login stamp（PR #4027）：
     `BuildVersionStampAsString='26C5035r'`、`SystemVersionStampAsString='27.3'`、
     `SystemVersionStampAsNumber=27<<24 | 3<<16 | 0<<8 = 453,181,440`（公式已由 27.0 实测验证）；
     `BuildVersionStampAsNumber=26<<21 | (C-'A')<<16 | 5035<<5 = 54,818,144`（**推断**：PR #4027 对带尾字母 build 选择跳过不猜；26C5035r 的 'r' 若占低 5 位则值不同；先按 54,818,144 试，若 UAU 仍判新用户，改试 `|18`（'r'-'a'+1）或去掉 numeric 只留 string 做对照；这是本轮唯一“猜”的点，建议同时在同轮里用 E0 的 `exec-log` 看 `ScreenTimeUAUTool` 是否消失来判定）。
   - `home/Library/Preferences/com.apple.SetupAssistant.plist` 与系统 `/Library/Preferences/com.apple.SetupAssistant.plist`（合并版 Lume PR #10156 的 `setupAssistantPreferences`）：`DidSeeAccessibility/AppearanceSetup/CloudSetup/Privacy/ScreenTime/SiriSetup/TouchIDSetup/TrueToneSetup/iCloudLoginForStorageServices=True`、`GestureMovieSeen='none'`、`selectedFDEEscrowType='DeclinedFDE'`、`LastSeenAgeRangeSelectionProductVersion/LastSeenCloudProductVersion/LastSeenDiagnosticsProductVersion='27.3'`、`LastSeenBuddyBuildVersion='26C5035r'`；可再加 `MiniBuddyShouldLaunchToResumeSetup=False`、`MiniBuddyLaunchReason=0`、`InitialAccountOnMac=False`（PR #4027/macOSOniPad 用）。
   - **不要**写 user `com.apple.loginwindow.plist` 的 `MiniBuddyLaunch=false`：cua `suppress-setup-assistant.sh` 实测 loginwindow 看**键是否存在**（`0`/`1` 都触发）；macOSOniPad/xnulinux 虽写 `false`，但 PR #4027 显示 UAU reason 13 由 last-login 记录决定，写 false 不能替代 stamp。保持该键缺失 + `.skipbuddy`。
3. `add_user`：`authentication_authority` 追加 `';DisabledTags;SecureToken'`（上游 `3f02e3456d` 12-24 修复；fork 脚本缺；仅在 `opendirectoryd` 首次改密/建 token 时相关，防次生问题）。
4. 新增 `/private/var/db/.AppleDiagnosticsSetupDone`（合并版 Lume 写；0 B 644 root）。
5. 产物验证（无需刷机即可查）：`autoLoginUserScreenLocked` 存在且为 false；`loginwindow.plist` 四键；`com.apple.SetupAssistant.plist` 两处；`.AppleDiagnosticsSetupDone`；`DisabledTags` 在 `uke.plist`；重新解包确认 home 的 `.skipbuddy` 仍在。
6. 刷机与 args：`make_autologin_payload.py --seed <new> --tag 7035g`（首启 `data-reset=1 data-fua=1`，1010 B；若加 `exec-log=1` 则 1021 B）；flash 只换 `vendor_boot_a`（boot_a r16、recovery stock、misc 零不变），`data-reset=1` 首启后读回；之后日常版 `--daily`（去掉 data-reset/fua，986→997 B）再验证一次“无需 data-reset 的第二次启动”。
7. 若首启仍进度条：立即读回 E0 日志 + `exec-log` 判读；并按 t5 §2 在 seed 里注入 root LaunchDaemon（`Library/LaunchDaemons/org.uke.autologin-fix.plist` + 脚本；**写在 `add_auto_login` 之后**，因为 `/Library` 已 firmlink；“seed 是唯一注入点”已由 addon2 未挂载证实）记录 `ps`/console 并 `pkill -9 -x "Installer Progress"`（WSM #2/PR #4 在 Tahoe 26.3 验证：杀 level-994 的 Installer Progress 即露出桌面/Setup Assistant/锁屏，用于区分 A vs B）。

### E2（P1 诊断，零 seed 重建）：`--skip-setup --user uke:uke1234` **不带** `--auto-login` 的 seed
- 需要新 seed（同 E1 CI 一次可顺便构建），或改 E1 脚本的 `--auto-login` 开关；首启 data-reset=1。
- 预期：若 loginwindow 显示登录窗口（SecurityAgent）而不是进度条 → 说明“进度条不退出”是 auto-login 专属（A/B）；若仍进度条 → UAU/新用户/SetupAssistant 路径与 auto-login 无关，问题在 skip-setup+离线账户本身。无需键盘（只看是否出登录窗），不要求能登录。

### E3（P1 低成本）：让 7035f 继续空跑 ≥15–30 分钟后再读回
- 7035e 日志只覆盖到 381.92 s（用户 142s 睡了）；UAU/ScreenTimeUAUTool 可能只是慢（ScreenTimeAgent 首次启动、TCC 授权等），不是死。7035f 当前（15:11 起）若仍运行，等到 ≥30 min 读回：若桌面出现/Installer Progress 退出，则“等待即可”，无需改 seed；若 30 min 仍无 Dock/Finder，则 A 成立（UAU 卡住）。成本最低，建议与 E1 并行。

### E4（P2，不要现在做）：19 文件 addon / V2 9ab2d5af 回退
- 不建议：7035c 已证同 addon+kernel 的 GPU/WindowServer 正常；addon2 未挂载使 30 文件多出的 LaunchDaemons/inert；`iconseP` 洪峰是首次登录重建 icon cache。仅在 E1 修复后仍 `o0`/WS 崩时才考虑。

### E5（P3，可选 boot-args 小实验）
- 不建议去 `-v -uketextconsole`（12-19 文档要求保留，handoff 正常）；`-x` safe mode 可试但无证据；`aks-keybag=1`/`sep=3` 无 `uke-sep-tool` 会 fail-closed（12-19 文档 §3.2）；`auto-login` 不是内核参数；`data-reset=1` 单独去掉已由 7035f 证明无效。

---

## 4. 结论与验证指标（Q1–Q5 对应）

- **Q1 上游已知根因/修复**：有，见 §0/§1.3：
  - trycua/cua PR #4027（macOS 27 新账户→MacBuddyX MiniBuddy reason 13；修=last-login 四 stamp）、issue #7573、合并 PR #10156（正确 build/version 的 SetupAssistant 偏好 + `.AppleDiagnosticsSetupDone` + ByHost MiniBuddyLaunch=false + AccountInfo 去 FirstLogins）；xnulinux `gui-user.py`（“MiniBuddy stores a keychain item through LocalAuthentication, which does not return here (the session never gets to the Dock)”）；nfzerox/macOSOniPad `stage_account.py`（`.skipbuddy` + user MiniBuddyLaunch=false + SetupAssistant build stamps）；steelbrain/reims-vgpu `guest-minibuddy-off.sh`、trycua `suppress-setup-assistant.sh`、tuist PR #10875。
  - UniXNU PR #275（`autoLoginUserScreenLocked=false` + `killall loginwindow`，180s 无人值守到桌面，记录 Finder/Dock）；sheng-mataht 文档要求 `autoLoginUserScreenLocked=false` + `MiniBuddyLaunch=false`；jholt13/autologin-lock-guard、macrun.dev、OmniWM #1135、luizomf/omxterm #797（macOS 27.0.1：仅翻转该布尔即解锁）。
  - UniXNU seed 脚本上游 main 自 12-24 起有 `DisabledTags;SecureToken`；12-27 PR #452 改 seed 挂载；`build-boot-runtime.py` 注：`.skipbuddy` 是给“loginwindow 新建 home”的，**不阻止 UAU 把离线账户当新用户**（run42/run44 注释）。
- **Q2 是否 `-v -uketextconsole`/handoff/Installer Progress**：不是 handoff；`handOffConsole` 正常在 83.404 停内核 meter；屏幕是 `Installer Progress` 的普通开机进度条（两阶段 `IOKit Boot`→`loginwindow Boot`），它等 loginwindow 的 `Done with Phase "loginwindow Boot"` 才退出；7035e 永远没完成（UAU/ScreenTimeUAUTool 在 107.77 仍在；无 Dock/Finder；无 IAS 完成）。
- **Q3 12-19 vs 当前**：V2/19 文件与内核 GPU 路径不是变量（7035c 已证）；seed 脚本层面 12-19 与当前同样缺 A/B 偏好（§1.3）；A/B 是 12-19 之后/当前 userland 的已知 macOS 27 行为，或 12-19 实际有文档未记的设置。**回退 V2/19 文件不优先**；先把 seed 补丁 + `exec-log` 做掉。
- **Q4 Setup Assistant 无法无键鼠走完**：可从 seed 绕过（skip-setup+user 已做到无 SetupAssistant；剩下的是 MiniBuddy/锁屏），不要试图在 SetupAssistant“未检测到鼠标/触控板”pane 里注入 HID；`make-macos-data-seed.py` 的 `--keyboard-type` 只关 Keyboard Setup Assistant，不关 MiniBuddy；若要手动登录路线，先 E2 看是否出 SecurityAgent 登录窗；在 `sep=0` 下密码框不可用，虚拟键盘也过不了 AKS/锁屏，所以重点仍是 E1。
- **Q5 “用户会话已起+进度条停住”的机制**：uid-501 的 per-user agents 已起（WindowManager/WallpaperAgent/MenuBarAgent/LoginUserService/ControlCenter；icon cache 重建；VTDeco 视频 wallpaper），但 loginwindow 的 `loginwindow Boot` 阶段被 UAU 新用户流程（主）和/或锁屏（次）拖住，`Installer Progress`（SkyLight 994）不退出；Dock/Finder 从未 exec（`Dock[`/`Finder[` 0 次；`DockControls` 只是 widget 扩展）。验证指标：
  - 修复成功：`exec-log` 中 `ScreenTimeUAUTool`/`Setup Assistant` 消失或仅出现一次后退出；`Dock`/`Finder` exec 出现并存活；`GPU2: S InstalP0` 不再在 85s 后持续/消失；`Dock`/`Finder`/`MenuBarAgent` 常驻；`AMFI: Denying core dump`=0；`M o>0`；屏幕出现桌面；`IAS`/NVRAM 或（若可见）`Done with Phase loginwindow Boot`。
  - 若仍失败：`exec-log` 可区分 (a) UAU/ScreenTimeUAUTool 卡住（stamp 未生效）→ 调 stamp 或 seed daemon；(b) SecurityAgent/authorizationhost 常驻无 Dock/Finder→ 锁屏未清（需再查 ScreenLocked/钥匙串）；(c) Dock/Finder 已起但屏仍旧→ 再做 `pkill Installer Progress`（t5 §2 seed daemon）或显示层问题（此时才回退 addon/GPU）。

## 5. 产物/证据索引
- 本报告：`.pi-board/fields/uke-autologin-progress-stuck--field-1798701378557/artifacts/t2-probe-report.md`
- 取证脚本与原始：`artifacts/t2/`（`parse_log.py`, `procs.py`, `focus.py`, `verify_signals.py`, `unpack_seed.py`, `inspect_seed.sh`, `gh_probe.py`, `gh_search.py`；`AKS-12-19.cpp`, `KeyStoreProbe-12-19.cpp`, `feeds-12-19.toml`, `board-12-19.toml`, `seed-script-fork-macos.py`, `seed-script-upstream-main.py`, `seed-script-upstream-11-15.py`, `make-macos-autologin-addon.py`, `lume-patcher-main.swift`, `cua-pr4027-mainpatch.txt`, `refs/` 外部参考脚本）；APFS 原始镜像在 WSL `/tmp/seedwork/auto.raw`（可重解包 `unpack_seed.py`）。
- 关键日志行（7035e-only）：L1194-1202(IAS), L1196(SecurityAgent), L1208(kPEDisableScreen), L1222(authorizationhost), L1232/1275(InstalP0), L1240-1242/1271-1272(AKS), L1523/1529/1538(WindowManager/WallpaperAgent/MenuBarAgent), L1849(ScreenTimeUAUTool), L2331(DockControls), L2993(o5), L3019(VTDeco), L4479(H316), L2495/2551(sleep/loginwindow), 4034-4050(284s 第二次 sleep)。
- 上游链接：trycua/cua PR #4027 https://github.com/trycua/cua/pull/4027 ；PR #10156 https://github.com/trycua/cua/pull/10156 ；issue #7573 https://github.com/trycua/cua/issues/7573 ；UniXNU/UniXNU PR #275 https://github.com/UniXNU/UniXNU/pull/275 ；PR #452 https://github.com/UniXNU/UniXNU/pull/452 ；PR #352 https://github.com/UniXNU/UniXNU/pull/352 ；sheng-mataht https://github.com/UniXNU/UniXNU/blob/main/docs/devices/sheng-mataht.md ；xnulinux https://github.com/AFK-surf/xnulinux/blob/main/tools/hosted/gui-user.py ；macOSOniPad https://github.com/nfzerox/macOSOniPad/blob/main/source/tools/stage_account.py ；reims-vgpu https://github.com/steelbrain/reims-vgpu/blob/main/scripts/internal/guest-minibuddy-off.sh ；cua suppress-setup-assistant.sh https://github.com/trycua/cua/blob/main/apps/cua-spaces/scripts/golden/suppress-setup-assistant.sh ；jholt13/autologin-lock-guard https://github.com/jholt13/autologin-lock-guard ；trycua PR #10875 https://github.com/tuist/tuist/pull/10875 。
