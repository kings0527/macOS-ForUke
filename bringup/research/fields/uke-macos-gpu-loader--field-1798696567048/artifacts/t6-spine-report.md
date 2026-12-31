# t6-spine 报告：7035b 日志消失之谜 + `gpu-bundle-system=1` 默认值回归（12-28）

范围：只读调查（本地日志/源码/补丁 + GitHub API/网页）。未改文件、未刷机。
结论分级：**[已验证]** 直接由本地原始字节/源码/日志证明；**[强证据]** 上游 commit + 另一板实机记录；**[待实机验证]** 建议实验。

---

## 0. TL;DR（给 lead）

1. **7035b 不是 addon 安装被跳过，是日志被 UkeLastLog 的 16 KiB 快照环丢了**。`M a5.0/...` 的 `a` 是 `native_gpu_addon_stage`（addon 挂载 stage），5 只能由 `native_owner_macos_gpu_addon()` 在 `/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist` 探测成功后写入；所以 7035b 的 addon 安装/probe 确实跑了。丢失的三行（`UKE GPU addon: stage=0…`、`owner Data: GPU bundles over …`、`owner Data: GPU addon 30 files…`）落在 UkeLastLog 两次 16 KiB 快照之间的盲区（38.03–38.46 s）。`GPU m9`/`GMUCTX`/`LLCC`/`C10ok` 等 bringup 行也是同一原因（~45.67 s 落在 seq4 尾 44.19 与 seq5 头 45.855 之间）。
2. **o0/K0/n 递增 = Metal 插件从未被加载/打开**；内核侧完全正常（`k0`=IOGraphicsFamily kext load 成功、`s5/0`=publish stage 5 成功、`r1`=registered、`a5.0`=addon 就位）。`n` 是 `MetalPluginName` 属性读次数，每次 WindowServer 启动 +1；`o` 是 `type=0x4147`（插件）打开成功数；`K` 是插件进度 marker。`S WindowF0` 是 WindowServer 的 **foreign type** opens（非插件类型），被驱动按设计拒绝（`kIOReturnUnsupported`）。
3. **最可能的根因（强证据）：clean 12-30 内核里 `gpu-bundle-system` 默认值被设成了 1**——commit **`82ad1ae6fd`（2026-12-28 04:58:03，`xnu(16k): wire native 16K + SM7675 3-cluster PME + CMA + swap/jetsam patches into series`）** 把 `patches/exp-16k/uke-enable-16k-pg.patch` 从「默认 `system_view = 0`，只有显式 boot-arg=1 才开」改成「`uint32_t system_view = 1; PE_parse_boot_argn(...)`」。
   - 于是 12-30 内核**默认**把 Data 的 `/Library/GPUBundles` 以 union 挂到 `/System/Library/Extensions`，并用空目录盖住 `/Library/GPUBundles`（1255 日志 line 456：`owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`；该 print 只在 `system_view==1` 分支内）。
   - 核心仓库自己的实机记录（`docs/devices/sheng.md:552,1056`）写明：`gpu-bundle-system=1`（插件只经 union 出现在 `/System/Library/Extensions`、`/Library/GPUBundles` 被盖空）会让 **IOGPU 的 trusted-bundle check 拒绝插件**，WindowServer 在 `WSSystemCanCompositeWithMetal` abort（run64），所以 sheng **保持 off**（默认 0）。
   - **12-19 黄金成功（V2 9ab2d5af + 19 文件 addon）早于这个默认值改动**：`d95ee12c4b`（12-19 15:10）的 `uke-enable-16k-pg.patch` 只有 47 行，完全没有 `gpu-bundle-system` 改动 → 默认 0 → 插件留在 `/Library/GPUBundles`（rootless class + SF_RESTRICTED）→ IOGPU 接受 → 桌面点亮。core 的 `/Library/GPUBundles`+rootless 补丁（`macos-gpu-bundles.patch`）自 11-11 `f269e1c486` 起就在 uke profile 里，**不是 12-30 才改的**。
   - 所有失败轮（10:50/11:37、12:55、13:38、13:51）用的都是 12-28 之后构建的内核，原始日志 `ukelog-120020.bin`/`113523`/`125851` 全部出现 union 行；**没有任何一轮**用 `gpu-bundle-system=0` 跑过。
4. **P0 实验（不用重编内核，改 1 个 boot-arg）**：在 payload 的 `unixnu.toml` args 里把 ` bluetooth=0` 换成 ` gpu-bundle-system=0`（1002→1010 B，r16-uke DarwinBoot `CommandLine[1024]` 上限 1023 B）。预期恢复 12-19 的 `/Library/GPUBundles` 模式：union 行消失、`GPU shader cache … step 4, 0` 仍在、`M … o>0`、`K` 非 0、WindowServer 不再每 ~31 s 被 `AMFI: Denying core dump`。详见 §6。

---

## 1. Q5：为什么 7035b 没有 addon 安装日志却有 `a5.0`？

### 1.1 `M` 行字段（源码）
`package/GpuPowerProbe.cpp:1314-1337`（GB 仓库 `UniXNU-uke-macOS`，087311a；clean 内核二进制含同样格式串）：

