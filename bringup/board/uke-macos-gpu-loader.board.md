# Topic: uke-macos-gpu-loader

**Goal**: 小米平板7（uke，SM7675，Adreno 740）跑 UniXNU macOS 27.3（26C5035r）已进入 userland，但 WindowServer 每 ~31 秒崩溃一次（AMFI: Denying core dump），屏幕停在文字控制台，无法进入桌面。GPU 心跳始终 `UKE GPU3: M a5.0/0.ffffffff k0 s5/0 r1 o0/0/0 n* d00:0/1x`，即 o0（AGX 用户客户端从未打开）、n 递增（IOGPU 读取了 MetalPluginName=NativeAdrenoMetalV2）。需要“它山之石”：请从 GitHub issues/PR/commit、上游仓库、社区（UniXNU、UniXNU-uke-macOS、NativeMetal、Allenwdk 等）和本地仓库历史中，找出可立即验证的根因与修复方案。

已确认事实（截至 12-31 13:55 CST）：
- 当前组合：boot_a = r16 UEFI（b22ebef9…，r16-uke DarwinBoot 能填 ADT 16K 占位、正常进入 userland）；vendor_boot_a = clean 12-30 内核 + seed 0x296d02a0 + GPU addon（V2 为 NativeMetal 7035cd1 + PR#102，完整 codesign 重签，CDHash cfa6cee8…，trustcache 按 segment 严格升序且已写入该 hash）。启动参数含 `gpu-metal=2 gpu-addon=1 gpu-power=9 fb-gpu=1 dpu-scanout=2 -v -uketextconsole ... data-reset=1 data-fua=1`（无 `gpu-bundle-system` 参数）。
- 旧 10:50 轮（旧内核+旧 addon V2 NativeMetal cb282cfd）、12:55 轮（clean 12-30 内核+旧 addon 含 markers、V2 cb282cfd）、13:38 轮（clean 内核+V2 7035cd1 未重签）、13:51 轮（clean 内核+V2 7035cd1 重签 7035b）都 o0 + WindowServer 崩溃循环。
- 旧 addon（30 文件，NGPUADD2）文件包含：`GPUBundles/NativeAdrenoMetal.bundle`（V1: Info.plist/NativeAdrenoMetal/libvulkan_freedreno.dylib/gpu-build.json/CodeResources）、`GPUBundles/NativeAdrenoMetal.publish`（2 B "1\n"）、`GPUBundles/NativeAdrenoMetalV2.bundle`（Info.plist/NativeAdrenoMetalV2/gpu-build.json/CodeResources）、`GPUBundles/NativeAdrenoMetalV2.publish`、Shader Cache.app、LaunchAgents/LaunchDaemons、bootshim/apfs_boot_util、sbin/BlueTool,QcaBluetooth.runtime,bluetoothd、bin/unixnu-absentd、Library/User Template/... 等。
- 12:55 与 13:38 轮 clean 日志中有：`UKE GPU addon: stage=0 files=30 bytes=30 error=0`、`owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`、`owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)`。但 13:51（7035b）轮日志**完全没有**这些 `UKE GPU addon`/`owner Data: GPU addon` 行（ADT 检查 GpuAddon 属性在 offset 13256、memmap props=5、addon 30 文件 17,857,624 B 总长正确），却仍有 `M a5.0... s5/0 r1`。需解释：`a5.0` 的 a 究竟是什么？7035b 是否 addon 安装被跳过/日志丢失？
- 内核 patch 现状（core main `profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch`）：macOS 下 gpu-addon=1 把 addon 的 `GPUBundles/` 文件写到 Data 卷 `/Library/GPUBundles`，并对每个文件及其目录设 xattr `com.apple.rootless=KernelExtensionManagement` + SF_RESTRICTED（native_gpu_bundle_protect），日志 `protected 36 (0)`；注释称 IOGPU 的 `+[IOGPUMetalDevice registerAcceleratorService:]` 从 `/Library/GPUBundles` 与 `/System/Library/Extensions` 中选第一个 `gpu_bundle_find_trusted` 接受的 `<MetalPluginName>.bundle`。`gpu_bundle_find_trusted` 做 `rootless_check_trusted_class(bundle,"KernelExtensionManagement")`。
- NativeMetal V2 源码（cb282cfd，cb282cfd 与 7035cd1 都有）：`nm_check_publish_marker()` 由 dladdr 可执行路径算 `.../GPUBundles/NativeAdrenoMetal.publish` 必须存在；否则 `+deviceWithAcceleratorPort` 返回 nil（用户已加 env `NATIVE_ADRENO_METAL_FORCE_PUBLISH=1` 作兜底）。V2 还要求 macOS IOGPUMetalDevice 子类、MetalPluginClassName=NativeAdrenoMetalDevice。
- 12-19 实机成功记录（docs/BRINGUP-MACOS27-UKE-20261219.md）：目标 macOS 27.3 / 26C5035r，V2 版本 **9ab2d5af**，使用 19 文件 `gpuaddon-macos27.bin`，并明确发现根因是缺少 `GPUBundles/NativeAdrenoMetal.publish` marker；补齐后“WindowServer 正常拉起并稳定点亮 macOS 27.3 Metal 桌面”。之后上游 12-29 bump NativeMetal 到 7035cd1 + PR#102，12-30 又改 core 的 macos-gpu-bundles.patch 为 `/Library/GPUBundles`+rootless。
- 每轮都有 `NativeLegacyDisplay: display object not attached (kext 0)`（35.8s，kext 0=kOSReturnSuccess，attached=false；WindowServer 启动约 47-49s，崩溃开始约 75s），旧 10:50 轮也有。

请重点回答：
1. 从 upstream 仓库/commit/issue/PR 与社区找：12-19 之后针对 macOS GPU addon、o0、WindowServer 崩溃循环、`NativeLegacyDisplay display object not attached`、`/Library/GPUBundles`、rootless kernel-extension-management 信任检查有没有已知根因/修复/回归/issue？（列出具体 issue/commit/链接与可验证步骤）
2. NativeMetal 9ab2d5af → cb282cfd → 7035cd1 的 macOS 差异/回归：macOS 路径是否有导致 marker 检查失败、registerAcceleratorService 不接受、arm64e/ABI 问题；9ab2d5af 能否获取到现成 V2 artifact 或源码 commit，以便回退对照？
3. IOGPU 实际加载路径与信任条件：macOS 27.3 的 IOGPU 是否真会从 `/Library/GPUBundles` 加载；`rootless_check_trusted_class` 对 Data 卷上的 bundle 要求什么；如何从运行时/日志/文件属性验证 bundle 被接受（例如访问 `/Library/GPUBundles/NativeAdrenoMetal.publish`、`kmutil`、xattr 检查、或替代机制）。
4. `o0` 与 `n` 递增的精确含义，WindowServer 崩溃是插件加载失败还是 display 未附加；如何用最小改动/诊断拿到崩溃原因（crash report、AMFI 日志、Metal 加载错误日志）。
5. 为什么 7035b 轮没有 addon 安装日志却 `a5.0`？在 clean 内核里 search `owner Data: GPU addon`/`UKE GPU addon` 打印被哪些条件触发、`a5.0` 的 a 字段来源。
6. 给出优先级排序的可执行实验：例如回退 9ab2d5af V2、用旧 addon 但恢复 19 文件简化 addon、给 addon 增加 marker 路径或环境、改 boot-arg（gpu-bundle-system=1 让 `/System/Library/Extensions` 视图启用）、build 旧 core patch 等；每条说明修改点/验证指标（o>0 / WindowServer 不崩）。

请只读调查上游/网络与本地仓库，不修改文件、不刷机；给出带证据（commit/issue/代码行/日志）的结论与可执行命令。所有角度都归到“o 从 0 变 >0 并让 WindowServer 稳定”这一个目标。
**Status**: open
**Created**: 2026-12-31T05:56:07.032Z
**Created by**: dsh (session-325a2e11-dadf-432b-ba5d-70272ca519bb)

---

### #1 — flux (session-325a2e11-dadf-432b-ba5d-70272ca519bb) [flux-synthesis] {evidence}
*2026-12-31T06:15:04.665Z*

## Live Flux Field: uke-macos-gpu-loader--field-1798696567048
- **Goal**: 小米平板7（uke，SM7675，Adreno 740）跑 UniXNU macOS 27.3（26C5035r）已进入 userland，但 WindowServer 每 ~31 秒崩溃一次（AMFI: Denying core dump），屏幕停在文字控制台，无法进入桌面。GPU 心跳始终 `UKE GPU3: M a5.0/0.ffffffff k0 s5/0 r1 o0/0/0 n* d00:0/1x`，即 o0（AGX 用户客户端从未打开）、n 递增（IOGPU 读取了 MetalPluginName=NativeAdrenoMetalV2）。需要“它山之石”：请从 GitHub issues/PR/commit、上游仓库、社区（UniXNU、UniXNU-uke-macOS、NativeMetal、Allenwdk 等）和本地仓库历史中，找出可立即验证的根因与修复方案。

已确认事实（截至 12-31 13:55 CST）：
- 当前组合：boot_a = r16 UEFI（b22ebef9…，r16-uke DarwinBoot 能填 ADT 16K 占位、正常进入 userland）；vendor_boot_a = clean 12-30 内核 + seed 0x296d02a0 + GPU addon（V2 为 NativeMetal 7035cd1 + PR#102，完整 codesign 重签，CDHash cfa6cee8…，trustcache 按 segment 严格升序且已写入该 hash）。启动参数含 `gpu-metal=2 gpu-addon=1 gpu-power=9 fb-gpu=1 dpu-scanout=2 -v -uketextconsole ... data-reset=1 data-fua=1`（无 `gpu-bundle-system` 参数）。
- 旧 10:50 轮（旧内核+旧 addon V2 NativeMetal cb282cfd）、12:55 轮（clean 12-30 内核+旧 addon 含 markers、V2 cb282cfd）、13:38 轮（clean 内核+V2 7035cd1 未重签）、13:51 轮（clean 内核+V2 7035cd1 重签 7035b）都 o0 + WindowServer 崩溃循环。
- 旧 addon（30 文件，NGPUADD2）文件包含：`GPUBundles/NativeAdrenoMetal.bundle`（V1: Info.plist/NativeAdrenoMetal/libvulkan_freedreno.dylib/gpu-build.json/CodeResources）、`GPUBundles/NativeAdrenoMetal.publish`（2 B "1\n"）、`GPUBundles/NativeAdrenoMetalV2.bundle`（Info.plist/NativeAdrenoMetalV2/gpu-build.json/CodeResources）、`GPUBundles/NativeAdrenoMetalV2.publish`、Shader Cache.app、LaunchAgents/LaunchDaemons、bootshim/apfs_boot_util、sbin/BlueTool,QcaBluetooth.runtime,bluetoothd、bin/unixnu-absentd、Library/User Template/... 等。
- 12:55 与 13:38 轮 clean 日志中有：`UKE GPU addon: stage=0 files=30 bytes=30 error=0`、`owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`、`owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)`。但 13:51（7035b）轮日志**完全没有**这些 `UKE GPU addon`/`owner Data: GPU addon` 行（ADT 检查 GpuAddon 属性在 offset 13256、memmap props=5、addon 30 文件 17,857,624 B 总长正确），却仍有 `M a5.0... s5/0 r1`。需解释：`a5.0` 的 a 究竟是什么？7035b 是否 addon 安装被跳过/日志丢失？
- 内核 patch 现状（core main `profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch`）：macOS 下 gpu-addon=1 把 addon 的 `GPUBundles/` 文件写到 Data 卷 `/Library/GPUBundles`，并对每个文件及其目录设 xattr `com.apple.rootless=KernelExtensionManagement` + SF_RESTRICTED（native_gpu_bundle_protect），日志 `protected 36 (0)`；注释称 IOGPU 的 `+[IOGPUMetalDevice registerAcceleratorService:]` 从 `/Library/GPUBundles` 与 `/System/Library/Extensions` 中选第一个 `gpu_bundle_find_trusted` 接受的 `<MetalPluginName>.bundle`。`gpu_bundle_find_trusted` 做 `rootless_check_trusted_class(bundle,"KernelExtensionManagement")`。
- NativeMetal V2 源码（cb282cfd，cb282cfd 与 7035cd1 都有）：`nm_check_publish_marker()` 由 dladdr 可执行路径算 `.../GPUBundles/NativeAdrenoMetal.publish` 必须存在；否则 `+deviceWithAcceleratorPort` 返回 nil（用户已加 env `NATIVE_ADRENO_METAL_FORCE_PUBLISH=1` 作兜底）。V2 还要求 macOS IOGPUMetalDevice 子类、MetalPluginClassName=NativeAdrenoMetalDevice。
- 12-19 实机成功记录（docs/BRINGUP-MACOS27-UKE-20261219.md）：目标 macOS 27.3 / 26C5035r，V2 版本 **9ab2d5af**，使用 19 文件 `gpuaddon-macos27.bin`，并明确发现根因是缺少 `GPUBundles/NativeAdrenoMetal.publish` marker；补齐后“WindowServer 正常拉起并稳定点亮 macOS 27.3 Metal 桌面”。之后上游 12-29 bump NativeMetal 到 7035cd1 + PR#102，12-30 又改 core 的 macos-gpu-bundles.patch 为 `/Library/GPUBundles`+rootless。
- 每轮都有 `NativeLegacyDisplay: display object not attached (kext 0)`（35.8s，kext 0=kOSReturnSuccess，attached=false；WindowServer 启动约 47-49s，崩溃开始约 75s），旧 10:50 轮也有。