```
// M a<addon stage>.<status> k<kext load> s<publish stage>/<status> r<registered>
// D o<opened>/<busy>/<closed> p<property reads> <latest reader>><latest opener>   R<plugin report>
snprintf(row, sizeof row,
  "M a%d.%x/%d.%x k%x s%u/%x r%u o%u/%u/%u n%u d%u%u:%u/%u",
  native_gpu_addon_stage, native_gpu_addon_status,
  native_gpu_addon2_stage, native_gpu_addon2_status,
  gMetalKext, gMetalStage, gMetalStatus, gMetalRegistered,
  d.opens, d.busy, d.closes, d.name_reads,
  gDaemonSeen, gDaemonAlive, gDaemonPid, gProcTotal);
```

- `a5.0/0.ffffffff` = `native_gpu_addon_stage=5, status=0`；`native_gpu_addon2_stage=0, native_gpu_addon2_status=-1`。注释（line 1332）："both overlay mounts (stage.status; 5 = mounted and our own file visible)"。
- `a` **不是** AGX/addon 版本，是 addon 挂载/探测 stage。
- **唯一**把 `native_gpu_addon_stage` 写成 5 的代码：`profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch:150-157`（core `daafee3`）：

```c
native_gpu_addon_stage = 1;
native_gpu_addon_status = vnode_lookup("/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist", 0, &probe, vfs_context_current());
if (!native_gpu_addon_status) { vnode_put(probe); native_gpu_addon_stage = 5; }
printf("owner Data: GPU addon %d files, %d written, %d same, %d failed (%d); GPUBundles stage %d, status %d, protected %d (%d)\n", ...);
```

→ 7035b `M a5.0` 说明 `native_owner_macos_gpu_addon()` 必然执行且 probe 成功（status 0）。该函数入口唯一早退条件是 `gpu-addon != 1`（`macos-owner-data-firmlinks.patch:140-146` 旧体；`macos-gpu-bundles.patch` 保留），而 7035b 的 args 有 `gpu-addon=1`。

### 1.2 UkeLastLog 的 16 KiB 快照机制（为什么 print 会丢）
`package/UkeLastLog.c`：
- L415-418：`UKE_UFS_RECORD_BYTES 16*1024`、`UKE_UFS_PAYLOAD_BYTES 16352`、`UKE_UFS_INTERVAL_MS 2000`。
- L478-506 `uke_snapshot()`：**仅复制 `msgbufp` 最新的 16,352 字节**（"the newest bytes of the message buffer"），不是连续增量。
- 每 2 s 一条 UKELLOG1 记录。若两拍之间打印量 >16 KiB，较早部分在两拍之间被挤出窗口，永久不在日志里（msgbuf 本身是 128 KiB，但记录只带尾 16 KiB）。

### 1.3 7035b 原始字节证据（`logs/ukelog-135158.bin` = `ukelog-latest.bin`）
268 条有效记录 seq 0..267，全部 16,352 B payload。启动早期：

| seq | payload 覆盖时间 | 关键内容 |
|---|---|---|
| 0 | 35.722307..36.182325 | 启动 |
| 1 | 35.983891..**38.029475** | 尾部最后一行 = `[38.029475]: owner Data: App cryptex /dev/disk5s1 stage 5, status 0` |
| 2 | **38.458448**..40.041953 | 头部是上一行残片 `=1 returned=1 events=1 drain=1` 后接 `[38.458448]: UKE BATTERY: subscribe generation=1 send_rc=0`；含 `load_init_program` 38.599959 |

seq2 原始字节里，`[38.478226]: UKE BATTERY: cycle=1 …` 与 `[38.599959]: load_init_program: attempting to load …` 之间**没有任何字节**（`load_init_program` 位于 payload offset 1917；`p.count(b'GPU')==0`，`p.count(b'addon')==0`）。16,352 B 的 seq2 覆盖 38.458→40.042（1.58 s，日志很吵），所以 38.03–38.46 之间打印的 addon 三行被 16 KiB 窗口挤掉。**addon 安装窗口 = 38.029（App cryptex 返回）→ 38.599（load_init 开始），约 0.57 s**；与 1255 的安装耗时 0.66 s（39.352→40.010）一致。
- 时间线：`data-reset=1`（`NativeRamBlock.cpp:242 discardRequested()`，每轮丢弃旧 overlay 从 seed 重新开始）→ Data 是新的、seed 里没有 addon → 7035b **确实重新写了 30 个文件**（17.86 MB / ~0.4 s），然后 probe 成功 → `a5.0`。打印发生在 38.03–38.46，正好被 seq2 的 16 KiB 尾窗切掉。
- 对照 1255：`ukelog-125851.bin` seq2 payload 38.083640..40.032462，其中 addon 行在 40.009（seq3 也含，`UKE GPU addon` 计数=2），紧接 `load_init_program` 40.010——安装发生得晚（在 39.35–40.00 的电池/USB burst 之后），落在窗口内。所以 1255 看得到，7035b 看不到，**纯时序**。

### 1.4 GPU bringup 行同样被吞
- 1255：`GPU m9 mapped=1f running` 45.604 → `S irq` 47.661（bringup 早于 S irq 约 2.06 s）。
- 7035b：`S irq` 47.734（`H0` 47.741，`P start` 47.783）⇒ bringup 应约 45.67。135158 记录：seq4 覆盖 43.07..44.19，seq5 覆盖 45.855..46.193（16 KiB 仅 0.34 s，输出量大）⇒ 45.67 正好落在 seq4 尾与 seq5 头之间的盲区。原始 135158 中 `GPU m9 mapped`/`GMUCTX step 1` 计数均为 0；133826（13:38 轮）也只有 `UKE GPU addon` 而无 bringup 行。**不是 bringup 没跑**（`S irq`/`H0 R1 I100000`/`P published` 都在），只是日志盲区。

结论：**日志丢失，不是安装跳过**；解释 7035b 只需 `a5.0` + 时间线。另：`native_gpu_addon_status=0`、`protected 36 (0)`（1255/133826 有）表明保护 xattr 设置成功。

---

## 2. Q4：`o0`/`n` 精确含义 + 崩溃是插件加载失败还是 display 未附加？

### 2.1 字段来源（源码）
- `o<opens>/<busy>/<closes>`：`d.opens` = **插件类型**打开成功数。`drivers/Adreno740/NativeAdrenoPublish.cpp:2190-2233`：只有 `type==NativeAdrenoPluginOpenType`（0x4147）才被服务；成功 `mount()` 后 `opens++`。`busy` = `kIOReturnBusy` 拒绝（cap/mount 失败）；`closes` = 关闭数。
- `n<name_reads>`：`native_adreno_metal_diag.name_reads`，仅当 `native_adreno_note_property_read("MetalPluginName")` 时 +1（`NativeAdrenoPublish.cpp:2235-2250`）；由 `NativeAdrenoAccelerator.cpp:18,40,45,50` 的属性读取钩子触发。即 **IOGPU/Metal discovery 每读一次加速器的 `MetalPluginName` 属性 n+1**。
- `S` 行（`GpuPowerProbe.cpp:1360-1371`）：`S<proc><P plugin type|F foreign> <macf>` + `x c f l g u`。`F` = `type != 0x4147`。`WindowF0` = WindowServer 用 foreign type 打开、MACF 判定 0（允许），随后驱动按设计 `kIOReturnUnsupported` 拒绝（`NativeAdrenoPublish.cpp:2190-2197`：IOGPU 原生 type 1 不是本驱动服务对象）。
- `K` 行（`GpuPowerProbe.cpp:1339-1347`）：插件进度 markers（open types `0x4147xxxx`，`NativeAdrenoPublish.cpp:2071-2131`）：`1 started, 2 symbols, 3 opened, 1xxx probe`；`marks_total` 0 → `K0`。**K0 = 插件连“started”marker 都没发过 = 插件代码从未运行**。
- `k0`：`gMetalKext`，macOS 分支是 `OSKextLoadKextWithIdentifier("com.apple.iokit.IOGraphicsFamily")` 的返回值，0 = 成功（`GpuPowerProbe.cpp:1276-1283`）。**不是 IOGPUFamily**。
- `s5/0 r1`：`gMetalStage` 5 = published（1 kext load attempted, 2 parent metaclass, 3 class registered, 4 object init, 5 published）；`gMetalStatus=0`；`gMetalRegistered=1`。`MetalPluginName=NativeAdrenoMetalV2`（gpu-metal=2）、`MetalPluginClassName=NativeAdrenoMetalDevice`（line 1301-1302），`accelerator->attach(...); registerService()` 成功。
- `d00:0/14`：adrenoprobed 从未出现（启动项在 addon 的 LaunchDaemons，macOS 未挂 addon daemons；不参与 Metal 路径）。

### 2.2 实际序列（7035b）
- 49.248 `M a5.0/0.ffffffff k0 s5/0 r1 o0/0/0 n1 d00:0/14`，`K0`，`S` 行 `x0 c0 f0 l0/0 g30 u0`；
- 52.1 前后 `S WindowF0`（WindowServer foreign open，驱动拒绝）；
- 75.790 `AMFI: Denying core dump for pid 105 (WindowServer)`（第一次 WS 死亡）；之后 106.63 / 137.31 / 168.29 / 199.16 …约每 30.8 s 一次；
- `n`：49.25 n1、77.71 n2、108.23 n3、138.57 n4 …**每次 WS 启动 +1**；`o` 始终 0、`K` 始终 0。
- 1255 同样：n1 52.16、n2 80.67、n3 111.21…，WS corpse 78.85/109.79/140.53/…（~31 s）。