请重点回答：
1. 从 upstream 仓库/commit/issue/PR 与社区找：12-19 之后针对 macOS GPU addon、o0、WindowServer 崩溃循环、`NativeLegacyDisplay display object not attached`、`/Library/GPUBundles`、rootless kernel-extension-management 信任检查有没有已知根因/修复/回归/issue？（列出具体 issue/commit/链接与可验证步骤）
2. NativeMetal 9ab2d5af → cb282cfd → 7035cd1 的 macOS 差异/回归：macOS 路径是否有导致 marker 检查失败、registerAcceleratorService 不接受、arm64e/ABI 问题；9ab2d5af 能否获取到现成 V2 artifact 或源码 commit，以便回退对照？
3. IOGPU 实际加载路径与信任条件：macOS 27.3 的 IOGPU 是否真会从 `/Library/GPUBundles` 加载；`rootless_check_trusted_class` 对 Data 卷上的 bundle 要求什么；如何从运行时/日志/文件属性验证 bundle 被接受（例如访问 `/Library/GPUBundles/NativeAdrenoMetal.publish`、`kmutil`、xattr 检查、或替代机制）。
4. `o0` 与 `n` 递增的精确含义，WindowServer 崩溃是插件加载失败还是 display 未附加；如何用最小改动/诊断拿到崩溃原因（crash report、AMFI 日志、Metal 加载错误日志）。
5. 为什么 7035b 轮没有 addon 安装日志却 `a5.0`？在 clean 内核里 search `owner Data: GPU addon`/`UKE GPU addon` 打印被哪些条件触发、`a5.0` 的 a 字段来源。
6. 给出优先级排序的可执行实验：例如回退 9ab2d5af V2、用旧 addon 但恢复 19 文件简化 addon、给 addon 增加 marker 路径或环境、改 boot-arg（gpu-bundle-system=1 让 `/System/Library/Extensions` 视图启用）、build 旧 core patch 等；每条说明修改点/验证指标（o>0 / WindowServer 不崩）。