### 2.3 结论：插件加载失败，不是 display 未附加
- `NativeLegacyDisplay: display object not attached (kext 0)`：来源 `drivers/GopFramebuffer/NativeLegacyDisplay.cpp:4242-4257` `attachDisplayObject()`：在 framebuffer start 时**异步线程**加载 `IOGraphicsFamily`（`loaded=0`=kOSReturnSuccess），尝试 `OSMetaClass::allocClassWithName("IODisplay")` → init → `display->attach(self)`；失败则打印 not attached。它发生在 35.79 s（WS 启动前 12 s），而且：framebuffer/scanout 是 NativeLegacyDisplay 自己的 DPU/GOP 路径（文本控制台正常）；12-19 成功点亮桌面的同一套显示驱动也走这条辅助 `IODisplay` 探测。**它是既有良性告警，与 WS 崩溃无因果**（每轮都有，包括 12-19 前的工作状态）。
- WS 崩溃链：`+[IOGPUMetalDevice registerAcceleratorService:]` 读 `MetalPluginName`（n+1）→ 在 `/Library/GPUBundles`、`/System/Library/Extensions` 找 `<MetalPluginName>.bundle` 并做 `rootless_check_trusted_class(bundle,"KernelExtensionManagement")` → 未接受 → 无 Metal 设备 → `WSSystemCanCompositeWithMetal` 里 abort（sheng run64 同款；Allenwdk/UniXNU-uke PR #12 记录同类 abort）→ AMFI 拒绝 core dump → launchd 重启 → 循环。AMFI "Denying core dump" 是**结果**不是原因（同一日志里有多进程 corpse，只有 WS 的行对应崩溃循环）。
- 另排除：`MetalPluginClassName` 不匹配（PR #12）——clean 12-30 内核二进制字符串 `NativeAdrenoMetalDevice`=1、`NativeAdrenoMetalV2Device`=0（`GpuPowerProbe.cpp:1302` 固定设置 `NativeAdrenoMetalDevice`），V2 bundle Info.plist 的 `NSPrincipalClass`=NativeAdrenoMetalDevice（9ab/82c/7035b 三者一致）。
- 另排除：publish marker 缺失（12-19 的根因）——7035b 的 `merged.gpuaddon` 明确含 `GPUBundles/NativeAdrenoMetal.publish`（2 B，mode 755）与 `GPUBundles/NativeAdrenoMetalV2.publish`；且 9ab2d5af/cb282cfd/7035cd1 的 `nm_check_publish_marker()` macOS 逻辑完全相同（见 §4）。
- 获取崩溃原因的最小诊断：kernel log 不会记录用户态 abort 文本/栈。要拿 `.ips` 只能在 macOS 内读 `/Library/Logs/DiagnosticReports/`（当前无 SSH；stock recovery 也挂不了 SHNGDATA 里的 APFS Data）。当前最可靠判据就是 `o>0/K>0` 是否出现；在 `o>0` 后若仍崩，再考虑读 crash report。`kmutil` 不可用（1255: `AppleImage4: caller not entitled: p = kmutil.184, entitlement = com.apple.private.security.AppleImage4.user-client`）。

---

## 3. Q1 + 根因：上游/源码考古

### 3.1 精确回归 commit
- 仓库 `TongHuaQWQ/UniXNU-uke-macOS`，commit **`82ad1ae6fd0e80d343cfa208631693e43596c00e`**，committer date 2026-12-28 04:58:03（显示时区可能为 UTC；以 GitHub 页面为准），标题 `xnu(16k): wire native 16K + SM7675 3-cluster PME + CMA + swap/jetsam patches into series`。
  URL: https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/82ad1ae6fd0e80d343cfa208631693e43596c00e
  对 `patches/exp-16k/uke-enable-16k-pg.patch` 的 diff（`gh api repos/.../commits/82ad1ae6fd`）：
  ```diff
  +-	uint32_t system_view = 0;
  +-	if (native_gpu_addon_stage == 5 && PE_parse_boot_argn("gpu-bundle-system", &system_view, sizeof(system_view)) && system_view == 1) {
  ++	uint32_t system_view = 1;
  ++	PE_parse_boot_argn("gpu-bundle-system", &system_view, sizeof(system_view));
  ++	if (native_gpu_addon_stage == 5 && system_view == 1) {
  ```
  同时文件头注释新增 `#   - Default gpu-bundle-system=1 so WebKit GPU process / replayd map Metal bundle`。
- 后续 `4bf06cc333`（12-29 05:03，universal 8G/12G）只改注释/内存逻辑，**保留** default 1；当前上游 HEAD `087311a`（12-30 17:32 UTC? 本机 clone 12-31 01:32 +0800）仍然是 `system_view = 1`。→ 上游至今未修，无相关 open issue/PR。
- 12-19 状态：commit **`d95ee12c4bf34726074904141416ad0eff8689c2`**（12-19 15:10，`uke(macos-27.3): native 16K pages, ...`）的 `uke-enable-16k-pg.patch` 仅 47 行，只改 `__ARM_16K_PG__`/`ARM_PGSHIFT` 等；**无 `gpu-bundle-system` 改动** → default 0。
  `gh api repos/TongHuaQWQ/UniXNU-uke-macOS/contents/patches/exp-16k/uke-enable-16k-pg.patch?ref=d95ee12c4b` 已核对。

### 3.2 core 侧（`/Library/GPUBundles` + rootless）不是 12-30 才改的
- `gh api repos/TongHuaQWQ/UniXNU/commits?path=profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch&sha=macos`：只有 `f269e1c486`（2026-11-11 14:27，"profile: macOS 27.3 (26C5035r) as a thin uke profile"）——该补丁（写 `/Library/GPUBundles`、`native_gpu_bundle_protect`、`GPUBundles stage … protected %d (%d)`）自 11-11 起就在。`gpubundle-system-extensions-view.patch` / `gpucache-system-shader-cache-view.patch` 同 commit。
- core uke profile series（`profiles/os/macos-27.3-uke/patches/xnu/series`）：26 行 `macos-owner-data-firmlinks.patch`，38 行 `macos-gpu-bundles.patch`，58 行 `gpubundle-system-extensions-view.patch`，61 行 `gpucache-system-shader-cache-view.patch`；本地 clone `daafee3`（12-06）即如此；12-30 clean 清单 `package.manifest.json`：`core=daafee36c6f16d3d0734cf403170e074755ea6cb`、`baseline=f1c1674e14`、`device=9d1b7b3a…`、`kernel_run_id=52682415027`。
- 12-19 成功时 core 同为 daafee3 代 → 当时 `/Library/GPUBundles` 模式（default 0）**可工作**（BRINGUP 文档 §1.2：补 `GPUBundles/NativeAdrenoMetal.publish` 后 WindowServer 稳定点亮桌面；PR #1 于 12-20 合并）。

### 3.3 它山之石：sheng 实机记录（core 文档）
`gh-repos/UniXNU-core/docs/devices/sheng.md`（以及 sheng-alghiffaryfa19/ason-74/hyl0924/wzc35418 同文）：
- L552：`macOS 27.3: … gpu-bundle-system=1 is off: with the plugin only under /System/Library/Extensions IOGPU refuses it and WindowServer gets no Metal device.`
- L1056：`macOS 27.3: gpu-bundle-system=1 (the Metal plugin only through a union over /System/Library/Extensions, /Library/GPUBundles covered) left WindowServer without a Metal device: IOGPU's trusted-bundle check refuses the plugin there, WindowServer aborted in WSSystemCanCompositeWithMetal (run64). It stays off.`
→ 与 uke 的 `o0/K0/n++/WS 每 ~31 s 崩` 完全同构；sheng 的结论是**保持 off（默认 0）**，uke 12-28 却把默认值翻成 1。

### 3.4 其它上游相关 PR/issue（已检索）
- **Allenwdk/UniXNU-uke PR #12**（open，2026-12-07，作者 TongHuaQWQ）`GpuPowerProbe: keep MetalPluginClassName=NativeAdrenoMetalDevice macOS`：V2 只在 `TARGET_OS_IOS` 下改类名；macOS 上导出的 principal class 仍是 `NativeAdrenoMetalDevice`，若内核发布 `NativeAdrenoMetalV2Device` 则 WindowServer 在 `__WSSystemCanCompositeWithMetal_block_invoke` abort。→ clean 内核已发布 `NativeAdrenoMetalDevice`（二进制核验），不是当前原因；但印证“无 Metal 设备 → WSSystemCanCompositeWithMetal abort”这条链。
- **UniXNU/UniXNU PR #387**（open，2026-12-18，zjpyb）`fix(macos): keep files of the GPU bundle view out of the authenticated-open fallback`：`gpu-bundle-system=1` 下 union 视图的 `vfs_devvp()` 返回被覆盖根卷 device、未设 `mnt_devvp`，导致 `macos-owner-root-authenticated-open.patch` 回退把 view 内文件当 root 文件；修法是只接受自身带设备的挂载。评论称作者 Yoga Slim 7x 的日常桌面带 `gpu-bundle-system=1` 正常启动（12-18，核心 `a2b39a7` + 该 PR + #390 + 设备侧副本）。→ 说明 `=1` 在别的板/带该补丁栈时可工作（所以 uke 上 `=0` 是实验假设而非宇宙真理；但 uke 12-19 成功与 12-28 默认翻转的对照 + sheng run64 强烈指向它）。
- **TongHuaQWQ/UniXNU-uke-macOS PR #1**（closed 12-20，williammeow0）：12-19 bring-up 说明（`docs/BRINGUP-MACOS27-UKE-20261219.md`），记录 `NativeAdrenoMetalV2` 检查 `GPUBundles/NativeAdrenoMetal.publish`（偏移 `0xd5f83f`）、19 文件 addon、256GB UFS 需 `native-ufs-mcq=0`、必须 `-v -uketextconsole`。
- 未检索到 uke 上关于 `o0`、`/Library/GPUBundles` 信任、`display object not attached` 的独立 issue/PR；`NativeAdrenoMetal.publish` 全 GitHub 仅命中 PR #1 与一条无关 PR。

---

## 4. Q2：NativeMetal 9ab2d5af → cb282cfd → 7035cd1（与 o0 的关系，简版；t2/t5 有深挖）
- `nm_check_publish_marker()`（t1-scout 导出的 `.mm`：9ab 行 1528-1544、cb 行 1719-1740、7035 行 1877-1901）：三者 macOS 路径一致——`dladdr` 取 `NativeAdrenoMetalV2` 可执行路径 → 去掉 `MacOS`/`Contents`/`*.bundle` 三级 → 父目录为 `…/GPUBundles` → 检查 `<dir>/NativeAdrenoMetal.publish` 存在；否则看 `NATIVE_ADRENO_METAL_FORCE_PUBLISH=1`。`GPUBundles/NativeAdrenoMetal.publish` 在 7035b addon 中存在（2 B），**marker 不是当前阻塞**；env 兜底对 WindowServer 无效（launchd 不会给它该变量），无需设置。
- Info.plist（`NSPrincipalClass=NativeAdrenoMetalDevice`）、`CFBundleExecutable=NativeAdrenoMetalV2` 在 9ab2d5af、82c2454f、7035b 三者一致。
- 7035cd1 相对 9ab 多了 `#if TARGET_OS_OSX` 的 `IOGPUMetalDevice` 基类声明（行 1855-1861）与 `NSObject` shell/`initWithAcceleratorPort:` 重写（行 53851-53890）；`nm_check_publish_marker` 的 macOS 分支只是加了同样的 `#if TARGET_OS_OSX` 包裹，逻辑未变。未发现导致 marker/类名/ABI 必然失败的差异（t2-probe 继续逐函数 diff）。
- 9ab2d5af 现成 V2 artifact 已由 t5-scout 定位并下载：`TongHuaQWQ/UniXNU-uke-macOS` Actions run `50053305573`（分支 `nativemetal-ci-9ab2d5af`，12-17）artifact `macos27-native-metal-9ab2d5af`（3,393,156 B，今日 20:35 CST 到期）；run `50049386702` 同 artifact（20:14 到期）。已存 `.pi-board/fields/.../artifacts/t5-9ab2d5af/`（`NativeAdrenoMetalV2.bundle` + `trust.json`）。工作区 `artifacts/addon/gpuaddon-macos27.bin`（12-25）是 18 文件 V1-only（无 V2），不是 12-19 golden 19 文件 addon。
- 旧 30 文件 addon（`build/addon-merge-7035b/old.gpuaddon` = `merged` 的基础）：V1 bundle 5 文件 + V1 publish + V2 bundle 4 文件 + V2 publish + Shader Cache.app 等；7035b 在其上换入 7035cd1 V2。