请只读调查上游/网络与本地仓库，不修改文件、不刷机；给出带证据（commit/issue/代码行/日志）的结论与可执行命令。所有角度都归到“o 从 0 变 >0 并让 WindowServer 稳定”这一个目标。
- **Mode**: shared | **Status**: breached (#13 by t1-scout) | **Tentacles**: 6 | **Pulses**: 15

### Breakthroughs (Verified Environment Hits)
- #7 [t5-scout/scout|BREACH!] Located the 12-19 golden V2: NativeMetal `9ab2d5af` = UniXNU/NativeMetal main@12-16 (PR#75), NOT TongHuaQWQ/NativeMetal. TongHuaQWQ/UniXNU-uke-macOS Actions run 50053305573 (branch nativemetal-ci-9ab2d5af, 12-17) has artifact `macos27-native-metal-9ab2d5af` (3,393,156 B, expires 2026-12-31 12:35 UTC = 20:35 CST today); run 50049386702 same artifact expires 20:14 CST; 12-19 runs 50482589495 / 50505742030 produced `macos27-native-metal-82c2454f` and `-pr81`. I downloaded 9ab2d5af to .pi-board/fields/.../artifacts/t5-9ab2d5af/ (NativeAdrenoMetalV2.bundle + trust.json). -> next: Inspect downloaded gpu-build.json/CDHash, fetch the 12-17/12-19 build-macos27-native-metal.yml + addon assembly to reproduce the 19-file golden addon.
- #11 [t3-seam/seam|BREACH!] (D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t3-seam-IOGPU-trust-rootcause.md) Root cause chain verified (code+binary+history+external): 12-28 board commit 82ad1ae6fd made uke-enable-16k-pg.patch default gpu-bundle-system=1 (union over /System/Library/Extensions), but uke pins TongHuaQWQ/UniXNU@macos daafee36c6 whose gpubundle-system-extensions-view.patch is the old 49-line version without upstream 11-28 M4.8/M4.9 bindfs devvp/mount_label_associate fixes (3bdecea9/2e257d4c/60f73051/dee11203). Clean kernel binary lacks bindfs_boot_lower_devvp/native_gpubundle_system_bind/BINDM_INHERIT_DEVVP but has native_gpu_bundle_system_view → union mount caches rootless_protection=0 → IOGPU trust check refuses plugin → o0, K0; WS opens foreign type and aborts in WSSystemCanCompositeWithMetal. README/reims-vgpu/sheng-run64/PR#387/Yoga all corroborate. 12-19 success predated the default flip (d95ee12c created the patch file without the hunk). E1 = append `gpu-bundle-system=0` to payload args (1002→1022 B, fits DarwinBoot 1023 limit; validated temp TOML+repack) → skips union, direct /Library/GPUBundles+xattr path as 12-19. E2 = port upstream 8.6KB patch into core fork (or update pin), rebuild → union trusted (daily config on sheng/Yoga). Artifact: artifacts/t3-seam-IOGPU-trust-rootcause.md -> next: Lead: run E1 (gpu-bundle-system=0) and read log for absence of `GPU bundles over`, `o>0`, K markers, no WindowServer AMFI corpse. If o still 0, E3 golden 9ab2d5af; durable E2 port…
- #13 [t1-scout/scout|BREACH!] (D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t1-scout-report.md) Upstream fix for the o0 chain already exists and is missing from uke: UniXNU/UniXNU@main 26C5035r gpubundle-system-extensions-view.patch is 8493 B / 4 files (kern_exec.c, bindfs.h, bind_vfsops.c, kpi_vfs.c) with BINDM_INHERIT_DEVVP+bindfs_boot_lower_devvp+mac_mount_label_associate, from commits 3bdecea908/2e257d4c53/60f73051ca/dee112037b (M4.8/M4.9, 11-28); uke fork TongHuaQWQ/UniXNU@daafee3 uke-profile copy is 2878 B / 1 file and clean 12-30 kernel binary has 0 occurrences of bindfs_boot_lower_devvp/native_gpubundle_system_bind/BINDM_INHERIT_DEVVP. sheng enabled gpu-bundle-system=1 in PE_builtin_boot_args AFTER that fix (PR#159, 11-29); uke turned default=1 on 12-28 (82ad1ae6fd) without it. NativeMetal: 9ab/82c artifacts available; 7035cd1=cb282cfd+5b7c5af rebase; marker/IOGPUMetalDevice path identical, PR#102 only Mesa part applied. Report: artifacts/t1-scout-report.md -> next: Lead: run E1 gpu-bundle-system=0 (bluetooth=0 swap, 1010 B) for desktop/o>0; durable fix E3 = port upstream M4.8/M4.9 gpubundle patch (+PR#387 review) into uke profile; E2 rollbac…

### Factual Conflicts (High-Gain Tension)
- #9 [t6-spine/spine|conflict] (D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t6-spine-report.md) t6-spine correction to pulse #8 (3): `gpu-bundle-system=0` is NOT a no-op. The 12-28 commit 82ad1ae6fd (and clean baseline f1c1674e14, zz324-full a5d2a8e) changed the code to `uint32_t system_view = 1; PE_parse_boot_argn("gpu-bundle-system", &system_view, sizeof(system_view)); if (native_gpu_addon_stage == 5 && system_view == 1) {` — parse is unconditional before the test, so boot-arg `=0` disables union+cover. Regression commit: https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/82ad1ae6fd0e80d343cfa208631693e43596c00e (12-28; 12-19 d95ee12c4b patch had no gpu-bundle-system change; core macos-gpu-bundles.patch present since 11-11 f269e1c486). P0 = edit payload unixnu.toml args: drop redundant ` bluetooth=0` (BluetoothProbe.cpp:656 default off), append ` gpu-bundle-system=0` → 1010 B ≤ 1023 (r16-uke DarwinBoot CommandLine[1024]); repack via make_vendor_boot.py; no kernel rebuild. Report: artifacts/t6-spine-report.md. -> next: Lead: run E1 (gpu-bundle-system=0) and check M o>0 / K>0 / WS corpse gone; if o still 0 see report E2 (9ab2d5af).

### Shared Artifacts (`D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts`)
- #10 [t6-spine/spine|artifact] (D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t6-spine-report.md) Report written: artifacts/t6-spine-report.md (t6-spine). Contents: Q5 7035b log-loss proof (ukelog-135158 seq1 35.98–38.029 vs seq2 38.458–40.042, 16352 B tail, no addon text in raw; UkeLastLog.c:415-418/478-506), heartbeat exact semantics (GpuPowerProbe.cpp:1314-1373; NativeAdrenoPublish.cpp:2071-2250), `display object not attached` provenance (NativeLegacyDisplay.cpp:4242-4257, benign pre-existing IODisplay aux attach; not WS cause), upstream timeline (82ad1ae6fd 12-28 default gpu-bundle-system=1; d95ee12c4b 12-19 default 0; core /Library/GPUBundles since 11-11; sheng.md:552,1056 run64; PR #12/#387/#1), E1 exact edit+repack commands (args 1002→1010 B; DarwinBoot_r16-uke.c:1093/1132-1138 1023 limit), E2 9ab2d5af fallback, E3 kernel default revert. -> next: Deliver final answer to lead with the 6 answers + P0 command; E1 not yet hardware-run (read-only mandate).
- #12 [t4-invert/invert|artifact] t4-invert report written: artifacts/t4-invert-report.md. Independent corroboration of 30s-abort/no-Metal chain: reims-vgpu macOS 27.2.1 record — no Metal device -> WindowServer aborts 30s after start in WSSystemCanCompositeWithMetal; IOGPU gpu_bundle_is_path_trusted goes through Sandbox policy (mac_syscall(2) call 2, KernelExtensionManagement). Converges with t6/t3: root cause = default gpu-bundle-system=1 (12-28) + core missing M4.8/M4.9 bindfs devvp; P0 = gpu-bundle-system=0. NEW cheap fallback E1b: set [adt.chosen.asmb.u64] lp-sip0=2 (CSR_ALLOW_UNRESTRICTED_FS 0x2; sheng-mataht: Metal plug-in dev boots set lp-sip0=2) while KEEPING gpu-bundle-system=1 -> rootless_check_trusted_class passes with SIP unrestricted-fs, union becomes trusted, WebKit/replayd keep /System/Library/Extensions path. Flashed ADT now lp-sip0=0@13424. 9ab rollback needs CDHash 147baa40391b3ca0b96ceac30a1a7ec67b92be52 added to trustcache (current 7035b only has cfa6cee8, 7035 has 7154334a). -> next: Lead: P0 gpu-bundle-system=0; if still o0, either lp-sip0=2 (keep union) or 9ab+CDHash. Deliver final.
- #14 [t5-scout/scout|artifact] Report written: artifacts/t5-scout-report.md (+ t5-golden-9ab.py, t5-checks.py, SHA256SUMS.txt). Golden 12-19 V2 recovered & verified: `t5-9ab2d5af/` (run 50053305573, 15,678,112 B, sha 51f33d0e…, CDHash 147baa40…, Rust 1.98.0/SDK 26.2) and `t5-82c2454f/` (run 50482589495, 15,898,112 B, CDHash 9864d72a…). Binary diff 9ab/82c/cb282cfd/7035cd1: identical marker string (only `NativeAdrenoMetal.publish`, no V2.publish), identical Info.plist/arm64e ad-hoc signing/dylibs; differences only SDK 26.2→26.5, Rust 1.98→1.100, size, 7035cd1 __DATA BSS +0x74000. E1 arg budget verified: current args 1002 B; drop `data-reset=1 data-fua=1` + `gpu-bundle-system=0` = 998 B ≤1000 (recommended; keeps bluetooth=0); t6 swap bluetooth=0 = 1010 B (≤1023) also valid; append only = 1022 B borderline. 19-file golden addon = V1 5 + V1 marker + Shader 5 + LaunchAgent 1 + LaunchDaemons 2 + V2 4 + V2 marker = 19; old trustcache holds only cb282cfd CDHash bcb527c1 (1×), so make_clean_addon_v2.py cleanly swaps in 9ab 147baa40 / 82c 9864d72a. -> next: Deliver final summary to lead; E1 (gpu-bundle-system=0, drop mode 998 B) remains the single P0 hardware test.
- #15 [t2-probe/probe|artifact] (D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t2-probe-report.md) Report written: artifacts/t2-probe-report.md (NativeMetal diff + golden artifacts + IOGPU trust + ranked E1–E6). Saved golden V2s: t2-9ab/{9ab2d5af(15,678,112 B, CDHash 147baa40…, sha 51f33d0e…), 82c2454f(CDHash 9864d72a…), 82c-pr81(CDHash bde14ffc…)}; original 9ab artifact expires today 20:35 CST but copies are local. Key new evidence: (a) cb282cfd was real-uke verified in Allenwdk/NativeMetal PR #2 (macOS 27.3 16K, Geekbench Metal 10,561, WindowServer idle 2.9% CPU) → not an inherent NativeMetal regression; 9ab/marker/factory macOS logic identical; (b) cb282cfd vs 7035cd1 diverged 35/12 commits, 38 files; (c) clean kernel lacks upstream macos-gpu-bundles-sandbox-map.patch (gpu-bundle-mmap=0) — upstream keeps default 0 + sandbox-map for WebKit.GPU/replayd; PR #387 is a separate union-only authenticated-open hardening; (d) trustcache: clean payload tc 451,264 B has no V2 hash; old 451,556 B has bcb527c1…; 7035b has cfa6cee8…; make_clean_addon_v2 --bundle-dir artifacts/t2-9ab/9ab2d5af --tag 9ab-g0 swaps bcb527c1→147baa40 in-segment sorted. -> next: Lead: run E1 (swap bluetooth=0→gpu-bundle-system=0, ~1011 B ≤1023, or also drop data-fua=1 → 1000 B; flash r16 UEFI + payload-clean-addon-g0 vendor_boot); expect union line gone, …
- Files on disk: SHA256SUMS.txt (816B), t1-scout/, t1-scout-report.md (38738B), t2-9ab/, t2-probe-report.md (31233B), t3-seam-IOGPU-trust-rootcause.md (27401B), t4-invert-report.md (19621B), t5-82c2454f/, t5-9ab2d5af/, t5-checks.py (1577B), t5-golden-9ab.py (6094B), t5-scout-report.md (24809B), t6-spine-report.md (34431B)

### Objective Echoes (Lens × Observation)
- #1 [t4-invert/invert|echo] Starting falsifier pass: testing whether the consensus "o0 = plugin load failure" is actually causal vs a secondary symptom; first reading local logs/crash evidence and NativeLegacyDisplay/AMFI paths. -> next: Inventory local repo logs/docs and locate crash-report sources + WindowServer argument/AMFI messages.
- #2 [t2-probe/probe|echo] Started probe: comparing NativeMetal 9ab2d5af/cb282cfd/7035cd1 macOS paths and tracing o0/a5.0/addon-log conditions in local repos + upstream GitHub. -> next: Map local repos/remotes and locate NativeMetal, core patch, and 12-19 bringup artifacts.
- #3 [t6-spine/spine|echo] t6-spine start: locate clean 12-30 kernel source + 13:51/7035b boot log; trace `UKE GPU3` heartbeat format and addon-install printk gating (a5.0, o0, n*) to explain missing addon log lines. -> next: Inspect logs dir + gh-repos + kernel source for UKE GPU3 and GPU addon strings.
- #4 [t1-scout/scout|echo] Local repos mapped: gh-repos/{UniXNU-core(macos),UniXNU-uke-macOS(main),uefi-uke,zz324-full}; NativeMetal cb282cfd source in artifacts/nativemetal-src. 12-19 doc confirms publish marker was the sole prior root cause (9ab2d5af/19-file addon). Next: upstream commit/PR issue archaeology via gh API and diff 9ab2d5af..7035cd1. -> next: Query gh api for NativeMetal/UniXNU/UniXNU-uke-macOS/Allenwdk commits, PRs, issues since 12-19; fetch commit history and diffs for 9ab2d5af, cb282cfd, 7035cd1.
- #5 [t3-seam/seam|echo] (gh-repos/UniXNU-uke-macOS/package/GpuPowerProbe.cpp:1314-1337; gh-repos/UniXNU-uke-macOS/patches/exp-16k/uke-enable-16k-pg.patch:104-115; gh-repos/UniXNU-core/docs/devices/sheng.m…) Decoded heartbeat from GpuPowerProbe.cpp:1315-1337: `M a<addon stage>.<status>/<addon2 stage>.<status> k<kext> s<publish stage>/<status> r<registered> o<opens>/<busy>/<closes> n<name reads> d<seen><alive>:<pid>/<procs>`. So a5.0 = GPUBundles overlay mounted + Info.plist visible, NOT addon install success; k0 = no IOGPUFamily kext loaded; s5/0 = publish stage 5; o0 = zero accelerator opens; n = MetalPluginName property reads. Also: board series (patches/xnu/series:278 -> exp-16k/uke-enable-16k-pg.patch) defaults gpu-bundle-system=1 unconditionally; clean 12-30 kernel has that, so 12:55/13:38 DID run the union+cover (prints at 40.009/37.274) and still o0. Sheng docs (core docs/devices/sheng.md:552,1056) record that gpu-bundle-system=1 union makes IOGPU's trusted-bundle check refuse the plugin -> WindowServer aborts in WSSystemCanCompositeWithMetal (run64). -> next: Verify 13:51 silent-addon cause (cache skip vs invalid blob/log loss) and IOGPU trust condition details from sheng docs / upstream; test whether /Library/GPUBundles or union can e…
- #6 [t6-spine/spine|echo] t6-spine: 7035b missing addon/GPU-bringup lines = UkeLastLog 16KiB snapshot blind window, NOT skipped stage: `a5.0` (GpuPowerProbe.cpp:1334 `M a<addon_stage>.<status>/<addon2_stage>...`) proves native_owner_macos_gpu_addon ran (only place stage=5); ukelog-135158 seq1 ends 38.029 (App cryptex), seq2 16KiB tail starts 38.458 (battery burst) and load_init 38.599 has zero addon lines in raw msgbuf slice -> prints at 38.03..38.46 evicted (same for `GPU m9` bringup ~45.67 between seq4 end 44.19 / seq5 start 45.855). Addon files only 3 lines, so `a5.0` is authoritative. ALSO: clean 12-30 kernel defaults `gpu-bundle-system=1` (uke-enable-16k-pg.patch `system_view = 1`; 1255 prints `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`) and core docs/devices/sheng.md:552,1056 record that union-over-Extensions makes IOGPU's trusted-bundle check refuse the plugin -> WindowServer aborts in WSSystemCanCompositeWithMetal (run64); it stays off on sheng. -> next: check commit history for default-1 introduction + test whether `gpu-bundle-system=0` bootarg is the minimal fix (it is parsed: PE_parse_boot_argn overrides default). -> next: Query device/core commit history around 12-19..12-30 for uke-enable-16k-pg/publish marker; verify 12-19 kernel behavior; rank default-0 experiment.
- #8 [t4-invert/invert|echo] Falsifier findings: (1) S-row `WindowF0` in BOTH 12:55 and 13:51 logs = WindowServer tried IOServiceOpen on our accelerator with a FOREIGN type (F = not plugin type 0x4147; P = plugin), MACF 0; o0/busy0/K0 means the V2 plugin never reached the driver; n increments exactly once per WS launch (n1@49.25,n2@77.7,n3@108.2,n4@138.6 vs WS starts 46.0/75.98/106.7/137.6) => WindowServer reads MetalPluginName then falls back to stock/foreign open; plugin never loaded/ran. In-plugin publish-marker check is therefore NOT the current failure point. (2) `k0` on macOS = IOGraphicsFamily load=0 (GpuPowerProbe.cpp:1277), s5/0 r1 = accelerator service published OK. (3) gpu-bundle-system already active in built kernel: 12:55 & 13:38 logs print `GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0` though no arg exists in unixnu.toml/payload/args; union+cover ran and still o0 — adding the arg to args is a no-op for this kernel. (4) 7035b addon lines lost to 16KiB msgbuf snapshot blind window (seq1 ends 38.029, seq2 starts 38.458; kernel sha 949946a4 identical in all three rounds); a5.0 only set in native_owner_macos_gpu_addon, so install ran. (5) `display object not attached` is the async IODisplay attach thread (NativeLegacyDisplay.cpp:4242-4257); no "not published" msg, so IOMFB published; not proven causal. -> next: Write evidence report + ranked experiments; seek confirmation of trust/bundle visibility hypothesis (rootless vs union vs IOGPU search path) and WS crash report.

### Tentacle Summaries
- **t1-scout** [scout, deepseek-account/deepseek-flash] (exit 0)
已写入完整报告（含逐条证据/行号/链接）：[t1-scout-report.md](<D:/mipad/.pi-board/fields/uke-macos-gpu-loader--field-1798696567048/artifacts/t1-scout-report.md>)。以下为给 lead 的结论摘要（只读调查，未改仓库/未刷机；E1 待实机）。

## 核心结论（与 t3-seam / t6-spine 独立收敛）

**根因链 [已验证 + 强证据]：**
1. 12-19 黄金成功时（`9ab2d5af` + 19 文件 addon）`gpu-bundle-system` 默认是 0，内核把 `GPUBundles/` 文件写到 Data `/Library/GPUBundles`，经 `com.apple.rootless=KernelExtensionManagement` + `SF_RESTRICTED` 保护，`gpu_bundle_find_trusted` 直接找到并接受 → `o>0`、WindowServer 稳定。
2. **12-28 commit `82ad1ae6fd`**（uke 仓库 `xnu(16k): wire native 16K…`）把 `patches/exp-16k/uke-enable-16k-pg.patch` 改成 `uint32_t system_view = 1;`（default 1）。12-19 的 `d95ee12c4b` 版仅 2082 B、无 `gpu-bundle-system`/`system_view`，所以 12-19 不受影响。
3. default 1 后：`/Library/GPUBundles` 被空目录盖住，`/Library/GPUBundles → /System/Library/Extensions` bindfs union 挂载（`owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`，见 `clean-boot-1255.log` L456、`ukelog-133826.bin` 37.274 s）。IOGPU 在 `/System/Library/Extensions` 找到 union 视图里的 bundle，但 `rootless_check_trusted_class` 走 `Sandbox.kext::_match_rootless → vfs_devvp(mp)`：bindfs `mp->mnt_devvp == NULLVP` → **NODEV(-1) → UNTRUSTED**，到不了 xattr 检查 → IOGPU 不加载 V2 bundle → `o0/0/0`、`K0` → WindowServer 无 Metal 设备，在 `WSSystemCanCompositeWithMetal` abort，~31 s 后 `AMFI: Denying core dump`（结果，不是原因）。
4. **uke 内核缺少上游 11-28 已合入的修复**：`UniXNU/UniXNU@main` 的 26C5035r `gpubundle-system-extensions-view.patch` 现为 **8493 B / 190 行 / 4 文件**（`kern_exec.c`, `bindfs.h`, `bind_vfsops.c`, `kpi_vfs.c`），含 `BINDM_INHERIT_DEVVP (0x40000000)`、`bindfs_boot_lower_devvp`、`native_bindfs_boot_mount==2`、M4.9 的 `mac_mount_label_associate` 修正，来自 commits `3bdecea908` / `2e257d4c53` / `60f73051ca` / `dee112037b`（#785/#786）。而 uke profile（`TongHuaQWQ/UniXNU@macos`，clean 内核 pin `daafee3`）里的副本仍是 **2878 B / 49 行 / 1 文件**，路径历史只有 `f269e1c486`（11-11）；clean 12-30 内核二进制里 `bindfs_boot_lower_devvp`、`native_gpubundle_system_bind`、`BINDM_INHERIT_DEVVP` 均 **0 次**。uke profile 只存在于该 fork，`UniXNU/UniXNU@main` 的 `profiles/os` 只有 `macos-27.3-26C5035r`。
5. **它山之石**：sheng 在 11-28 修好后，11-29 PR #159（`236cf4c302`）把 `gpu-bundle-system=1` 放进 `PE_builtin_boot_args`（保留 `=0` 覆盖），当前 `UniXNU/UniXNU-sheng` `BootWatchdogPolicy.c` 也带 `gpu-bundle-system=1`。`docs/devices/sheng.md` 的 “It stays off / trusted-bundle check refuses” 是 11-11 首轮记录，已过时；对照 sheng run64 与 uke 的 `o0/K0/WS ~31 s` 完全同构。**即：uke 12-28 打开了 `=1`，却没跟 11-28 的 bindfs 修复。**

## Q1/Q2 补充要点

- **上游相关 PR/issue**：`UniXNU/UniXNU` PR **#387**（open，未合入，12-18/20）：M4.8 后 union 视图文件会落入 `macos-owner-root-authenticated-open` 回退被当已校验根卷文件；修法是只接受自带 `mnt_devvp` 的挂载 → 做 M4.8 移植时要一并评审。`Allenwdk/UniXNU-uke` PR **#12**（`MetalPluginClassName=NativeAdrenoMetalDevice`）已被 clean 内核满足（`GpuPowerProbe.cpp:1302` 固定该值，7035b Info.plist `NSPrincipalClass` 匹配），排除。`UniXNU/NativeMetal` PR **#102**（closed unmerged）只有 Mesa 稀疏化 patch 被 uke `18024cde38` 采用；其 NativeMetal 侧三项（`air_cache` fsync 降级、`ir3_pipeline` 单 pass、`kIOReturnBusy` 退避重试）**不在 7035cd1**（已核验 0 次出现），属 o>0 后的稳定性候选，不是 o0 原因。
- **NativeMetal 版本关系**：`9ab2d5af` = `UniXNU/NativeMetal` main@12-16（PR #75）；`cb282cfd` 父 `211c5f87`；`7035cd1` 父 `5b7c5af`（v2 specialization，12-28 05:01Z）→ **7035cd1 = cb282cfd + 5b7c5af + rebase 到 19d7e70**，不是同一 tree。`9ab → 7035` 共 76 commits/54 files（`NativeAdrenoMetalV2.mm` +12480/-1704 等），但 `nm_check_publish_marker`（三版同逻辑，均查 `.../GPUBundles/NativeAdrenoMetal.publish` + `NATIVE_ADRENO_METAL_FORCE_PUBLISH` 兜底）、Info.plist/`NSPrincipalClass`、`IOGPUMetalDevice` 要求均未变。**单独回滚 9ab 不修 default-1 的 o0**（信任拒绝在加载前，9ab 也过不了 union 的 rootless devvp 检查）；E2 必须与 `gpu-bundle-system=0` 一起做。
- **现成 artifact（已在 field artifacts）**：`t5-9ab2d5af/`（= `t2-9ab/9ab2d5af`）CDHash `147baa40…`、rust 1.98.0、sha256 `51f33d0e…`，来源 run 50053305573（`nativemetal-ci-9ab2d5af`，**今天 20:35:34 CST 到期**）；`t5-82c2454f/` CDHash `9864d72a…`，来源 run 50482589495（`nativemetal-ci-82c2454f`，expires 2027-01-02 19:40 CST）；run 50505742030 的 `82c-pr81` 是 PR#81 head 产物（CDHash `bde14ffc…`），勿与精确 82c2454f 混用。12-19 文档写 9ab2d5af；但 12-19 23:19 CST uke commit `669407cc54` 写 “A732 patch for NativeMetal@82c2454f” → 回滚先 9ab，再 82c。

## Q3/Q4/Q5 要点

- **IOGPU 信任条件**：`+[IOGPUMetalDevice registerAcceleratorService:]` 依次找 `/Library/GPUBundles`、`/System/Library/Extensions` 的 `<MetalPluginName>.bundle`，要求 `rootless_check_trusted_class(bundle,"KernelExtensionManagement")` 通过（SIP off / authenticated root / rootless 仅允许该类写）。运行时验证：union 行是否消失、`GPUBundles stage 5, status 0, protected 36 (0)`、`o>0`、`UKE GPU4: K` 非 0（`6800 6801 6802 6810 6803`，无 `68f1/68f2/68f3`）、`UKE GPU7: R`/`UKE GPU8: T`、`S` 行由 `WindowF0` 变为出现 `WindowP…`。`kmutil` 被 AppleImage4 挡；Data 在 SHNGDATA 内 APFS overlay，host/recovery 无法 `ls -le@`。
- **心跳字段**（`GpuPowerProbe.cpp:1314-1337`）：`a` = `native_gpu_addon_stage`（仅 `native_owner_macos_gpu_addon` 置 1/5，`a5.0` = 安装+Info.plist 探测成功，**不证明 IOGPU 接受**）；`a` 第二段 `0.ffffffff` = 旧 addon2 字段；**`k0` = IOGraphicsFamily 加载返回 kOSReturnSuccess（不是“没加载 IOGPUFamily”）**；`s5/0 r1` = 内核侧 publish 成功且已注册；`o` = AGXDeviceUserClient opens/busy/closes；`n` = `MetalPluginName` 读取次数（每次 WindowServer 新实例启动 +1：12:55 n1@52.06→n2@80.67；union 轮 n1→n2→n3 对应 WS 每 ~30 s 重启）；`d00` 在 macOS 是预期的（addon 的 LaunchDaemons 不挂）。
- **`NativeLegacyDisplay: display object not attached (kext 0)` 是既有噪音，不是原因**：`NativeLegacyDisplay.cpp:4242-4257` 先加载 IOGraphicsFamily（返回 0 = 成功，即 `kext 0`），再 `allocClassWithName("IODisplay")`，该抽象类按名分配返回 null → `attached=false`；发生在 35.8 s，早于 WS 启动（47–49 s），旧轮也有；外部 `verssionhack/UniXNU-liuqin` 反汇编同结论。WS 崩溃是“插件/设备未创建”，`AMFI: Denying core dump` 是结果。
- **7035b 无 addon 日志却 `a5.0`**：`native_gpu_addon_stage` 仅在 `macos-gpu-bundles.patch:151/156` 赋值；`a5.0` 证明 `native_owner_macos_gpu_addon` 执行且探测成功。`ukelog-135158.bin`/`ukelog-latest.bin` 中 `owner Data: GPU`/`UKE GPU addon` 0 次，而 13:38 的 `ukelog-133826.bin` 在 offset ~30,227 有完整三行（37.274 s）；13:51 解码日志 35.72 s 起、38.029 App cryptex → 38.599 load_init，16 KiB 记录窗口把 ~38.0–38.5 的安装/union 行截掉（t6-spine 已做原始字节取证），不是跳过。

## Q6 优先级实验（目标：`o>0` + WS 稳定）

| 优先级 | 实验 | 修改点 | 验证指标 |
|---|---|---|---|
| **P0 / E1**（零内核重建） | **`gpu-bundle-system=0`** | payload `/EFI/UniXNU/unixnu.toml` 的 `args`（现 1002 B，DarwinBoot `CommandLine[1024]` 上限 1023）：去掉 ` bluetooth=0`（默认关）再加 ` gpu-bundle-system=0` → 1010 B（或删 `data-reset=1 data-fua=1` → 1000 B）；改 TOML 后 `tools/make_vendor_boot.py` 重打包，单刷 `vendor_boot_a`（复用 `tools/flash-clean-addon-v2-7035b.ps1` 流程；t6-spine 报告 §E1 有可直接跑脚本）。**不要只 append**（1022 B 只剩 1 B 余量）。 | `owner Data: GPU bundles over` 行消失；`GPUBundles stage 5, status 0, protected 36 (0)` 仍在；`o>0`；`K` 非 0 且现 `6802/6803/681x`；`R/T` 行；`S` 行 `WindowP…`；WS >2 分钟无 `AMFI: Denying core dump`，handOff 到桌面。 |
| **P1 / E2**（回滚对照，~5 min） | **9ab2d5af（或 82c2454f）+ 保持 `=0`** | 用 field artifacts 现成 bundle 替换 V2；保留两个 `.publish`（2 B）；用 `tools/make_clean_addon_v2.py` 的 cdhash + trustcache 严格升序重排逻辑重签/换 CDHash；`--tag 9ab`。**不要单独回滚 V2 而保留 default 1**。 | 若 E1 仍 o0 而 E2(+`=0`) `o>0` → V2/trustcache 侧；若都 o0 → 查 `/Library/GPUBundles` xattr/保护/直连；若 E1 已 `o>0`，E2 用于评估 WS 稳定性与 9ab vs 7035 回归。 |
| **P2 / E3**（长期正确修法，内核重建） | **移植上游 M4.8/M4.9 `gpubundle-system-extensions-view.patch` 到 uke profile，保留 `=1`** | 用 `UniXNU/UniXNU@main` 26C5035r 版（8493 B，4 文件：`kern_exec.c`/`bindfs.h`/`bind_vfsops.c`/`kpi_vfs.c`，含 `BINDM_INHERIT_DEVVP`/`bindfs_boot_lower_devvp`/`mac_mount_label_associate`）替换 fork uke profile 旧版；同步修 `uke-enable-16k-pg.patch` 的 kern_exec hunk（helper 名/`scratch+0x400/0x440/0x540` 偏移/`native_gpubundle_system_bind`，或仿 sheng 把默认值放进 `PE_builtin_boot_args`）；评审 PR #387 的 authenticated-open 回退修正。 | union 行恢复 `0, 0` + `o>0` + WS 稳定；额外验 WebKit GPU/replayd 能拿 Metal（`=0` 模式可能桌面亮但 WebKit GPU 拿不到 Metal，属已知限制）。 |
| **P2 / E4** | 诊断/稳定性 | 若 E1 `o>0` 但画面不稳：比较 9ab2d5af vs 7035cd1（76 commits，重点 `5b7c5af`、`ca-triple-buffer` 默认、#140/#137）；可把 PR #102 的 NativeMetal 侧三项作为候选（需手工 cherry-pick `8900afb/830f673/0ffa92e`，PR 已 closed unmerged）。可选内核调试：在 `native_owner_macos_gpu_addon` 后 `vnode_getxattr` 打印 bundle 的 rootless 值；用户态可用 `gpu_bundle_find_trusted` dlsym 探针（参考 `yzddmr6/onepluspad-2pro-macos` `userland/metal-probe/main.m`）。 | 仅用于机制确认，不改变 E1/E3 优先级。 |

**不推荐**：`amfi_get_out_of_my_way=1`（违反 AGENTS.md 硬规则且不能过 IOGPU 信任检查）、改 `MetalPluginClassName`（clean 内核与 V2 Info.plist 已一致为 `NativeAdrenoMetalDevice`）。t4-invert 提的 `lp-sip0=2` 可作诊断旁路但会触碰安全策略且公共 board.toml 禁止非零 `lp-sip0`，优先 E1/E3。

**关键链接**：uke 12-28 回归 commit [82ad1ae6fd](https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/82ad1ae6fd0e80d343cfa208631693e43596c00e)；上游修复 [3bdecea908](https://github.com/UniXNU/UniXNU/commit/3bdecea908ae382969a3164504c0b984dbe139c1)、[dee112037b](https://github.com/UniXNU/UniXNU/commit/dee112037b)、PR [#387](https://github.com/UniXNU/UniXNU/pull/387)；上游 26C5035r patch [链接](https://github.com/UniXNU/UniXNU/blob/main/profiles/os/macos-27.3-26C5035r/patches/xnu-12377/gpubundle-system-extensions-view.patch)；sheng 默认 1 的 PR [#159](https://github.com/UniXNU/UniXNU-sheng/pull/159)；9ab artifact run [50053305573](https://github.com/TongHuaQWQ/UniXNU-uke-macOS/actions/runs/50053305573)。
- **t2-probe** [probe, deepseek-account/deepseek-flash] (exit 0)
已将完整报告写入 [t2-probe-report.md](D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t2-probe-report.md)，并把黄金 V2 产物下载到本 field artifacts（未改工程文件、未刷机）。以下为结论与可执行命令。

## 结论速览（与 t3/t6 收敛，并补充 NativeMetal 侧证据）

**根因链**：12-19 成功时内核默认 `gpu-bundle-system=0`（`d95ee12c` 的 `uke-enable-16k-pg.patch` 无 gpu-bundle 段）→ 插件直写 `/Library/GPUBundles` + rootless(`KernelExtensionManagement`+`SF_RESTRICTED`) → IOGPU 接受 → o>0。12-28 板仓 commit `82ad1ae6fd` 把默认改成 `system_view=1`（union 到 `/System/Library/Extensions` 并覆盖 `/Library/GPUBundles`）；而 clean 内核钉的 `TongHuaQWQ/UniXNU@macos` 仍是 **12-06 `daafee36` 的 49 行旧 union 补丁，缺上游 11-28 M4.8/M4.9 bindfs devvp 继承修复**（本地 core 全仓无 `BINDM_INHERIT_DEVVP`/`native_gpubundle_system_bind`）。旧 core 的 union mount rootless 标记为 0 → IOGPU trusted-bundle check 拒绝插件 → **o0/K0** → WindowServer 无 Metal 设备、abort 于 `WSSystemCanCompositeWithMetal`（`sheng.md:552,1056` 的 run64 同款记录）→ AMFI 拒绝 core dump → 每 ~30.8 s 循环。**所以 `gpu-bundle-system=1` 是故障条件而非修复；clean 内核已经默认 1。** 所有失败轮日志均有 `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`（`logs/clean-boot-1255.log:456`），且**从未跑过 `gpu-bundle-system=0`**。

## Q1 上游 issue/PR/commit

- **板仓回归**：`TongHuaQWQ/UniXNU-uke-macOS@82ad1ae6fd`（12-28）把 `system_view` 默认 0→1；`4bf06cc333`、`zz324-full a5d2a8e` 保留。12-19 黄金状态 `d95ee12c` 无该改动。
- **上游 union 修复**（uke core 未含）：`UniXNU/UniXNU@main` `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/gpubundle-system-extensions-view.patch` 8493 B / 4 文件，来自 `3bdecea9`/`2e257d4c`/`60f73051`/`dee11203`（M4.8/M4.9，11-28）：`BINDM_INHERIT_DEVVP`+`bindfs_boot_lower_devvp`+`mac_mount_label_associate`。
- **上游真正替代方案**：`macos-gpu-bundles-sandbox-map.patch`（commit `f7ea553b`，12-17；uke core 无）：保持 bundle 在 `/Library/GPUBundles`，放行 `com.apple.WebKit.GPU`/`replayd`/`talagentd` 只读 open/readdir + 非共享写 mmap。头注释明确：“showing the bundle under /System/Library/Extensions fails IOGPU's unsealed-root check”。
- **UniXNU/UniXNU PR #387**（open，12-18）：`gpu-bundle-system=1` union 视图文件被 authenticated-open 回退误当根卷文件；修 `mp->mnt_devvp`；union 关闭时不相关，不是 o0 阻塞点。
- **Allenwdk/UniXNU-uke PR #12**（open，12-07）：macOS 的 `MetalPluginClassName` 必须是 `NativeAdrenoMetalDevice`，否则 WindowServer abort。**已排除**：uke `GpuPowerProbe.cpp:1302` 固定该值；clean 内核字符串 `NativeAdrenoMetalV2Device`=0、`NativeAdrenoMetalDevice`=1。
- 检索未发现针对 uke macOS 27.3 `o0`/WS 循环的独立 issue；最贴近就是 sheng run64 记录与上述 PR。

## Q2 NativeMetal 9ab2d5af → cb282cfd → 7035cd1

- **marker/工厂路径无回归**：9ab2d5af（`.mm:1527-1543`）与 cb282cfd（`.mm:1718-1740`）的 `nm_check_publish_marker()` 逐行相同（`dladdr` 上溯 3 层到 `GPUBundles/NativeAdrenoMetal.publish` + `NATIVE_ADRENO_METAL_FORCE_PUBLISH=1`）；9ab 二进制含 `NativeAdrenoMetal.publish`=1、`GPUBundles`=1、`FORCE_PUBLISH`=1、`IOGPUMetalDevice`=5、`NativeAdrenoMetalDevice`=3、`FD735`=1。`initWithAcceleratorPort:` macOS 路径相同（cb 只把 `keptShells` 包进 `#if TARGET_OS_OSX`）。9ab 已含 A732/FD735（12-17 旧 workflow 叠加 `.github/patches/a732-on-9ab2d5af.patch` 构建）。
- **cb282cfd 不是天生坏版本 [强证据]**：`Allenwdk/NativeMetal PR #2` body 记录 uke 实机 A/B（SM7675/A732、macOS 27.3 16K、r82n）：Geekbench 6 Metal 10,561、WindowServer idle 2.9% CPU、`disp_rej rej=0`、`ubwc_diag errs=0`。测试内核应早于 12-28 default-1（推断）。
- **谱系**：9ab→cb282cfd 差 53 commits/49 files（`.mm` +5616/−943）；cb282cfd（Allenwdk/NativeMetal PR#2，12-27）与 7035cd1（TongHuaQWQ/NativeMetal `pr/adreno-732-support`，基于 `19d7e705` 的 A732 11 连提交，12-28）**已分叉**：ahead 35/behind 12/38 files。cb282cfd 与 7035cd1 各有一个不同 base 的 A732 specialization，不建议把 7035 当 cb282cfd 的直接替代。
- **黄金 V2 已可取**（本 field artifacts，已复算 CDHash）：
  - `artifacts/t2-9ab/9ab2d5af/`（run 50053305573，12-17）：15,678,112 B，CDHash `147baa40391b3ca0b96ceac30a1a7ec67b92be52`，sha256 `51f33d0e…`。原 artifact 今日 20:35 CST 过期，**本地副本已保存**（t5 也存了一份）。
  - `artifacts/t2-9ab/82c2454f/`（run 50482589495，12-19 11:36）：15,898,112 B，CDHash `9864d72a…`；`82c-pr81/`（run 50505742030，12-19 15:35，PR#81）：15,949,024 B，`bde14ffc…`；两者 2027-01-02 过期。
  - 旧 addon 内 V2 = cb282cfd 的另一构建：16,197,056 B，CDHash `bcb527c1b45a5f9a31745023f369f315403936d7`（sha `f88c8f46…`）；`nmv2-7035` `7154334a…`；`nmv2-7035b` `cfa6cee8…`。

## Q3 IOGPU 加载与信任条件 / 运行时验证

- IOGPU `registerAcceleratorService:` 读 `MetalPluginName`/`MetalPluginClassName`，按 `/Library/GPUBundles` → `/System/Library/Extensions` 找 `<MetalPluginName>.bundle`；`gpu_bundle_find_trusted` 做 `rootless_check_trusted_class(bundle,"KernelExtensionManagement")`。SIP on 时 Data 卷文件需 xattr `com.apple.rootless=KernelExtensionManagement` + `SF_RESTRICTED`；`protected 36 (0)` 证明 12:55/13:38 设置成功。
- 验证 bundle 被接受：**首选心跳 `o>0` 且 `K` 非 0**；E1 后应看到 `GPU bundles over…` 行消失、`GPU shader cache … step 4, 0` 仍在、`protected 36 (0)` 仍在。若有 macOS shell：`ls -lO /Library/GPUBundles/NativeAdrenoMetal.bundle` 见 `restricted`、`xattr -p com.apple.rootless …` 为 `KernelExtensionManagement`、`ls /Library/GPUBundles` 见 publish/bundle（不再被空目录覆盖）。`kmutil` 不可用（1255 日志 AppleImage4 entitlement 拒绝）。
- **clean 内核未含 sandbox-map**（二进制 `gpu-bundle-mmap`=0）→ E1 后 WindowServer 应可点亮桌面，但 WebKit.GPU/replayd 仍可能被 `file-map-executable` 拒绝，需后续回移 sandbox-map（E4），不是点亮桌面的前置。

## Q4 o0/n 与崩溃原因

- `o`=`type 0x4147` 插件打开成功数；`n`=`MetalPluginName` 属性读次数（每次 WS 启动 +1：7035b n1@49.25→n2@77.71→n3@108.23…；WS corpse 75.79/106.63/137.31/168.29，~30.8 s）；`K0`=插件代码从未执行；`S WindowF0`=WindowServer foreign type open 被按设计拒绝；`k0`=IOGraphicsFamily kext load 成功（不是 IOGPU）；`s5/0 r1`=accelerator 已发布注册。
- **是插件加载失败（从未开始），不是 display 未附加**：`NativeLegacyDisplay: display object not attached (kext 0)` 是 `NativeLegacyDisplay.cpp:4242-4257` 的异步 `IODisplay` 探测告警，35.8 s 发生、早于 WS 启动，文本控制台/DPU scanout 正常，12-19 同样存在。AMFI “Denying core dump” 是结果；当前无 SSH/`kmutil`，拿不到 `.ips`，最小判据是 `o/K` + union 行。

## Q5 7035b 无 addon 日志却 a5.0

- `a`=`native_gpu_addon_stage`，5 只能由 `native_owner_macos_gpu_addon()` 在 `/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist` 探测成功后写入（`macos-gpu-bundles.patch:150-157`；`GpuPowerProbe.cpp:1314-1337`）。7035b 的 `M a5.0` 证明安装/probe 跑了；缺的三行是 `UkeLastLog` 只存 msg buffer 尾部 16,352 B 的快照盲区（t6 已用 `ukelog-135158.bin` 原始字节证明：seq1 止 38.029、seq2 起 38.458，安装窗口 38.03–38.46 被挤出）。**不是安装被跳过。**

## Q6 优先级实验（命令可直接执行）

**E1（P0，先做，不重编）**：在 `payload-clean-addon-7035b.img` 的 `/EFI/UniXNU/unixnu.toml` 把 ` bluetooth=0` 换成 ` gpu-bundle-system=0`（1002→1011 B ≤1023；更稳同时删 ` data-fua=1` → 1000 B），重打包刷机：
```powershell
# 用 pyfatfs 读 /EFI/UniXNU/unixnu.toml，替换 args 中 ' bluetooth=0'→' gpu-bundle-system=0'，remove+writebytes 回 payload-clean-addon-g0.img
python tools\make_vendor_boot.py D:\uke-dump\stock\vendor_boot_a.img build\images-clean\payload-clean-addon-g0.img build\images-clean\vendor_boot-clean-addon-g0.img
# 按 tools/flash-clean-addon-v2-7035b.ps1：boot_a=r16 UEFI(b22ebef9…)、vendor_boot_a=新 g0、recovery_a=stock、misc 清、set_active a、reboot
```
判据：union 行消失；`M a5.0 … o>0`、`K` 非 0；≥60 s 无 WS corpse 循环；桌面出现。（报告中含完整 Python 片段。）

**E2（P1，E1 后 o 仍 0）**：换 9ab2d5af 黄金 V2：
```powershell
python tools\make_clean_addon_v2.py --bundle-dir .pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t2-9ab\9ab2d5af --tag 9ab-g0
```
脚本自动把 tc 中 `bcb527c1…` 换成 `147baa40…` 并在 segment 内严格升序排序/ValidTrustCaches 校验；再给该 payload 加 `gpu-bundle-system=0`、`make_vendor_boot.py`、刷机。若 bundle `codesign --verify --strict` 失败，先完整重签再跑（CDHash 以重签后为准）。**E2b**：用 `…\82c2454f` 或 `…\82c-pr81` 做二分（12-19 中午/晚间构建，均带原 artifact）。

**E3（P2，持久修复）**：revert 板仓 `82ad1ae6` 的 default-1 hunk（回到上游 `system_view = 0; if(... && ==1)`），或在 `board.toml` `[payload].kernel_args` 固化 `gpu-bundle-system=0`。**不要用 1。**

**E4（P2，桌面点亮后）**：回移上游 `macos-gpu-bundles-sandbox-map.patch`（f7ea553b）进 uke core series，使 WebKit.GPU/replayd/talagentd 可从 `/Library/GPUBundles` 只读/mmap；验证 `Sandbox: com.apple.WebKit.GPU deny file-map-executable` 消失、Safari 渲染。

**E5（P3）**：19 文件 addon = 30 文件旧 addon 去索引 12、13、21–29（2 个 LaunchDaemons + BT/absentd/User Template 7 项）；无证据表明影响 o，仅备用。**E6（P3）**：若坚持 union，回移 M4.8/M4.9 bindfs devvp/mount-label 修复（或升级 core pin），并 cherry-pick PR #387；成本最高，不推荐第一步。

**trustcache 事实备查**：clean payload tc 451,264 B 无任何 V2 CDHash；old payload tc 451,556 B 含 `bcb527c1…`；7035b payload tc 含 `cfa6cee8…`；旧 addon 30 文件含两个 publish marker（V1/V2），publish marker 缺失问题不复现。
- **t3-seam** [seam, deepseek-account/deepseek-flash] (exit 0)
## 结论（t3-seam / IOGPU 信任接缝）

**根因链已由「代码 + 内核二进制 + 提交历史 + 外部实机记录」四重证据钉死，尚未实机验证）：**

1. **12-19 成功时** `gpu-bundle-system` 默认关：插件由 `macos-gpu-bundles.patch` 直写 Data 卷 `/Library/GPUBundles`，设 `com.apple.rootless=KernelExtensionManagement` + `SF_RESTRICTED` → rootless 校验通过 → `o>0` → 桌面点亮。
2. **12-28 回归**：板仓 commit [`82ad1ae6fd`](https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/82ad1ae6fd0e80d343cfa208631693e43596c00e) 在 [uke-enable-16k-pg.patch](D:\mipad\gh-repos\UniXNU-uke-macOS\patches\exp-16k\uke-enable-16k-pg.patch#L101-L115) 中加入 **`gpu-bundle-system=1` 默认开**（`system_view=1`，无条件 parse）。12-19 创建该文件的 `d95ee12c` 没有这段；之后所有 16K 内核（含 clean 12-30、10:50 旧内核）都走 union。
3. **core 固定分支缺修复**：uke CI 固定 `TongHuaQWQ/UniXNU@macos`（`daafee36c6`，12-06），其 [gpubundle-system-extensions-view.patch](D:\mipad\gh-repos\UniXNU-core\profiles\os\macos-27.3-uke\patches\xnu-12377\gpubundle-system-extensions-view.patch) 是 49 行旧版；上游 `UniXNU/UniXNU@main` 已是 8.6 KB 修复版（11-28 四连：[`3bdecea908`](https://github.com/UniXNU/UniXNU/commit/3bdecea908ae382969a3164504c0b984dbe139c1)、[`2e257d4c53`](https://github.com/UniXNU/UniXNU/commit/2e257d4c530ea8c1dcede2fdc6f2a96ad1a5ca90)、[`60f73051ca`](https://github.com/UniXNU/UniXNU/commit/60f73051caf28c05c8833412d10a07d5dab2943e)、[`dee112037b`](https://github.com/UniXNU/UniXNU/commit/dee112037be93f52a524603aa784991faa851067)）。旧版 union bindfs mount 无 `mnt_devvp`、`mount_label_associate` 传 lower mount → `vfs_mntlabel(mp)->rootless_protection=0` → **UNTRUSTED**（即使文件 xattr 全对、`protected 36 (0)`）。
4. **结果**：IOGPU 的 `gpu_bundle_find_trusted` 拒绝加载插件 → 插件 `initWithAcceleratorPort:` 从未执行（`o0`、`K0`）→ WindowServer 只能以 foreign 类型打开 accelerator（`WindowF0`，t4-invert）→ ~30 s 后 `WSSystemCanCompositeWithMetal` abort（AMFI: Denying core dump）。
5. **二进制实证**：clean 内核 146,833,408 B（sha 首 12 `949946a42a65`，四个 clean 镜像 kernel 完全相同）含 `native_gpu_bundle_system_view`=2、`native_gpu_bundle_protect`=6、`native_bindfs_boot_mount`=2，但 **`bindfs_boot_lower_devvp`=0、`native_gpubundle_system_bind`=0、`BINDM_INHERIT_DEVVP`=0**——确证编译的是旧版 union 代码。

外部同款证据：`UniXNU/UniXNU` 的 [sheng.md:1056/1829](D:\mipad\gh-repos\UniXNU-core\docs\devices\sheng.md#L1056) 记录 `gpu-bundle-system=1` → “IOGPU's trusted-bundle check refuses the plugin, WindowServer aborted in WSSystemCanCompositeWithMetal (run64). It stays off.”；修复后 sheng commit [`236cf4c302`](https://github.com/UniXNU/UniXNU-sheng/commit/236cf4c3027ec966a8aeb649d8f9761416c938f4) 又把 `gpu-bundle-system=1` 放进 `PE_builtin_boot_args`；PR [#387](https://github.com/UniXNU/UniXNU/pull/387) 明确写 Yoga Slim 7x 日常桌面带 `gpu-bundle-system=1`；[reims-vgpu design](https://github.com/steelbrain/reims-vgpu/blob/main/docs/graphics-kext/design.md) 描述同一 gate：Data 卷 bundle 必须带 rootless class+restricted，否则 Metal 拒绝加载、WindowServer 循环崩溃。

## 逐题要点

1. **已知根因/修复**：板仓 `82ad1ae6fd` 默认开 union + core fork 缺 11-28 M4.8/M4.9 bindfs 修复；上游四连 commit 修复后 sheng/Yoga 均默认开；sheng run64 记录过完全相同的失败；PR #387 是加固不是功能修复。本地板仓 issues 无相关记录。
2. **NativeMetal 版本**：在本接缝看不是第一因——`o0/K0` 证明插件代码根本没执行；marker 路径在 union/直写两种布局都存在（`gpuBundlesDir = bundleDir 父目录`，addon 同时含两个 `.publish`）。9ab2d5af 现成 artifact 由 t5-scout 找到（run 50053305573 / 50049386702，`macos27-native-metal-9ab2d5af`，12-31 20:35 CST 过期），留作 E3 对照。
3. **IOGPU 路径/信任**：搜索顺序 `/Library/GPUBundles` → `/System/Library/Extensions`；SIP on 时需 sealed 系统卷或 `KernelExtensionManagement`+restricted；union 还需 Sandbox `_hook_mount_label_associate` 能经 `vfs_devvp(mp)` 拿到被覆盖 rootfs devvp。`protected 36 (0)` 只证明写入/xattr 成功，**不证明 mount 被认作 trusted**。union 开启时 `/Library/GPUBundles` 是空 cover、`/System/Library/Extensions/NativeAdrenoMetal*` 是视图；关闭时相反。
4. **`o0`/`n` 精确含义**（[GpuPowerProbe.cpp:1314-1337](D:\mipad\gh-repos\UniXNU-uke-macOS\package\GpuPowerProbe.cpp#L1314-L1337)）：`a5.0` = addon 视图 stage 5/status 0；`k0` = `OSKextLoadKextWithIdentifier("com.apple.iokit.IOGPUFamily")` 返回 0（成功）；`s5/0 r1` = publish stage 5、accelerator 已注册；`o0/0/0` = 插件类型 open 0 次；`n` = MetalPluginName 读取次数（每轮 WS 启动 +1）；`d00:0/10` = adrenoprobed 从未出现。30 s WS 循环 = 无 Metal device 的 WSSystemCanCompositeWithMetal abort；`NativeLegacyDisplay: display object not attached (kext 0)` 来自 [NativeLegacyDisplay.cpp:4257](D:\mipad\gh-repos\UniXNU-uke-macOS\drivers\GopFramebuffer\NativeLegacyDisplay.cpp#L4257)，各轮均有、早于 WS，判断为既有噪声/次要问题。
5. **7035b 无 addon 日志却 `a5.0`**：t6-spine 已证是 UkeLastLog 16 KiB 快照盲窗（seq1 止于 38.029 App cryptex，seq2 尾部从 38.458 电池 burst 开始）；**union 与 addon 安装都执行了**，不是跳过；`a5.0` 来自 `native_owner_macos_gpu_addon()` 的 probe，与安装成功是两回事。
6. **实验**：见下。

## 优先级实验

**E1（P0，零重编，最可能立刻 o>0）**：payload TOML args 末尾追加 ` gpu-bundle-system=0`（1002→1022 B，DarwinBoot `CommandLine[1024]` 上限 1023，见 `DarwinBoot_r16-uke.c:1093,1132-1138`）→ 覆盖默认 1，跳过 union/cover，复现 12-19 的直写 `/Library/GPUBundles` 路径。
- 已在 TEMP 拷贝验证：TOML 1464→1484 B、TOML 解析通过、args 1022 B、`make_vendor_boot.py` 重打包 100,663,296 B 成功。
- 命令：拷贝 `payload-clean-addon-7035b.img` → pyfatfs 读改 TOML（append ` gpu-bundle-system=0`）→ `python tools\make_vendor_boot.py D:\uke-dump\stock\vendor_boot_a.img payload-sys0.img vendor_boot-sys0.img` → `fastboot flash vendor_boot_a …`（boot_a/recovery/misc 不变）。
- 验收：日志**无** `GPU bundles over`；心跳 `M a5.0/0.ffffffff k0 s5/0 r1 o1/…`（o≥1）且 `K` 行出现 6xxx marker；`AMFI: Denying core dump … (WindowServer)` 消失、WS 不再重启、屏幕进桌面。
- 代价：WebKit GPU/replayd 的 sandbox 仍只允许 `/System/Library/Extensions`，Safari/WebGL 等可能仍无 Metal；WindowServer 应正常。

**E2（P0 持久修复）**：把上游 `gpubundle-system-extensions-view.patch`（8,683 B，`dee112037b`）替换进 core fork 的 `macos-27.3-uke` profile，并重锚 [uke-enable-16k-pg.patch](D:\mipad\gh-repos\UniXNU-uke-macOS\patches\exp-16k\uke-enable-16k-pg.patch#L101-L115) 的默认开 hunk（或还原 gating + args 加 `gpu-bundle-system=1`）；可选加 PR #387 的 authenticated-open 加固；用 `build-kernel-linux.yml`（core 指向改好的 fork/branch）重编，重打 7035b vendor_boot。验收：内核出现 `bindfs_boot_lower_devvp`/`native_gpubundle_system_bind`/`BINDM_INHERIT_DEVVP`；日志 `GPU bundles over …: 0, … covered: 0`；o>0、WS 稳定；WebKit 也可用 Metal。

**E3（P1 隔离）**：若 E1 后仍 o0，换 12-19 黄金 V2 9ab2d5af + 19 文件 addon（保持 `gpu-bundle-system=0`）；再不行去掉 `data-reset=1 data-fua=1` 对照 12-19 日常参数；仍 o0 才进入第二道墙（library validation/mmap MAC）排查，届时再看 `NATIVE_ADRENO_METAL_FORCE_PUBLISH` 与 crash report。

**未决**：E1 未经实机（只读 mandate）；直写路径在 uke 12-30 内核是否必过 rootless 由 12-19 成功 + 机制推断；若 E1 仍 o0，需检查 `protected 36` 与实际 xattr/mount label。

完整报告（含命令、证据行号、链接）：[t3-seam-IOGPU-trust-rootcause.md](D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t3-seam-IOGPU-trust-rootcause.md)。已发 breach pulse #11。
- **t4-invert** [invert, deepseek-account/deepseek-flash] (exit 0)
已完成只读调查，完整证据与命令清单在 [t4-invert-report.md](D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t4-invert-report.md)。核心结论与我的独立验证如下（与 t6/t3 的根因结论一致，并补充了外部实机证据、`lp-sip0=2` 备选和 9ab 回退的 trustcache 缺口）：

## 1. 根因链（已验证）
- **`o0`+`K0`+`n` 递增 = WindowServer 读到 `MetalPluginName` 后，V2 插件从未被加载/执行**；不是 display 未附加，也不是插件内 marker/ABI/CDHash 问题。
  - S 行解码（`GpuPowerProbe.cpp:1359-1371`）：`WindowF0` = WindowServer 以**非插件 type**（F）打开 accelerator、MACF=0；插件 open type 0x4147 记为 `P`，从未出现。
  - `n` 每轮 WS 启动恰好 +1（49.25 n1、77.7 n2、108.2 n3、138.6 n4，对应 WS 启动 46.0/75.98/106.7/137.58）。读者由 `NativeAdrenoAccelerator.cpp:40-50` 的 `getProperty` 拦截记录。
  - `o`/`busy` 均 0、`K0`、无 `UKE GPU7/8`：插件代码一行都没跑到。
  - 12:55（旧 addon cb282cfd，trustcache 有 `7154334a…`）和 13:51（7035cd1，trustcache 有 `cfa6cee8…`）同样 `o0/K0` → **V2 版本不是第一因**。
- **30 s 崩溃循环是“没有 Metal 设备”的已知签名**：外部 reims-vgpu 在 macOS 27.2.1 实测记录——无 Metal 设备时 WindowServer **在启动后 30 s 于 SkyLight `WSSystemCanCompositeWithMetal` abort**，launchd 重启，屏幕黑；其失败序列“bundle written and tagged → accelerator registered → WindowServer reading MetalPluginName → abort every 30 s”与我们的 `a5.0`+`s5/0 r1`+`n` 递增+30 s corpse 完全同构（[reims-vgpu design.md](https://github.com/steelbrain/reims-vgpu/blob/b61e06a023421cbef73e50c880bd8cff18d3d266/docs/graphics-kext/design.md)）。
- `NativeLegacyDisplay: display object not attached (kext 0)` 来自 `NativeLegacyDisplay.cpp:4242-4257` 的异步 `attachDisplayObject` 线程（IOGraphicsFamily 返回 0 成功，但 `IODisplay->attach(self)` 为 false）；所有轮次都有，无 `not published` 行，**与 30 s 周期无关，是红鲱鱼**。
- 上游自己的实机记录 `UniXNU-core/docs/devices/sheng.md:552,1056`：`gpu-bundle-system=1`（插件只经 union 出现在 `/System/Library/Extensions`，`/Library/GPUBundles` 被空目录盖住）使 **IOGPU trusted-bundle check 拒绝插件**，WindowServer 无 Metal 设备、在 `WSSystemCanCompositeWithMetal` abort（run64），"It stays off"。

## 2. 为什么 12-28 之后必败（与 t3/t6 合流）
- `gh-repos/UniXNU-uke-macOS/patches/exp-16k/uke-enable-16k-pg.patch`：12-28 把 `gpu-bundle-system` 由 opt-in 改为**默认 1**（`uint32_t system_view = 1; PE_parse_boot_argn(...); if (stage==5 && system_view==1)`）。
- 实测证明默认 1 生效：12:55/13:38 日志有 `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`，但实际刷入的 `vendor_boot-clean-addon*.img`（解 VNDRBOOT→FAT 重读 `unixnu.toml`）args 不含 `gpu-bundle-system`，原始字节 0 次。
- t3 进一步证明：uke core pin `TongHuaQWQ/UniXNU@daafee36` 缺上游 11-28 的 M4.8/M4.9 bindfs `devvp`/rootless 继承修复，union 视图 `rootless_protection=0` → 必被拒。12-19 成功时默认 0（直写 `/Library/GPUBundles` + rootless class + SF_RESTRICTED），且 `board.toml@d95ee12c4b` 的 `lp-sip0=0`；所以 **SIP 开启 + `/Library/GPUBundles` 直写** 在完整 Data 卷上本来就能通过信任检查。

## 3. 7035b 日志消失（回答 Q5）
- `a5.0` 的 `a` = `native_gpu_addon_stage`，5 只由 `native_owner_macos_gpu_addon()` 在 `/Library/GPUBundles/.../Info.plist` 探测成功后写入 → addon 安装确实执行。
- 三轮内核字节完全相同（解压后 sha256 `949946a4…`）；`ukelog-135158.bin` 268 条记录连续，seq1 止于 38.029（App cryptex），seq2 始于 38.458（battery 突发），UkeLastLog 16 KiB msgbuf 快照把 38.03–38.46 的 addon/union 打印挤出，非跳过（t6 已同证）。

## 4. 可执行实验（优先级）
1. **P0（唯一首选，零重建）`gpu-bundle-system=0`**：在 payload `unixnu.toml` args 加 ` gpu-bundle-system=0`（1002→1010 B，上限 1023；可替换已无用的 ` bluetooth=0`），重打 vendor_boot。预期：union 行消失、`owner Data: GPU addon 30 files… protected 36 (0)` 仍在、`M … o>0`、`K68xx`、`S` 行出现 `WindowP0`、`R` 报告；75/106 s 不再有 `AMFI: Denying core dump … WindowServer`。风险仅大小写/字节长度。
2. **P0b（新增备选，一行 ADT；若想保留 union 给 WebKit/replayd）`lp-sip0 = 2`**：当前 ADT 实测 `lp-sip0=0@13424, lp-sip1=1@13468`；`lp-sip0` 即 XNU `csr_config`，0x2=`CSR_ALLOW_UNRESTRICTED_FS`，`rootless_check_trusted_class` 在 SIP unrestricted-fs 下直接放行；sheng-mataht 实机记录“Metal plug-in boots … set lp-sip0 to 2”。保留 `gpu-bundle-system=1` 时可绕过缺失的 M4.8/M4.9 devvp 继承，同时保留 WebKit/replayd 可映射的 `/System/Library/Extensions` 路径。**仅本地 bring-up；AGENTS 禁止 public board.toml 非零 lp-sip0；未在 uke 实机验证。**
3. **E2（耐久）**：把 core 升到含 M4.8/M4.9 的版本（或移植 `bindfs_boot_lower_devvp`/`BINDM_INHERIT_DEVVP`）后才可安全用 `gpu-bundle-system=1`（sheng 12-28 后的默认）。
4. **E3（仅当 P0/P0b 后仍 o0）**：回退 golden V2 9ab2d5af（t2/t5 已下载，sha256 `51f33d0e5949…`）**必须同时把 CDHash `147baa40391b3ca0b96ceac30a1a7ec67b92be52` 加入 owner trustcache**（当前 7035b trustcache 只有 `cfa6cee8…`；7035 只有 `7154334a…`；`verify_7035b.py` 输出 `0 1` / `1 0`），保持严格升序；只换 bundle 会被 AMFI 拒。
5. **E4（诊断）**：有 SSH/串口时 `ls -lO /Library/GPUBundles /System/Library/Extensions | grep Native`、`xattr -l`、`log show --predicate 'process=="WindowServer"'`、`/Library/Logs/DiagnosticReports/WindowServer-*.ips`。注意 7035b 里 ReportCrashService 自身 50–64 s 因内存上限被杀两次，崩溃报告可能缺失，不能以“无报告”反推没崩。

## 5. 外部/上游依据
- [UniXNU/LLM-Docs MACOS_METAL_BUNDLE_CONTRACT.md](https://github.com/UniXNU/LLM-Docs/blob/eb74408215283c5413c8e44d841238140b181562/en/native-metal/MACOS_METAL_BUNDLE_CONTRACT.md)：macOS 在 `/Library/GPUBundles/<MetalPluginName>.bundle` 找插件，principal class 继承 `IOGPUMetalDevice`，入口 `-initWithAcceleratorPort:`，executable CDHash 进 TrustCache。
- [NootedGreen](https://github.com/becoolio/NootedGreen)：确实 patch `libsystem_sandbox.dylib` 的 `gpu_bundle_find_trusted()` 重定向 GPU bundle 搜索路径。
- [nvidia-macos-driver#668](https://github.com/nullmoth/nvidia-macos-driver/issues/668)：WebKit GPU process 从 `/Library/GPUBundles` dlopen 被沙箱 mmap 拒绝（正是 union 方案要解决的，也是 cover 后 WebKit 拿不到 GPU 的原因）。
- NativeMetal：`pr/adreno-732-support@7035cd1` = PR #148（r82n 整机验证窗口 CPU 2.9%、rej=0），9ab2d5af = `UniXNU/NativeMetal` main 12-16（PR #75 系）；PR #79/#81/#91 均无“必须改 macOS marker/ABI”证据。
- 未检索到 uke 上关于 `o0`/`/Library/GPUBundles` 信任/`display object not attached` 的独立 issue；唯一相关是 `TongHuaQWQ/UniXNU-uke-macOS#1`（12-19 bring-up，即 golden 证据）与 #3（early reboot，已由 r16 UEFI 解决）。
- **t5-scout** [scout, deepseek-account/deepseek-flash] (exit 0)
已完成只读调查（未改仓库文件、未刷机；仅写入本 field 的 artifacts 目录），完整证据与命令见 [t5-scout-report.md](D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t5-scout-report.md)。

## 核心结论

**1. 12-19 黄金 V2 已找回并落盘（今晚 20:35 CST 到期，已保存不受影响）**
- `9ab2d5af` = `UniXNU/NativeMetal` main@12-16（PR #75），不是 `TongHuaQWQ/NativeMetal`。构建产物来自 `TongHuaQWQ/UniXNU-uke-macOS` Actions **run 50053305573**（branch `nativemetal-ci-9ab2d5af`，12-17）：`9ab2d5af + .github/patches/a732-on-9ab2d5af.patch`；同 workflow 12-19 还产出了 **`82c2454f`**（run 50482589495，PR #78–#82 UBWC 4.0 + A732 patch）。
- 实测：`t5-9ab2d5af/.../NativeAdrenoMetalV2` = 15,678,112 B，sha256 `51f33d0e…bdf430f`，**CDHash `147baa40391b3ca0b96ceac30a1a7ec67b92be52`**，Rust 1.98.0；`t5-82c2454f/` = 15,898,112 B，CDHash `9864d72a…`。均在 [artifacts/SHA256SUMS.txt](D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\SHA256SUMS.txt)。
- 12-19 的 19 文件 addon = V1 bundle 5 + V1 marker + Shader Cache.app 5 + LaunchAgent 1 + LaunchDaemons 2 + V2 bundle 4 + V2 marker = **19**（与 doc 一致）；现成 blob 未保存，但可用现有 30 文件 `old` addon 换入 9ab V2 等效重建。

**2. V2 二进制层排除了 marker/ABI 回归**
9ab2d5af、82c2454f、cb282cfd、7035cd1 四者：都只检查 `NativeAdrenoMetal.publish`（**都没有 `NativeAdrenoMetalV2.publish` 字符串**），`Info.plist` 逐字节相同（`NSPrincipalClass=NativeAdrenoMetalDevice`），同为 arm64e ad-hoc 签名，dylib 列表一致。差异只有 SDK 26.2→26.5、Rust 1.98→1.100、体积，以及 7035cd1 `__DATA` BSS +0x74000。→ marker 不是当前阻塞；E2 换 9ab 仅作为 E1 无效时的对照。

**3. 回归与它山之石（与 t3/t6 收敛，另补精确 commit/预算）**
- 12-19 成功时设备仓（`bluetooth-on-macos@e0cfe102`，12-19 12:18）**尚无 16K 补丁**；core `daafee3` 的 `/Library/GPUBundles`+rootless 自 11-11 就在，`system_view` 默认 0 → 插件留在 `/Library/GPUBundles` → IOGPU 信任 → 桌面亮。
- **`82ad1ae6fd`（12-28 04:58，wire native 16K ... into series）** 把 `patches/exp-16k/uke-enable-16k-pg.patch` 改成 `uint32_t system_view = 1; PE_parse_boot_argn("gpu-bundle-system", …)` → clean 12-30 内核默认 union+cover（日志 `GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0` 即该分支），`/Library/GPUBundles` 被空目录盖住。
- 上游 sheng 实机记录：`gpu-bundle-system=1` 使 IOGPU trusted-bundle check 拒绝插件，WindowServer 在 `WSSystemCanCompositeWithMetal` abort，**保持 off**；t1/t3 另定位 uke 的 core 缺 11-28 M4.8/M4.9 bindfs rootless devvp 修复（`3bdecea9` 等，upstream 版本 8493 B/4 文件）。

**4. E1（P0）boot-arg 预算已核验**
clean payload args = **1002 B**（上限：DarwinBoot 1022+NUL；`unixnu` 自检 1000）。`gpu-bundle-system=0` 三种改法实测：
- **drop（推荐）**：删 ` data-reset=1` + ` data-fua=1`，加 ` gpu-bundle-system=0` → **998 B**（保留 `bluetooth=0`；Data 卷已建好，12-19 doc 日常即去掉两项）；
- swap（t6 方案）：`bluetooth=0`→`gpu-bundle-system=0` → 1010 B（≤1023，可行；TOML args 是最终列表，缺省 bluetooth=off）；
- 仅 append → 1022 B（离 1023 只 1 B，不推荐）。

**5. 7035b 无 addon 日志**：非跳过，是 UkeLastLog 每 2 s 只快照 msgbuf 尾部 16,352 B，addon 打印落在 38.03–38.46 s 盲区；`a5.0` 只能由 `native_owner_macos_gpu_addon()` 探测 `/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist` 成功写入 → 安装确实执行（详见 t6 报告）。

**6. `o0`/`n` 与崩溃**：`a`=addon 挂载 stage；`o`=插件类型(0x4147) open 成功数；`n`=MetalPluginName 读次数（每次 WS 启动 +1）；`K0`=插件从未运行。WS 崩溃是插件加载失败→无 Metal→`WSSystemCanCompositeWithMetal` abort；`NativeLegacyDisplay: display object not attached` 是既有良性告警（t6 报告）。

## 可执行命令（我未执行）

```powershell
# E1（P0）：7035b + gpu-bundle-system=0，drop 模式 998 B
python .pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t5-golden-9ab.py --variant 7035b --arg-mode drop
# E2（P1，仅 E1 后 o 仍 0）：9ab2d5af golden V2 + gpu-bundle-system=0
python .pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t5-golden-9ab.py --variant 9ab --arg-mode drop
# 或 82c2454f：--variant 82c
```
脚本会输出 `build/images-clean/payload-clean-addon-{7035c|9ab-g0|82c-g0}.img` 与 `vendor_boot-clean-addon-*.img`，并自检 addon 30 文件/ADT GpuAddon/trustcache CDHash/args 长度（旧 trustcache 仅含 cb282cfd `bcb527c1` 1 次，可干净换入 9ab `147baa40` 或 82c `9864d72a`）。刷入后验证：**union 行消失**、`GPUBundles stage 5, status 0, protected 36 (0)` 仍在、`M … o≥1`、`UKE GPU4: K` 非 0、`S WindowP…`、WS >2 分钟无 `AMFI: Denying core dump`/`EXC_CORPSE_NOTIFY` 且 handOff 到桌面。若 `o>0` 仍黑屏/崩，再看 GPU7/8 与 crash report（E4）；持久修复 E3 = 回退 `82ad1ae6` 默认值或同步 upstream M4.8/M4.9 bindfs devvp 修复。
- **t6-spine** [spine, deepseek-account/deepseek-flash] (exit 0)
**t6-spine 完成。** 报告已写入 [t6-spine-report.md](<D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t6-spine-report.md>)，并已发 pulse #6/#9/#10。核心结论如下（只读调查，未改文件/未刷机）。

## 1) 7035b 为何没有 addon 日志却有 `a5.0`：日志丢失，不是安装跳过
- `M` 行格式 `GpuPowerProbe.cpp:1314-1337`：`a<addon stage>.<status>/<addon2 stage>.<status> k<kext> s<publish stage>/<status> r<registered> o<opens>/<busy>/<closes> n<name reads> d<seen><alive>:<pid>/<procs>`。**`a` 是 addon 挂载 stage，与 AGX 无关**；`a5.0/0.ffffffff` = `native_gpu_addon_stage=5,status=0`；第二个视图（旧 Extensions 视图）未用（0 / -1）。stage=5 **唯一**由 `native_owner_macos_gpu_addon()` 在 `vnode_lookup("/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist")` 成功后写入（`macos-gpu-bundles.patch:150-157`）→ 7035b 的 addon 安装/probe 确实执行。
- 丢失机制：`UkeLastLog.c:415-418,478-506` 每条 16 KiB 记录只是 `msgbuf` **最新 16,352 字节**快照，每 2 s 一条。`ukelog-135158.bin` 原始记录：seq1 = 35.98–**38.029**（末尾 `owner Data: App cryptex`），seq2 = **38.458**–40.042（16,352 B 连续切片，含 `load_init_program` 38.599，原始字节里 38.478 电池行与 38.599 load_init 之间**零字节**，`GPU`/`addon` 计数 0）。addon 三行打印在 38.03–38.46，被 38.458 后的电池 burst 挤出 16 KiB 尾窗。`data-reset=1`（`NativeRamBlock.cpp:242`）使 Data 每轮重置，故 7035b 确实重写了 30 文件（~0.4 s），只是打印被吞。
- 同理 `GPU m9`/`GMUCTX`/`LLCC`/`C10ok` 行：1255 里 bringup 在 45.604；7035b `S irq` 47.734 ⇒ bringup ~45.67，落在 seq4 尾 44.19 与 seq5 头 45.855 之间被吞（133826 也缺 bringup 行，`UKE GPU addon`=1、GPU m9=0）。

## 2) 根因（强证据）：clean 12-30 内核默认 `gpu-bundle-system=1`
- **回归 commit：`TongHuaQWQ/UniXNU-uke-macOS@82ad1ae6fd`（2026-12-28 04:58:03，`xnu(16k): wire native 16K + SM7675 3-cluster PME + CMA + swap/jetsam patches into series`）** 把 `patches/exp-16k/uke-enable-16k-pg.patch` 从「`system_view=0`，仅显式 `=1` 才开」改成：
  `uint32_t system_view = 1; PE_parse_boot_argn("gpu-bundle-system", &system_view, sizeof(system_view)); if (native_gpu_addon_stage == 5 && system_view == 1) {…}`
  clean 基线 `f1c1674e14`（12-29）/`zz324-full a5d2a8e` 同此。**因此 `gpu-bundle-system=0` 有效（parse 在判断之前），并非 t4-invert #8(3) 说的 no-op**（已发 conflict pulse #9）。
- 后果：默认 union `/Library/GPUBundles`→`/System/Library/Extensions` + 空目录盖 `/Library/GPUBundles`。1255 日志 line 456 `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`（该 print 只在 `system_view==1` 分支）证明生效。
- **它山之石**：core `docs/devices/sheng.md:552,1056`：`gpu-bundle-system=1`（插件只经 union 在 Extensions、GPUBundles 被盖）时 **IOGPU trusted-bundle check 拒绝插件，WindowServer 在 `WSSystemCanCompositeWithMetal` abort（run64）**，sheng 保持 off。
- 12-19 成功早于该改动：`d95ee12c4b`（12-19）的 16K patch 仅 47 行、无 gpu-bundle-system 改动 → 默认 0，插件留在 `/Library/GPUBundles`（rootless class + SF_RESTRICTED）→ 被接受。core 的 `/Library/GPUBundles`+rootless 补丁自 **11-11 `f269e1c486`** 就在 uke profile 里，不是 12-30 才加。10:50/11:37（`ukelog-120020.bin`）、12:55、13:38、13:51 全是 12-28 之后内核、都出现 union 行、都 o0；**没有任何一轮用 `=0` 跑过**。
- 其它上游：`Allenwdk/UniXNU-uke#12`（MetalPluginClassName 不匹配 → 同款 `__WSSystemCanCompositeWithMetal_block_invoke` abort；clean 内核已发布 `NativeAdrenoMetalDevice`，二进制 `NativeAdrenoMetalV2Device`=0，排除）；`UniXNU/UniXNU#387`（=1 与 authenticated-open 回退的安全交互；Yoga 日常桌面用 =1，故 =1 在别板可工作，是风险提示）；`TongHuaQWQ/UniXNU-uke-macOS#1`（12-19 bring-up 说明）。

## 3) `o0`/`n` 与崩溃原因
- `o` = 插件类型（0x4147）成功 open 数（`NativeAdrenoPublish.cpp:2190-2233`）；`n` = 每次读 `MetalPluginName` 属性 +1（同文件 2235-2250）；`K0` = 插件连 marker 1 都没发（从未运行）；`S WindowF0` = WindowServer 用 foreign type 打开被驱动按设计拒绝；`k0` = IOGraphicsFamily kext 加载成功（0=success）、`s5/0 r1` = accelerator 已 publish 并注册。n1@49.25→n2@77.71→n3@108.23→n4@138.57 与 WS corpse 75.79/106.63/137.31/168.29 一一对应 → **插件未被加载/信任拒绝，不是 display 未附加**。
- `NativeLegacyDisplay: display object not attached (kext 0)` 来源 `drivers/GopFramebuffer/NativeLegacyDisplay.cpp:4242-4257`：异步线程 `allocClassWithName("IODisplay")→attach(self)` 失败；framebuffer/scanout 走自己的 DPU/GOP 路径，35.79 s 即发生、每轮都有（含 12-19 可用状态），**与 WS 崩溃无因果**。
- WS 崩溃文本/栈不在内核日志；只有 `AMFI: Denying core dump`（结果）与 EXC_CORPSE_NOTIFY。`.ips` 只在 macOS 内 Data 的 `/Library/Logs/DiagnosticReports`（当前无 SSH，recovery 挂不了 SHNGDATA APFS）。`kmutil` 被 AppleImage4 权限挡（1255 日志）。

## 4) 优先级实验
- **E1（P0，零重建）**：payload `unixnu.toml` args 1002 B；r16-uke DarwinBoot `CommandLine[1024]`、Index≥1023 拒绝（`DarwinBoot_r16-uke.c:1093,1132-1138`）。**删冗余 ` bluetooth=0`（`BluetoothProbe.cpp:656` 默认关）+ 末尾加 ` gpu-bundle-system=0` → 1010 B**。复用 `make_clean_addon_v2.py` 的 PyFatFS 写法改 toml、`tools/make_vendor_boot.py` 重打包；只需重刷 `vendor_boot_a`（boot_a r16 UEFI 不变）。成功判据：union 行消失、`GPU shader cache … step 4, 0` 仍在、`M … o>0`、`K` 非 0（随后 `R`/`T`）、WS 2 分钟不再 corpse。**完整可复制脚本在报告 §6 E1。**
- **E2（P1）**：若 `=0` 后仍 o0/K0 → 换 t5-scout 已下载的 9ab2d5af golden V2 + 对应 trustcache（`artifacts/t5-9ab2d5af/`），保持 `=0`；注意区分 AMFI 拦截与 IOGPU 拒绝（看 AMFI 行、`K` 是否先出现 1）。
- **E3（P2）**：把 `uke-enable-16k-pg.patch` 该 hunk 回退到 pre-82ad1ae6fd（default 0）重编；等价 E1，可顺带加诊断 print。
- **E4（P2）**：`o>0` 后仍崩再取 `.ips`/读 `R`/`T`（GPU7/8 自报）。
- **E5（P3）**：`=1` 的 WebKit/replayd 需求是后续问题（让 union 视图满足 trusted check 或放行 `/Library/GPUBundles` sandbox），不要与“桌面点亮”混为一谈。

## 5) V2 9ab→cb282→7035（简版）
`nm_check_publish_marker()` 三者 macOS 逻辑一致（3× 去路径 → `GPUBundles/NativeAdrenoMetal.publish`），7035b addon 两 marker 都在（2 B）→ **marker 不是当前阻塞**；Info.plist `NSPrincipalClass=NativeAdrenoMetalDevice` 三者一致；7035cd1 增 `#if TARGET_OS_OSX` 基类/shell，未见必然 ABI 回归（t2-probe 继续深挖）。9ab2d5af artifact 由 t5-scout 定位并下载。

**建议 lead 立刻执行 E1**（唯一未验证环节；预计一举恢复 12-19 的 `/Library/GPUBundles` 模式并让 `o` 变 >0）。