---

## 5. Q3：IOGPU 加载路径与信任条件、如何验证

- 路径（`macos-gpu-bundles.patch` 文件头注释 1-6、17-23；core 源码注释）：`+[IOGPUMetalDevice registerAcceleratorService:]` 在 **`/Library/GPUBundles` 与 `/System/Library/Extensions`** 中按序找第一个 `gpu_bundle_find_trusted` 接受的 `<MetalPluginName>.bundle`；`gpu_bundle_find_trusted` 调 `rootless_check_trusted_class(bundle, "KernelExtensionManagement")`。可通过条件：SIP 关；或 bundle 在 authenticated root volume；或 bundle 的 rootless protection 只允许 KernelExtensionManagement 写。
- uke 的 SIP 开着、root 卷没有 Apple seal → 内核把 addon 的 `GPUBundles/` 文件写到 Data `/Library/GPUBundles`，对每个文件及每级目录（从 `/Library/GPUBundles` 到文件）设 `com.apple.rootless=KernelExtensionManagement` + `SF_RESTRICTED`（`native_gpu_bundle_protect_one`，`macos-gpu-bundles.patch:24-84`）。1255/133826 日志 `GPUBundles stage 5, status 0, protected 36 (0)` = 探测成功 + 36 次 protect_one 成功 + 0 错误。
- **默认 `gpu-bundle-system=1` 时**：`gpubundle-system-extensions-view.patch:27-47` 把 `/Library/GPUBundles` union-bind 到 `/System/Library/Extensions`，并用 `/private/var/ngpu/no-bundles` 空目录盖住 `/Library/GPUBundles`。→ `gpu_bundle_find_trusted` 在 `/Library/GPUBundles` 找不到（被盖），在 `/System/Library/Extensions` 找到 union 视图里的 bundle；**sheng 实测此路径被 IOGPU trusted-bundle check 拒绝**（§3.3）。1255 日志 line 456 就是该分支的 print。
- 运行时验证手段（受限）：macOS 在设备上运行时无 SSH/adb；Data 是 SHNGDATA 内的 APFS overlay，stock recovery 挂不了 → 无法直接 `ls -le@ /Library/GPUBundles`。可用证据链：
  1. 内核日志 `owner Data: GPU addon …; GPUBundles stage 5, status 0, protected 36 (0)`（文件在/保护成功）+ 是否存在 `owner Data: GPU bundles over /System/Library/Extensions`（判断 union 是否生效；等 boot-arg 改后**应消失**）；
  2. 心跳 `M … o>0` + `K` 行非 0（插件收到 marker 并成功 open 0x4147）+ `R`/`T`（GPU7/GPU8 宽行，插件自报）；
  3. `S` 行出现 `WindowP…`（插件类型 open 尝试）而不是只有 `WindowF0`；
  4. `kmutil` 在设备上被 AppleImage4 权限挡（1255 日志 `AppleImage4: caller not entitled: p = kmutil.184…`），不作为验证手段；
  5. AMFI 侧：若插件加载了但 CDHash 不在 trustcache，会出现 AMFI 拦截/进程被杀（当前 7035b 无此类行，因为插件根本没加载到——切换 `=0` 后要留意）。
- 注意：`gpu-bundle-system=1` 的动机是 WebKit GPU process / replayd 的 sandbox 只允许从 `/System/Library/Extensions` 映射代码；`=0` 恢复 12-19 的 `/Library/GPUBundles` 模式后，**桌面应亮**，但 WebKit GPU 子进程可能仍拿不到 Metal（12-19 的已知局限）；这是后续要另行解决的问题（例如让 union 视图满足 trusted-bundle check / 放行 `/Library/GPUBundles` 的 sandbox profile），不要和“桌面点亮”混为一谈。

---

## 6. Q6：优先级实验（全部围绕 o 0→>0 + WindowServer 稳定）

### E1（P0，零内核重建，~2 分钟）：`gpu-bundle-system=0`
- 改点：payload 的 `/EFI/UniXNU/unixnu.toml` 的 `args` 字符串（当前 1002 B）。r16-uke DarwinBoot `CommandLine[1024]`，`Index >= 1023` 会打印 `DARWINBOOT: boot args rejected at N` 并拒绝（`D:\mipad\DarwinBoot_r16-uke.c:1093,1132-1138`）。**不要直接 append**（1002+20=1022 内容即 1022+? 实际 ` gpu-bundle-system=0`=20 → 1022，仍在 1023 内但只剩 1 B；为稳妥删掉冗余的 ` bluetooth=0`——`BluetoothProbe.cpp:656` 缺省即关闭）。
- 新 args = 旧 args − `" bluetooth=0"` + `" gpu-bundle-system=0"` → **1010 B**（已验证 replace 结果）。
- 不改 kernel/ADT/trustcache/addon；直接复用 `payload-clean-addon-7035b.img` 改 toml 后 `make_vendor_boot.py` 重打包（脚本片段见下）。
- 预期日志特征（成功）：
  - 无 `owner Data: GPU bundles over /System/Library/Extensions:` 行；
  - 仍有 `owner Data: GPU shader cache /private/var/tmp/NativeAdrenoMetal.cache shown at /Library/GPUBundles/NativeAdrenoMetal.cache: step 4, 0`（`gpucache-system-shader-cache-view.patch:68-78`，covered=false 时分枝）；
  - `M a5.0/0.ffffffff k0 s5/0 r1 o<≥1>/0/<n> …`，`K` 非 0（如 `K1 1` → `K… 2 3`），随后 `R …`/`T …`（GPU7/GPU8）；
  - WindowServer 启动后 **>2 分钟不再** `AMFI: Denying core dump for pid … (WindowServer)`；屏幕由 `-uketextconsole` 控制台 handOff 到桌面。
  - 若 `o>0` 但屏幕仍停在文字控制台/崩溃：看 `R`/`T` 行、`S` 行、GPU7/8（插件自报）以及是否 `handOffConsole`（12-19 文档 §1.4 要求 `-v -uketextconsole`，已在 args 中）。
- 命令（**未执行**，lead 可直接跑；基于 `tools/make_clean_addon_v2.py` 的同一套 PyFatFS + `tools/make_vendor_boot.py`）：
  ```python
  # build payload-clean-addon-7035c.img (args: -bluetooth=0 +gpu-bundle-system=0) + vendor_boot-clean-addon-7035c.img
  import re, shutil, subprocess, sys
  sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
  from pyfatfs.PyFatFS import PyFatFS
  OUT = r'D:\mipad\build\images-clean'
  src = OUT + r'\payload-clean-addon-7035b.img'
  dst = OUT + r'\payload-clean-addon-7035c.img'
  shutil.copyfile(src, dst)
  fs = PyFatFS(dst, read_only=False)
  t = fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()
  m = re.search(r'args = "([^"]*)"', t); a = m.group(1)
  assert 'gpu-bundle-system' not in a and 'gpu-addon=1' in a and ' gpu-bundle-system=0' not in a
  a2 = a.replace(' bluetooth=0', '', 1) + ' gpu-bundle-system=0'
  assert len(a2) == 1010 and len(a2) <= 1023
  t2 = t[:m.start(1)] + a2 + t[m.end(1):]
  fs.remove('/EFI/UniXNU/unixnu.toml'); fs.writebytes('/EFI/UniXNU/unixnu.toml', t2.encode()); fs.close()
  subprocess.run([sys.executable, r'D:\mipad\tools\make_vendor_boot.py',
                  r'D:\uke-dump\stock\vendor_boot_a.img', dst,
                  OUT + r'\vendor_boot-clean-addon-7035c.img'], check=True)
  ```
  验证 payload：`python -c "import sys,tomllib; sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages'); from pyfatfs.PyFatFS import PyFatFS; fs=PyFatFS(r'D:\mipad\build\images-clean\payload-clean-addon-7035c.img', read_only=True); t=tomllib.loads(fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()); print(t['entry'][0]['args'])"`
  刷机：复制 `tools/flash-clean-addon-v2-7035b.ps1` 为 `...7035c.ps1`，只替换 `vendor_boot-clean-addon-7035b.img` → `vendor_boot-clean-addon-7035c.img`（boot_a r16 UEFI、recovery、misc、set_active a 不变）。
  读日志：沿用 13:51 的 UKELLOG1 抓取流程（`logs/ukelog-*.bin` + `tools/decode-ukelog.py` 或 `tools/parse_clean_7035b.py` 改路径），检查 `UKE GPU3: M`/`UKE GPU4: K`/`AMFI: Denying core dump`。
- 风险/判读：若 union 行消失但 `o` 仍 0/K0 → 不是 union 问题（转 E2：V2 版本/trustcache/AMFI；看有无 AMFI 拒绝日志、`S` 行是否仍 `WindowF0`）。若出现 AMFI kill 或 `K1` 后崩 → 插件加载了但 CDHash/签名/内部步骤失败，换 9ab2d5af golden V2（E2）。

### E2（P1）：若 E1 后 o 仍 0 —— 换回 9ab2d5af golden V2（t5-scout 已下载）
- 用 `artifacts/t5-9ab2d5af/NativeAdrenoMetalV2.bundle` 替换 7035b 的 V2 bundle（沿用 `make_clean_addon_v2.py --bundle-dir <dir> --tag v2-9ab-g0`），trustcache 里把 V2 CDHash 换成 9ab2d5af 的（`trust.json` 有 CDHash；或重签后替换）。保持 `gpu-bundle-system=0`。
- 验证指标同 E1（o>0、K 非 0、WS 不崩）。这是 12-19 实机验证过的二进制 + 已验证的默认 0 模式，最接近黄金复现。

### E3（P2）：回退默认值重编内核（不依赖 boot-arg）
- 改 `patches/exp-16k/uke-enable-16k-pg.patch` 的 `bsd/kern/kern_exec.c` hunk 为 pre-82ad1ae6fd 形式（`uint32_t system_view = 0; if (... PE_parse_boot_argn(...) && system_view == 1)`），即 12-19 的 default 0；重编 kernel → 重新打包 payload。等价于 E1，但可以顺带加一行诊断 print（例如打印 `system_view`、`native_gpu_bundle_system_view`）。
- 不建议：`gpu-bundle-system=1`（显式确认有害于 IOGPU 信任）；不需要 `gpu-bundle-system` 的 union 变体。

### E4（P2，仅当 o>0 后仍崩时）：拿 WindowServer crash report / 插件自报
- 读 `R`（GPU7）与 `T`/`W`（GPU8）宽行：插件 `SetMetadata` 自报（`GpuPowerProbe.cpp:1349-1358` 会镜像为 `UKE GPU7:`/`UKE GPU8:`）。
- 若需要 `.ips`：在 macOS 里（若后续有 SSH/自动登录）读 `/Library/Logs/DiagnosticReports/WindowServer-*.ips`；或临时内核补丁在 `proc_exit` 打印 exit status/signal（读 `p->p_xstat`）；当前日志里只有 `AMFI: Denying core dump` 与 `EXC_CORPSE_NOTIFY`。
- `diag=1`/`uke-diag-log=1` 只加 GpuPowerProbe 诊断（GPU 时钟/DCVS/MEM/HW），不会给 WS 崩溃原因；且当前 args 已 1002 B，加不了。

### E5（P3，长期）：让 union 视图也被 IOGPU 信任
- 若需要 WebKit/replayd 也能映射 Metal 插件，需解决 `gpu-bundle-system=1` 的 trusted-bundle check（sheng run64 拒绝）：方向包括让 union 视图的 vnode/挂载满足 `rootless_check_trusted_class`（与 `vfs_devvp`/`mnt_devvp`、`macos-owner-root-authenticated-open` 及 PR #387 相关），或给 WebKit/replayd sandbox profile 放行 `/Library/GPUBundles`。这是 12-28 默认翻转想解决但没验证的问题；先 E1 让桌面回来，再评估。

---

## 7. 关键证据索引（本地）
- `logs/ukelog-135158.bin` / `ukelog-latest.bin`：7035b 原始记录（268 条；seq1 止 38.029475；seq2 38.458448..40.041953，含 load_init 38.599959，无 addon/GPU 文本）。
- `logs/clean-boot-7035b.log`：7035b 解码（`M a5.0/0.ffffffff k0 s5/0 r1 o0/0/0 n1…` 行 939/998/1041/1171/1204/1228/1407/1514；AMFI WS 行 1210/1379/1495/1616/1804/1811/2029/2132/2265/2289/2473/2492/2588/2660/2729/2801/2889/3047）。
- `logs/clean-boot-1255.log`：12:55 轮（addon 行 455-458；union 行 456；WS 行 1424/1625/1758/1977）。
- `logs/ukelog-120020.bin`（=11:37 轮，`tools/old1050_gpu.py` 使用）：同样有 union 行（41.349746）、`M a5.0… o0… n1`（52.921365）、WS corpse 79.475540。
- `logs/ukelog-133826.bin`：13:38 轮；`UKE GPU addon`=1、union=1、无 GPU m9（bringup 盲区）。
- `build/images-clean/payload-clean-addon-7035b.img`：kernel lzma sha256 `fb0b29ecad95…`，与 1255/1338 轮 payload 相同（`payload-clean-addon.img`/`-7035.img` 同 hash）；ADT 同为 `6a2398c159b7…`；仅 addon/trustcache 不同。
- `artifacts/uke128-clean/extracted/kernel.macho`（sha256 `1068ce47…`）：含 `UKE GPU addon: stage=`、`owner Data: GPU bundles over /System/Library/Extensions`、`GPU shader cache`、`protected %d (%d)`、`GPUBundles stage`、`GPU m%u mapped=%02x running`；`NativeAdrenoMetalDevice`=1、`NativeAdrenoMetalV2Device`=0。
- 源码：`gh-repos/UniXNU-uke-macOS/package/GpuPowerProbe.cpp:1314-1373, 1269-1313, 238-260, 2362-2389, 2411-2419`；`package/UkeLastLog.c:395-418, 478-506`；`drivers/Adreno740/NativeAdrenoPublish.cpp:2071-2131, 2133-2233, 2235-2250`；`drivers/GopFramebuffer/NativeLegacyDisplay.cpp:4242-4257`；`patches/exp-16k/uke-enable-16k-pg.patch:101-115`（当前 default 1）。
- 补丁：`gh-repos/UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu-12377/{macos-gpu-bundles,gpubundle-system-extensions-view,gpucache-system-shader-cache-view,macos-owner-data-firmlinks}.patch`；`gh-repos/UniXNU-core/patches/xnu-12377/zzy-native-gpu-addon-mount.patch`；`gh-repos/zz324-full/patches/exp-16k/uke-enable-16k-pg.patch`（同 default 1）。
- 文档：`gh-repos/UniXNU-uke-macOS/docs/BRINGUP-MACOS27-UKE-20261219.md`；`gh-repos/UniXNU-core/docs/devices/sheng.md:552,1056`。
- 上游：`TongHuaQWQ/UniXNU-uke-macOS` commits `82ad1ae6fd…`（12-28 default 1）、`d95ee12c4b…`（12-19）、`4bf06cc333…`（12-29）；PR #1；`Allenwdk/UniXNU-uke` PR #12；`UniXNU/UniXNU` PR #387。
- DarwinBoot：`D:\mipad\DarwinBoot_r16-uke.c:1093,1132-1138`（`CommandLine[1024]`，Index≥1023 拒绝并打印 `DARWINBOOT: boot args rejected at %lu`）。
- `artifacts/addon/gpuaddon-macos27.bin`（12-25，18 文件 V1-only）；`artifacts/t5-9ab2d5af/`（t5-scout 下载的 golden V2 bundle + trust.json）。
