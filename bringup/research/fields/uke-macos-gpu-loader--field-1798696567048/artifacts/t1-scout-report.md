# t1-scout 报告：上游考古 / NativeMetal 版本 / IOGPU 信任链 / `a5.0` 与实验排序

> 只读调查（未改仓库、未刷机）。时间：2026-12-31 14:1x CST。
> 结论分级：**[已验证]** = 本地源码/二进制/日志或 GitHub API 直接核验；**[强证据]** = 上游 commit/文档/另一板记录；**[待实机]** = 需刷机验证的预测。
> 与 t6-spine 独立收敛到同一回归点（`gpu-bundle-system=1` 默认值，12-28 `82ad1ae6fd`）；本报告补充 **上游修复已经存在**（M4.8/M4.9，`BINDM_INHERIT_DEVVP`）及移植路径、回滚候选 82c2454f、以及 `k0` 的正确语义。

---

## 0. 一句话结论

**当前 clean 12-30 内核默认 `gpu-bundle-system=1`（12-28 commit `82ad1ae6fd` 引入），把插件改成经 bindfs union 只出现在 `/System/Library/Extensions`，而 uke profile（fork `TongHuaQWQ/UniXNU@macos`，core `daafee3`）里的 `gpubundle-system-extensions-view.patch` 还是 11-11 的旧版（2878 B，只改 `kern_exec.c`），缺少上游 11-28 为 sheng 修好的 `BINDM_INHERIT_DEVVP` / `bindfs_boot_lower_devvp` / `mount_label_associate` 修复（上游 26C5035r profile 现为 8493 B、4 个文件）。** 结果：`gpu_bundle_find_trusted` 在 `/Library/GPUBundles`（被空目录盖住）找不到，在 `/System/Library/Extensions`（union 视图）找到但 `rootless_check_trusted_class` 因 bindfs `vfs_devvp(mp)==NULL → NODEV(-1)` 判 UNTRUSTED（M4.9 另指出 `vfs_mntlabel` 的 `rootless_protection` 因 `mac_mount_label_associate` 传错 x1 保持 0）→ IOGPU 不加载 `NativeAdrenoMetalV2.bundle` → 插件从不打开 AGX 用户客户端（`o0/0/0`、`K0`）→ WindowServer 无 Metal 设备，在 `WSSystemCanCompositeWithMetal` abort，~31 s 循环。12-19 黄金成功（9ab2d5af + 19 文件 addon）发生在默认值翻转之前（default 0，`/Library/GPUBundles` 直连模式），所以能亮桌面。

**最优先实验（零内核重建）**：boot-arg **`gpu-bundle-system=0`**（见 t6-spine E1 脚本：` bluetooth=0` 换成 ` gpu-bundle-system=0`，1002→1010 B）。
**长期正确修法**：把上游 `UniXNU/UniXNU@main` 的 26C5035r `gpubundle-system-extensions-view.patch`（M4.8/M4.9，含 bindfs 修复）移植到 uke profile（并适配 `uke-enable-16k-pg.patch` 的 hunk 与 scratch 偏移），保留 `=1` 以兼顾 WebKit GPU process/replayd 的 sandbox 映射限制；同时评审 PR #387（未合入）。

---

## 1. Q1：上游 issue/PR/commit 考古（12-19 后 + 直接相关的更早修复）

### 1.1 直接因果：uke 12-28 打开了默认值，但缺 11-28 的上游 bindfs 修复

| 时间 | 仓库/commit | 内容 | 证据 |
|---|---|---|---|
| 2026-11-11 | `TongHuaQWQ/UniXNU@f269e1c486`（uke profile 创建） | `macos-gpu-bundles.patch`（`/Library/GPUBundles` + `rootless` 保护）和旧版 `gpubundle-system-extensions-view.patch`（2878 B，只改 `kern_exec.c`）自此时就在；uke profile **只有** `TongHuaQWQ/UniXNU` 有，`UniXNU/UniXNU@main` 的 `profiles/os` 仅有 `macos-27.3-26C5035r` | GitHub path history：`TongHuaQWQ/UniXNU` uke 版仅 `f269e1c486`；`UniXNU/UniXNU@main` raw 文件 8493 B |
| 2026-11-28 15:35Z | `UniXNU/UniXNU@3bdecea908`（M4.8 3D-0） | **修复 `gpu-bundle-system=1` rootless devvp 继承**：`Sandbox.kext::_match_rootless → _derive_vnode_backing_rdev` 调 `vfs_devvp(mp)`；bindfs `mp->mnt_devvp==NULLVP` → NODEV(-1) → UNTRUSTED（在查 SF_RESTRICTED/xattr 之前）。新增 `BINDM_INHERIT_DEVVP (0x40000000)`, 仅给 `/Library/GPUBundles → /System/Library/Extensions` 的 boot union mount（`native_bindfs_boot_mount == 2`），`vfs_devvp()` 经 `bindfs_boot_lower_devvp()` 返回底层 APFS devvp；修改 4 个文件：`kern_exec.c`, `bindfs.h`, `bind_vfsops.c`, `kpi_vfs.c` | commit message + `UniXNU/UniXNU@main` raw patch |
| 2026-11-28 16:38Z / 17:02Z / 20:27Z | `2e257d4c53`, `60f73051ca`, `dee112037b`（M4.8 audit / M4.9，#785/#786） | 继续修：`bindfs_unmount` 递归 mount_lock、`bindfs.h` 声明、`60f7` 用 `mp->mnt_op != &bindfs_vfsops`、`dee1` **M4.9**：`vfs_syscalls.c` 在 `VFS_MOUNT` 前跑 `mac_mount_label_associate()`（`xmp==NULL`），`bind_vfsops.c:289` 传 `vnode_mount(lowerrootvp)` 作 x1 而非 `mp`，导致 `vfs_mntlabel(bindfs_mp)->rootless_protection` 保持 0 → UNTRUSTED；修法：对 `BINDM_INHERIT_DEVVP` 挂载把 `mp` 传给 `mac_mount_label_associate()`，并让 `vfs_devvp()` 报 covered `MNT_ROOTFS` 的 devvp（`rootdev`，回退 `lowerrootvp` 的 mount），不写 bindfs 自己的 `mnt_devvp` | commit messages（`gh api repos/UniXNU/UniXNU/commits/{sha}`） |
| 2026-11-29 00:49Z/06:40Z | `UniXNU/UniXNU-sheng@236cf4c302` + PR #159（merged） | sheng 把 `gpu-bundle-system=1` 加入 **`PE_builtin_boot_args`**（保留显式 `=0` 覆盖，994 B 头寸），并在 `package/BootWatchdogPolicy.c` 的 WindowServer 行带上 `gpu-bundle-system=1` → 说明修好后 sheng 默认就用 1 | `gh search code`/PR #159；`UniXNU/UniXNU-sheng` `BootWatchdogPolicy.c` |
| 2026-12-28 04:58Z | **`TongHuaQWQ/UniXNU-uke-macOS@82ad1ae6fd`** | `xnu(16k): wire native 16K + SM7675 3-cluster PME + CMA + swap/jetsam patches into series`：改 `patches/exp-16k/uke-enable-16k-pg.patch`：`uint32_t system_view = 0; if (stage==5 && PE_parse_boot_argn(...) && system_view==1)` → **`uint32_t system_view = 1; PE_parse_boot_argn(...); if (stage==5 && system_view==1)`**，文件头加 `# - Default gpu-bundle-system=1 so WebKit GPU process / replayd map Metal bundle` | commit diff；`gh api .../commits/82ad1ae6fd` |
| 2026-12-28 05:01Z / 12-29 04:18Z | `e30f9b9b90`（pin cb282cf）、`18024cde38`（pin 7035cd1 + 仅 PR#102 的 Mesa patch） | 见 Q2 | commit diff |
| 2026-12-18 | `UniXNU/UniXNU` PR **#387**（open，未合入，12-20 最后更新） | `fix(macos): keep files of the GPU bundle view out of the authenticated-open fallback`：M4.8 后 union 视图的 `vfs_devvp()` 返回被覆盖根卷设备但未设 `mnt_devvp`，`macos-owner-root-authenticated-open.patch` 回退路径会把 view 内文件当已校验根卷文件；修法：回退只接受自身带 `mnt_devvp` 的挂载。与 uke `macos-owner-root-authenticated-open.patch` 叠加时是 **后续** 必须评审项（不是当前 o0 的阻断） | PR #387 body（中文）：问题/原因/改动/测试；Yoga Slim 7x 日常桌面带 `gpu-bundle-system=1` 正常 |

**核验「uke 内核里没有上游修复」[已验证]**：
- 12-30 clean 内核来源：`artifacts/uke128-clean/extracted/package.manifest.json` → `baseline = clean TongHuaQWQ/UniXNU-uke-macOS main (f1c1674e14)`、`core = daafee36c6f16d3d0734cf403170e074755ea6cb`、`device = 9d1b7b3a…`、`kernel_run_id = 52682415027`；`logs/run52674545294-joblog.txt` 显示 `actions/checkout` core `ref: daafee36c6…`，`HEAD is now at daafee3 profile(macos-27.3-uke)…`。
- clean 内核二进制（`artifacts/uke128-clean/extracted/kernel.macho`）字符串/符号：`bindfs_boot_lower_devvp` **0**、`native_gpubundle_system_bind` **0**、`BINDM_INHERIT_DEVVP` **0**；`native_bindfs_boot_mount` 2 次（来自旧 `zzy-native-gpu-addon-mount.patch`，非 M4.8 语义）；`gpu-bundle-system` 存在、`owner Data: GPU bundles over …` 存在。
- 对照：`UniXNU/UniXNU@main` 的 `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/gpubundle-system-extensions-view.patch` = **8493 B / 190 行 / 4 文件**（`kern_exec.c`, `bindfs.h`, `bind_vfsops.c`, `kpi_vfs.c`），含 `BINDM_INHERIT_DEVVP`×7、`bindfs_boot_lower_devvp`×4、`native_bindfs_boot_mount`×7、`mac_mount_label_associate`×1、`vfs_devvp`×5；`TongHuaQWQ/UniXNU` uke profile 版 = **2878 B / 49 行 / 1 文件**，上述关键字 **0**。
- `TongHuaQWQ/UniXNU@macos` 最新仍为 `daafee3`（12-06），`macos-next` 是 11-10；uke profile 的 `gpubundle-system-extensions-view.patch` 路径历史只有 `f269e1c486`（11-11）→ **fork 没同步 11-28 的 M4.8/M4.9 修复**。

### 1.2 为什么 12-19 能亮而 12-28 后不行（时间线闭合）[已验证/强证据]

- 12-19 黄金：`docs/BRINGUP-MACOS27-UKE-20261219.md`（PR #1，12-20 合入）：V2 **9ab2d5af**、19 文件 `gpuaddon-macos27.bin`、补 `GPUBundles/NativeAdrenoMetal.publish` 后 WindowServer 稳定点亮桌面。
- 12-19 15:10Z 的 uke commit `d95ee12c4b` 里 `uke-enable-16k-pg.patch` 只有 **2082 B**，`gpu-bundle-system` / `system_view` 均不存在（`gh api .../contents/...?ref=d95ee12c4b` 核验）→ 当时 default 0，插件留在 `/Library/GPUBundles` 直连（`rootless` 保护生效、APFS devvp 正常）。
- 12-19 23:19 CST（15:19Z）commit `669407cc54`：`add A732 patch for NativeMetal@82c2454f`；12-19 15:35Z run 50505742030 分支 `nativemetal-ci-82c2454f-pr81` 产出 V2（t2/t5 已下载）。即 12-19 当晚 V2 从 9ab2d5af 换到 82c2454f（含 PR #81）；文档写的是 9ab2d5af。两者都有现成 artifact（见 Q2）。
- 12-28 `82ad1ae6fd` 打开 default 1；此后 10:50/11:37、12:55、13:38、13:51 全部是 12-28 之后构建的内核 → 全部 o0。
- 实机日志直接证明 union 分支执行：`logs/clean-boot-1255.log` L455-458（40.009 s）：
  ```
  UKE GPU addon: stage=0 files=30 bytes=30 error=0
  owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0
  owner Data: GPU shader cache /private/var/tmp/NativeAdrenoMetal.cache shown at /Library/GPUBundles/NativeAdrenoMetal.cache: step 4, 0
  owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)
  ```
  `logs/ukelog-133826.bin`（13:38 原始）同样在 37.274 s 出现这三行；`logs/clean-boot-union.log`（11:37）在 41.35 s 同样有 union 行 + `o0/K0`。boot args（`tools/print_args.py` 打印 7035b payload）= 1002 B，**没有** `gpu-bundle-system` → 有效值只能来自内核默认 1。
- 失败表现与 sheng run64 同构：`core/docs/devices/sheng.md` L1056 明确写 "gpu-bundle-system=1 … left WindowServer without a Metal device: IOGPU's trusted-bundle check refuses the plugin there, WindowServer aborted in WSSystemCanCompositeWithMetal (run64). It stays off."（L552 同）；该记录来自 11-11 首轮，11-28 上游修好后 sheng 11-29 改回默认 1（见 1.1）。

### 1.3 其它相关上游条目（已检索，均非当前直接根因）

- `Allenwdk/UniXNU-uke` PR **#12**（open，12-07）：`GpuPowerProbe: keep MetalPluginClassName=NativeAdrenoMetalDevice macOS` —— 若内核发布 `NativeAdrenoMetalV2Device` 而 V2 bundle 导出 `NativeAdrenoMetalDevice`，WindowServer 会在 `WSSystemCanCompositeWithMetal` abort；clean 内核 `GpuPowerProbe.cpp:1302` 固定 `MetalPluginClassName=NativeAdrenoMetalDevice`，7035b Info.plist `NSPrincipalClass=NativeAdrenoMetalDevice` → **已排除**。
- `TongHuaQWQ/UniXNU-uke-macOS` PR #1（closed/merged 12-20）：12-19 bring-up 记录（上述文档）。
- `UniXNU/NativeMetal` PR **#102**（closed，**unmerged**，12-22，head `0ffa92e`）：4 项修复（Mesa ir3_spill 稀疏化；air-to-nir 大 shader 单 pass 预算；air_cache 沙箱 fsync 降级；xnu-adreno 对 `kIOReturnBusy` 退避重试）。uke 只取了第一项的 Mesa patch（`18024cde38`），其余 3 项 **不在 7035cd1**（见 Q2）。与 o0 无关，但可能是 o>0 后 WindowServer/WebKit 稳定性的隐患。
- `UniXNU/NativeMetal` PR **#148**（open，12-28，head `7035cd1`）：A732 v3（HW-VSC 8 MiB、Binning VS、Empty-Tile Skip、Per-Draw SDS、Bpp-aware CCU）—— `7035cd1` 未合入 main，PR 分支比 main 多一个 `5b7c5af`（v2 specialization）。
- `UniXNU/UniXNU@main` 12-29/30 的 `chore(submodules): bump NativeMetal to 46e522aa / 2ff51c48` 等是 sheng/main 线，和 uke 的 `TongHuaQWQ/NativeMetal@pr/adreno-732-support` 不是同一 pin。
- 未检索到 "o0 / `/Library/GPUBundles` trust / `NativeLegacyDisplay`" 的独立 issue；`NativeLegacyDisplay: display object not attached` 是跨设备通用日志（`UniXNU/UniXNU-iceland` evidence、`ccmd16/UniXNU-yoga-slim7x`、`verssionhack/UniXNU-liuqin` 分析、`ly666hhh/Mac27-for-OPPOpad5pro` 的 `0004-a840-iodisplay-attach-step.patch`），不是 o0 的原因（见 Q4）。

---

## 2. Q2：NativeMetal 9ab2d5af → cb282cfd → 7035cd1

### 2.1 三个 commit 的真实关系 [已验证]
- `9ab2d5af` = `UniXNU/NativeMetal` main，2026-12-16T14:46Z，Merge PR **#75**（`pr/desktop-120hz-ws-async-and-small-heap-tile63`）；tree `35184b3f…`。9ab 也有完整 `nm_check_publish_marker()`（macOS `#if TARGET_OS_OSX` 分支、`dladdr` 取 exe → 去掉 `MacOS/Contents/*.bundle` → 父目录 `GPUBundles` → 检查 `NativeAdrenoMetal.publish`，`NATIVE_ADRENO_METAL_FORCE_PUBLISH=1` 兜底）与 `IOGPUMetalDevice` 基类/`registerAcceleratorService` 要求。
- `cb282cfd` = 2026-12-27T15:51Z `perf(a732): unlock HW-VSC…`，父 `211c5f8729`，tree `c47fddf0…`；uke 12-28 `e30f9b9b90` 曾 pin 它（`feat/uke-a732-v3-vsc-gmem`）。
- `7035cd1` = 同一 author date/message，committer 2026-12-28T05:02:45Z，父 `5b7c5afb55`（`perf(a732): v2 specialization (tile-end WFI, CS UBWC/TILE6_3, Compute early_preamble, 8x1M LRZ, short present, FB-fetch SYSMEM)`，12-28 05:01Z），tree `95f9ebf2…`。即 **7035cd1 = cb282cfd + 5b7c5af + rebase 到 19d7e70 线上**；不是同一 tree。PR #148（base `19d7e70`）head=7035cd1。
- `9ab2d5af → 7035cd1`：`compare` 76 commits、54 files；`NativeAdrenoMetalV2.mm` +12480/-1704，`ir3_pipeline.cpp` +4558/-203，`rust/native-metal-v2-ffi` +4113/-575，`pm4-a740/emitter.cpp` +1058/-381 等。新增 `NativeMetalPsoCache.hpp`、`NativeMetalXR10.h`、`tools/rust_arm64e_pac.cpp`；`arm64e`/PAC 相关（`RustPacBoundary.c` 自 9ab 起就在，7035 的 `rust_arm64e_pac` 工具用于重写 PAC）。未发现 macOS 设备创建/入口 ABI 的破坏性变化；`nm_check_publish_marker` 逻辑三版一致；Info.plist（`NSPrincipalClass=NativeAdrenoMetalDevice`, `CFBundleExecutable=NativeAdrenoMetalV2`）在 9ab/82c/7035b 一致。
- 真实差异集中在 **功能/性能**（PR #96 并行编译、#111 `ca-triple-buffer` 默认开、#129/#137 YCbCr/UBWC/缓存、#140 scanout abort、#144/#145、#138、A732 系列），可能影响 o>0 之后的画面稳定性，但**不改变 o0 的信任/加载根因**。

### 2.2 现成 9ab2d5af / 82c2454f artifact [已验证，已下载到 field artifacts]
- `t5-9ab2d5af/`（= `t2-9ab/9ab2d5af/`）：`gpu-build.json` `native_metal_commit=9ab2d5afa41a32601cbdb9a6d870a22409c403e9`, mesa `85fda3b…`, target `arm64e-apple-macos15.0`, rust `1.98.0`；`trust.json` CDHash **`147baa40391b3ca0b96ceac30a1a7ec67b92be52`**，exe sha256 `51f33d0e…`。
  来源：Actions run **50053305573**（分支 `nativemetal-ci-9ab2d5af`，12-17 12:30Z）artifact `macos27-native-metal-9ab2d5af`（3,393,156 B，**今天 20:35:34 CST 到期**）；run 50049386702 同 artifact（20:14 到期）。对应 workflow 在分支 `nativemetal-ci-9ab2d5af` 的 `build-macos27-native-metal.yml`（t5-scout 已定位）。
- `t5-82c2454f/`：commit `82c2454f2289ec37954a408a5d9f8cbb690046c2`，rust 1.98.0，CDHash **`9864d72af4e811c71e9150e9112b611a3b17a348`**，exe sha256 `46b55ed8…`；来源 run **50482589495**（12-19 11:36Z `nativemetal-ci-82c2454f`，artifact `macos27-native-metal-82c2454f`，3,491,238 B，expires 2027-01-02 19:40 CST）。run **50505742030**（`nativemetal-ci-82c2454f-pr81`，artifact `macos27-native-metal-82c2454f-pr81`，3,508,468 B）是 PR#81 head 产物，落在 `t2-9ab/82c-pr81/`（CDHash `bde14ffc…`，虽然 gpu-build.json 也写 82c2454f，但 exe sha 不同），**不要与精确 82c2454f 混用**。
- 12-19 文档写 9ab2d5af；12-19 23:19 CST 的 uke commit `669407cc54` 写 "add A732 patch for NativeMetal@82c2454f"，PR #1 创建于 12-19 20:18 CST（早于 669407cc54）→ 文档对应 9ab，之后可能换到 82c2454f。**回滚对照先试 9ab2d5af（与文档/PR#1 一致），再试 82c2454f**。
- 7035b（已用）：`artifacts/nmv2-7035b/extracted/.../gpu-build.json`：`native_metal_commit=7035cd1f8272b02527fa684f9ede354aeb66fa4d`, mesa `85fda3b…`, target `arm64e-apple-macos15.0`, rust `1.100.1`；Info.plist `NSPrincipalClass=NativeAdrenoMetalDevice`；exe 16,470,624 B，sha256 `32e98ce6…`。
- **PR #102 仅 Mesa 部分进入构建**：`7035cd1` 的 `cpp/air-to-nir/src/ir3_pipeline.cpp` 无 `NM_AIR_SINGLE_PASS_INSTRS`、`air_cache.cpp` 无 `g_fsync_sandbox_denied`、`rust/backend-xnu-adreno/src/lib.rs` 无 `retry_submit_on_busy`/`kIOReturnBusy` 0 次（`gh api ...?ref=7035cd1` 核验）；uke `18024cde38` 只在 workflow 里 `git -C mesa apply .../0001-ir3-spill-sparse-next-use-distance.patch`。

### 2.3 对 o0 的判断 [强证据]
- **marker 检查不是当前阻断**：9ab/cb/7035 三版同一逻辑；7035b addon 含 `GPUBundles/NativeAdrenoMetal.publish`（2 B）和 `NativeAdrenoMetalV2.publish`；`nm_check_publish_marker` 从 dladdr 路径算 `.../GPUBundles/NativeAdrenoMetal.publish`，无论 `/Library/GPUBundles` 还是 union 的 `/System/Library/Extensions`，父目录都在 addon 里存在该 marker（union 视图的 `GPUBundles/` 文件全部映射到 `/System/Library/Extensions/`）。`NATIVE_ADRENO_METAL_FORCE_PUBLISH=1` 只对能读到 env 的进程有效（WindowServer 由 launchd 启动，通常无此 env；也不要依赖它）。
- **回滚 9ab2d5af 单独不会修复 default-1 的 o0**：因为 9ab 的 marker 检查与 `IOGPUMetalDevice` 要求相同，而信任拒绝发生在 IOGPU 加载 bundle 之前。**E2 必须与 `gpu-bundle-system=0` 一起做（或作为 E1 失败后的第二步），否则结果不可解释。**
- 若 E1 后 `o>0` 但画面/WS 不稳，再比较 9ab2d5af vs 7035cd1（76 commits）；重点怀疑 #111 `ca-triple-buffer` 默认开启、#140 scanout abort、#137 缓存、#96 并行编译、A732 v2 specialization（`5b7c5af`）。PR #102 的 NativeMetal 侧三项可作为补丁候选（特别 `kIOReturnBusy` 重试、air_cache fsync 降级），但先证明确实是 7035 回归再动。

---

## 3. Q3：IOGPU 加载路径、信任条件与验证

### 3.1 路径与条件 [已验证源码/上游 commit]
- `+[IOGPUMetalDevice registerAcceleratorService:]` 读加速器的 `MetalPluginName`（clean 内核 `GpuPowerProbe.cpp:1300` 设 `gpu-metal=2` → `NativeAdrenoMetalV2`），在 **`/Library/GPUBundles`（先）与 `/System/Library/Extensions`（后）** 找第一个被 `libsystem_sandbox` 的 `gpu_bundle_find_trusted` 接受的 `<MetalPluginName>.bundle`；`gpu_bundle_find_trusted` 调 `rootless_check_trusted_class(bundle, "KernelExtensionManagement")`（`macos-gpu-bundles.patch` 1-6、17-23 行注释；`gpubundle-system-extensions-view.patch` 1-7 行）。
- 通过条件（`macos-gpu-bundles.patch` 注释）：SIP 关；或 bundle 在 authenticated root volume；或 bundle 的 rootless protection 只允许 KernelExtensionManagement 写。uke：SIP 开、root 卷无 Apple seal → 走第三条：内核把 addon 的 `GPUBundles/` 文件写到 Data `/Library/GPUBundles`，对每个文件及中间目录设 `com.apple.rootless=KernelExtensionManagement` + `SF_RESTRICTED`（`native_gpu_bundle_protect_one`，24-83 行；`native_owner_macos_gpu_addon` 149-160 行；`protected 36 (0)` = 36 个对象成功、0 错误）。
- **default 1 时**：`gpubundle-system-extensions-view.patch` 27-47 行：`native_cryptex_os_bind(p, scratch, "/Library/GPUBundles", "/System/Library/Extensions", MNT_UNION)`，再用空目录 `/private/var/ngpu/no-bundles` 覆盖 `/Library/GPUBundles`；打印 `owner Data: GPU bundles over /System/Library/Extensions: %d, /Library/GPUBundles covered: %d`。
  - `/Library/GPUBundles` 被盖空 → 第一候选路径找不到；
  - `/System/Library/Extensions` 是 bindfs union 视图 → vnode 来自 union 的 bindfs mount，`mp->mnt_devvp == NULLVP`（M4.8 commit：`vfs_devvp(mp)` → NODEV(-1)）→ `_match_rootless` 直接 UNTRUSTED，**根本走不到 SF_RESTRICTED/xattr 判断**；
  - M4.9 补充：即使 devvp 修好，`bind_vfsops.c:289` 的 x1 传错会使 `vfs_mntlabel(bindfs_mp)->rootless_protection` 保持 0 → 仍 UNTRUSTED；M4.9 也修了。
  - uke 内核既没有 `BINDM_INHERIT_DEVVP`，也没有 `native_gpubundle_system_bind`/`bindfs_boot_lower_devvp` → 必然命中旧 bug。
- 为什么上游 sheng 的 `=1` 能工作：11-28 修好 + 11-29 PR #159 才默认 1；uke 12-28 打开 `=1` 时没有跟这批修复。`core/docs/devices/sheng.md` 的 "It stays off" 是 11-11 首轮记录（早于修复），不要当作当前结论。

### 3.2 运行时如何验证 bundle 被接受（设备无 SSH/adb；只能靠内核日志/心跳/探针）[强证据]
1. **union 是否生效**：日志里 `owner Data: GPU bundles over /System/Library/Extensions:` 行。`=0` 后该行应消失（`gpubundle-system-extensions-view.patch:33` 的 `if` 不进入）；`owner Data: GPU shader cache … shown at /Library/GPUBundles/…: step 4, 0` 仍应出现（`gpucache-system-shader-cache-view.patch` 在 covered=false 分支）。
2. **文件/保护是否成功**：`owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)`（`=1` 时安装阶段仍打印；13:51 只是日志窗口丢失，见 Q5）。
3. **插件是否被接受并打开**：心跳 `UKE GPU3: M … o<opens>/<busy>/<closes> …`；`o>0` 且 `UKE GPU4: K<n> <marks…>` 非 0（期望看到 `6800 6801 6802 6810 6803` 等；`6802/6803/681x` = device-created，`68f1/68f2/68f3` = 失败原因，见 `scripts/check-gpu-addon-boot.py` 37-40、108-122 行）；`UKE GPU7: R …`/`UKE GPU8: T …` 为插件自报；`S` 行应从只有 `WindowF0`（WindowServer foreign-type open）变成出现 `WindowP…`（插件 0x4147 open）。
4. **AMFI/信任侧**：若插件已加载但 CDHash 未被 trustcache 接受，应出现 AMFI 拦截/进程被杀；当前 7035b 没有此类行（插件根本没被 IOGPU 加载）。E1 后要留意。
5. **用户态 `gpu_bundle_find_trusted` 探针**：参考 `yzddmr6/onepluspad-2pro-macos` `userland/metal-probe/main.m`（`dlsym(RTLD_DEFAULT, "gpu_bundle_find_trusted")`）；可在 uke 上做成 LaunchDaemon/启动诊断，但当前无 shell，成本高；优先级低于 boot-arg 对照。
6. `kmutil` 不可用（1255 日志 `AppleImage4: caller not entitled: p = kmutil…`，t6-spine 已检）。Data 是 SHNGDATA 内 APFS overlay，host/recovery 无法直接 `ls -le@`；若需直接验证 xattr，只能在 `native_owner_macos_gpu_addon` 里加 `vnode_getxattr` 调试打印（非必要，`protected 36 (0)` 已说明 kernel 侧设置成功）。

---

## 4. Q4：`o0`、`n` 递增、WindowServer 崩溃与 `display object not attached`

### 4.1 心跳逐字段（`GpuPowerProbe.cpp:1314-1337`，精确格式）[已验证]
```
snprintf(row, "M a%d.%x/%d.%x k%x s%u/%x r%u o%u/%u/%u n%u d%u%u:%u/%u",
  native_gpu_addon_stage, native_gpu_addon_status, native_gpu_addon2_stage, native_gpu_addon2_status,
  unsigned(gMetalKext), gMetalStage, unsigned(gMetalStatus), gMetalRegistered,
  d.opens, d.busy, d.closes, d.name_reads, gDaemonSeen, gDaemonAlive, gDaemonPid, gProcTotal);
```
- `a<stage>.<status>/<a2stage>.<a2status>`：`a` = `native_gpu_addon_stage`，**只有 `native_owner_macos_gpu_addon` 会置 1/5**（`macos-gpu-bundles.patch` L151/156）；`a5.0` = 已找到 `/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist`（安装+探测成功）；第二段 `0.ffffffff` = 旧 `addon2` 字段（未用，0xffffffff = 无效状态）。**a5.0 只证明 addon 在位，不证明 IOGPU 接受。**
- `k<kext>`：macOS 分支 `gMetalKext = OSKextLoadKextWithIdentifier("com.apple.iokit.IOGraphicsFamily")`（`GpuPowerProbe.cpp:1277`），`k0` = **kOSReturnSuccess，IOGraphicsFamily 加载成功**（iOS 分支才加载 `IOGPUFamily`）。**注意：`k0` 不是「没加载 IOGPUFamily」**，是正常成功值。
- `s<publish stage>/<status> r<registered>`：`s5/0 r1` = 内核侧 `native_adreno_publish()` 成功、加速器服务已 register（`GpuPowerProbe.cpp:1308-1311`）。所以 `AGXAccelerator` 已发布/注册，问题在 IOGPU 找/信/加载 bundle。
- `o<opens>/<busy>/<closes>`：`AGXDeviceUserClient` 的授予打开数 / 忙 / 关闭数（driver 的 `native_adreno_publish_stats`；插件 0x4147 或 hand-off 0x4148 打开都由它计数）。`o0/0/0` = 从未有插件打开过 AGX 用户客户端（既不是被拒也不是忙）。
- `n<name_reads>`：加速器 `MetalPluginName` 属性被读次数。`12:55`：n1@52.06 → n2@80.67（WS 121 崩后新 WS 346 启动）→ n3@112?；`7035b`：n1@49.25、n1@51.28、n1@55.53、n1@73.66（首个 WS 一直活到 ~78s）；`clean-boot-union`：n1@52.9 → n2@81.9 → n3@112.3。**n 每多 1 = 又有一个 WindowServer 实例读了 MetalPluginName（每次 WS 重启 +1）**；`S` 行的 `WindowF0`（t4-invert：WindowServer 对加速器发起 **foreign type** IOServiceOpen，MACF 0）进一步说明 WS 已找到服务、在尝试拿设备，但 V2 插件从未走 0x4147 → K0/o0。
- `d<seen><alive>:<pid>/<procs>`：`adrenoprobed` 守护进程；macOS 下 addon 的 `LaunchDaemons/` 不挂载（`macos-gpu-bundles.patch` 注释），所以 `d00` 是预期的，不是故障。

### 4.2 崩溃原因：插件/设备未创建，不是 display 未附加 [强证据 + 上游记录]
- `NativeLegacyDisplay: display object not attached (kext 0)`：`NativeLegacyDisplay.cpp:4242-4257` `attachDisplayObject`：先 `OSKextLoadKextWithIdentifier("com.apple.iokit.IOGraphicsFamily")`（返回 0 = 成功，即 `kext 0`），再 `OSMetaClass::allocClassWithName("IODisplay")`；`IODisplay` 是抽象类、按名 alloc 返回 null（`verssionhack/UniXNU-liuqin` 的 host 反汇编分析：`IODisplay::MetaClass::alloc()` returns null；framebuffer 注册本身成功），于是 `attached=false` 打印该行。它发生在 ~35.8 s，**早于** WindowServer 启动（~47–49 s），旧 10:50 轮也有；`ly666hhh/Mac27-for-OPPOpad5pro` 还专门有 `0004-a840-iodisplay-attach-step.patch`，说明这是跨设备既有现象/噪音，不是 o0 的因。
- WindowServer 链：`n` 每次 +1 说明 WS 启动并读到 `MetalPluginName=NativeAdrenoMetalV2`；若 IOGPU 拒绝 bundle→无 Metal device→WS 在 `WSSystemCanCompositeWithMetal` abort（12-19 文档 L20 明说 macOS 27.3 强制 Metal；sheng run64 同）；`AMFI: Denying core dump for pid 121 (WindowServer)… Corpse allowed 1 of 5` 是 AMFI 拒绝 core（WS 无权/未开 core dump），是**结果**，不是原因。时间：12:55 WS 起 47.24 s，崩 78.85 s（~31.6 s）；`docs/DPU-PORT.md`/`check-gpu-addon-boot.py` 也把 `o>0`、`K68xx`、`R/T` 作为“插件被接受”的验收。
- **最小诊断**：`-v -uketextconsole` 已有；`debug=0x14a` 已有。AMFI 拒 core 时 `/Library/Logs/DiagnosticReports` 通常拿不到 WS report；不要为了拿 core 去加 `amfi_get_out_of_my_way=1`（AGENTS.md 硬规则禁止进公共 board.toml）。更有效的“诊断”是 E1：`gpu-bundle-system=0` 后看 `o>0`/`K` 非 0/`S` 行 `WindowP`/`R`/`T`，并观察 WS 是否 >2 分钟不再出现 `AMFI: Denying core dump`。若 E1 后 o>0 仍崩，再看 `R/T`（GPU7/8）与 `UKE GPU2: S …` 的 last selector/status、`descbytes/regionbytes`，以及是否 `handOffConsole`（`-v -uketextconsole` 是 12-19 稳定桌面的必要条件）。

---

## 5. Q5：13:51（7035b）为何没有 addon 安装日志却 `a5.0`

**结论：日志窗口丢失，安装没有跳过；`a5.0` 的 `a` = `native_gpu_addon_stage`，而它只在 `native_owner_macos_gpu_addon()` 里被置 5。** [已验证，独立复核 t6-spine]
- `native_gpu_addon_stage` 赋值点（core 当前 uke profile，`grep` 全 patches）：仅 `profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch:151`（`=1`）与 `:156`（`=5`，条件是 `vnode_lookup("/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist")` 成功）；`gpubundle-system-extensions-view.patch` 等没有其它赋值。→ `a5.0` = 该函数执行过且 Info.plist 可见，不可能是别处残留。
- 原始字节：`logs/ukelog-135158.bin` 与 `logs/ukelog-latest.bin` 中 `owner Data: GPU` / `UKE GPU addon` / `GPU bundles over` 出现次数都是 **0**；对照 `logs/ukelog-133826.bin`（13:38 轮）在 offset ~30,227 有完整三行（37.274 s），`logs/ukelog-125851.bin`（12:55）同样有（40.009 s）。
- 解码日志 `clean-boot-7035b.log`：首行 35.722 s；L263 38.029 `owner Data: App cryptex … stage 5`；L284 38.599 `load_init_program`；中间 38.03→38.60 的 0.57 s 里没有任何 addon 行；L243 还是 `system data volume mountedowner Data: firmlink …` 这种相邻拼接（记录截断）。`ukelog-135158` 是 16 KiB 记录快照：seq1 到 38.029 结束，seq2 16 KiB 尾段从 38.458 开始（t6-spine 的 `UkeLastLog.c:415-418/478-506` 取证）；10:50/12:55/13:38 的 addon 行分别在 39.3/40.009/37.274 s，正好落在 13:51 被覆盖/丢失的 16 KiB 段内。13:51 因为换 V2 重签 + 新 addon 合并后 boot 更快，安装段落在 seq1 末尾与 seq2 开头之间 → 被截掉。
- 13:51 的 `owner Data: GPU bundles over …` 行同样丢失，但内核与 payload 配置与 13:38 相同（clean 内核 default `gpu-bundle-system=1`，args 无覆盖），13:38 原始日志已证明 union 分支执行；`a5.0` 同样证明安装函数在 13:51 运行过。**所以 7035b 不是「addon 未安装」，也不是「addon 安装被跳过」。**

---

## 6. Q6：优先级实验（全部落到 `o 0→>0` + WindowServer 稳定）

### E1（P0，零内核重建，~2 min）：boot-arg `gpu-bundle-system=0`
- **改点**：payload `/EFI/UniXNU/unixnu.toml` 的 `args`（当前 1002 B；r16-uke DarwinBoot `CommandLine[1024]`，`Index >= 1023` 会在 `DarwinBoot_r16-uke.c:1093,1132-1138` 打印 `DARWINBOOT: boot args rejected at N` 并拒绝）。建议按 t6-spine：`args.replace(' bluetooth=0', '', 1) + ' gpu-bundle-system=0'`（`bluetooth=0` 本就是缺省）→ **1010 B**，或去掉 ` data-reset=1 data-fua=1`（12-19 日常稳定参数不含它们）→ 1000 B。
- **不改** kernel/ADT/trustcache/addon；用现有 `build/images-clean/payload-clean-addon-7035b.img` 改 TOML → `tools/make_vendor_boot.py STOCK_VB payload_new.img vendor_boot_new.img` → `fastboot flash vendor_boot_a`（或按 `tools/flash-clean-addon-v2-7035b.ps1` 的单刷流程）。t6-spine 报告 §6 E1 有可直接跑的 Python 片段。
- **验证指标**：
  - 成功：`owner Data: GPU bundles over /System/Library/Extensions:` 行消失；`GPUBundles stage 5, status 0, protected 36 (0)` 仍在；`UKE GPU3: M … o>0 …`；`UKE GPU4: K…` 出现 `6800 6801 6802 6810 6803`（或至少非 0 且无 `68f1/68f2/68f3`）；`UKE GPU7: R`/`UKE GPU8: T` 出现；`S` 行出现 `WindowP…`；WindowServer 启动后 **>2 分钟**无 `AMFI: Denying core dump for pid … (WindowServer)`，屏幕 handOff 到桌面。
  - 失败（仍 o0/K0）：说明 trust 拒绝不是唯一因素或 `/Library/GPUBundles` 直连模式本身也失败（12-19 已证明它可行，故更可能是别的差异：xattr/保护、trustcache、V2 版本）；转 E2。
- **代价/局限**：恢复 12-19 的 `/Library/GPUBundles` 模式后桌面应亮，但 WebKit GPU process / replayd 的 sandbox 只允许从 `/System/Library/Extensions` 映射代码（`gpubundle-system-extensions-view.patch` 1-7 行），所以 Safari/WebKit GPU 可能仍拿不到 Metal；这是后续 E3 要解决的，不要和“点亮桌面”混为一谈。

### E2（P1，回滚 V2 对照，~5 min）：9ab2d5af（或 82c2454f）+ 保持 `gpu-bundle-system=0`
- **改点**：用 field artifacts 里现成 artifact（`t5-9ab2d5af/` 或 `t5-82c2454f/`）替换 `GPUBundles/NativeAdrenoMetalV2.bundle`（保持两个 `.publish` marker 2 B），重算 V2 可执行 CDHash 并替换 trustcache 中旧 V2 条目（严格升序，`tools/make_clean_addon_v2.py` 的 `cdhash` + trustcache 重排逻辑可直接复用；`make_clean_addon_v2.py --bundle-dir <dir> --tag 9ab`）。**先确认用 9ab（与 12-19 文档一致）；82c2454f 是 12-19 23:19 commit `669407cc54` 的版本，作为第二对照。**
- **重要**：**不要只回滚 V2 而保留 default `gpu-bundle-system=1`**——9ab 与 7035 的 marker/IOGPUMetalDevice 逻辑一致，信任拒绝发生在加载前，单独回滚预期仍 o0（若真出现 o>0，则说明还有 V2 相关差异，需重新评估）。
- **预期**：E1 若已 o>0，则 E2 用于比较 o>0 后的稳定性（WS 是否还崩、R/T 是否正常）。若 E1 仍 o0 而 E2（+`=0`）o>0 → 说明是 V2/trustcache 侧问题（7035 回归或签名/trustcache 问题）；若两者都 o0 → 查 `/Library/GPUBundles` xattr/保护/直连路径。

### E3（P2，长期正确修复，内核重建）：把上游 M4.8/M4.9 `gpubundle-system-extensions-view.patch` 移植到 uke profile，保留 `gpu-bundle-system=1`
- **来源**：`UniXNU/UniXNU@main` `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/gpubundle-system-extensions-view.patch`（8493 B；含 `kern_exec.c`、`bindfs.h`、`bind_vfsops.c`、`kpi_vfs.c` 四个文件；`BINDM_INHERIT_DEVVP 0x40000000`、`bindfs_boot_lower_devvp`、`native_bindfs_boot_mount==2`、`mac_mount_label_associate` 修正），等价于 `3bdecea908` + `2e257d4c53` + `60f73051ca` + `dee112037b`（#785/#786）。
- **改点**：
  1. 在 `TongHuaQWQ/UniXNU`（或 zz324-full 用的 core）uke profile 替换 `patches/xnu-12377/gpubundle-system-extensions-view.patch` 为新版；注意新版 `native_gpubundle_system_bind` 用 `scratch + 0x400/0x440/0x540`，旧版/`uke-enable-16k-pg.patch` 的 hunk 用的是 `scratch + 0xc00` + `native_cryptex_os_bind` → 需同步调整 `uke-enable-16k-pg.patch` 的 kern_exec hunk（改 `system_view = 1` 的位置；或把默认值改由 `PE_builtin_boot_args` 提供，仿 sheng `236cf4c302`）。t6-spine/t1 已验证 26C5035r 版含 `static const char empty[]`、`uint32_t system_view = 0` 等相同上下文，但 helper 名/偏移不同，需重新对 hunk。
  2. `bindfs.h`/`bind_vfsops.c`/`kpi_vfs.c` 的 hunk 要确认 uke 内核的 bindfs 源码与 26C5035r 基线一致（`native_owner_macos_gpu_addon` 系列 patch 是否冲突）；`uke` 的 `zzy-native-gpu-addon-mount.patch` 已定义 `native_bindfs_boot_mount=1`（旧挂载），新版用值 2 标记 GPUBundles boot mount，不会冲突，但要保留其 `extern`/定义。
  3. 评审并视情况合入 PR #387（`macos-owner-root-authenticated-open.patch` 回退路径只接受自带 `mnt_devvp` 的挂载），避免 M4.8 后 union 视图文件被当 authenticated root 放行。
  4. 保留 `gpu-bundle-system=1`（可仿 sheng 放进 `PE_builtin_boot_args` 并保留显式 `=0` 覆盖，注意 ≤994/≤1023 B）。
- **验证**：重编 kernel（`core_ref` 指向改好的 core 或本地 patch），跑 E1 同套日志指标 + WebKit GPU/replayd 测试（Safari/WebKit GPU 能拿 Metal；`owner Data: GPU bundles over …` 行恢复为 `0, 0` 且 `o>0`）；对照 sheng（M4.8 后默认 1 可用）。
- **风险**：改动 XNU VFS/bindfs/sandbox 信任面较大；如果时间紧，E1 先点亮桌面，E3 作为第二轮。

### E4（P2，诊断/备选）
- 若 E1 后 `o>0` 但仍崩/花屏：比较 9ab2d5af vs 7035cd1（76 commits），重点 `5b7c5af`（v2 specialization）、`ca-triple-buffer` 默认、#140/#137；并可把 PR #102 的 NativeMetal 侧三项（`air_cache` fsync 降级、`ir3_pipeline` 单 pass、`xnu-adreno` `kIOReturnBusy` 重试）作为候选补丁（PR #102 已 closed unmerged，需手工 cherry-pick `8900afb/830f673/0ffa92e` 或重做）。
- 直接观测 trust 的调试版内核（可选）：在 `native_owner_macos_gpu_addon` 之后加 `vnode_getxattr`/`vnode_getattr` 打印 `/Library/GPUBundles/NativeAdrenoMetalV2.bundle` 的 `com.apple.rootless` 值与 `SF_RESTRICTED`；或在用户态加一个调用 `gpu_bundle_find_trusted` 的探针（参考 `yzddmr6/onepluspad-2pro-macos` `userland/metal-probe/main.m`）。仅用于确认机制，不改变 E1/E3 优先级。
- 不建议：`amfi_get_out_of_my_way=1`（违反 AGENTS.md 硬规则，且不能解决 IOGPU 信任检查）；改 `MetalPluginClassName` 为 `NativeAdrenoMetalV2Device`（已在 `GpuPowerProbe.cpp:1302` 固定 `NativeAdrenoMetalDevice`，V2 Info.plist 匹配；改错反而 abort）。

---

## 7. 附：关键文件/链接清单

- uke 12-28 默认值回归：https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/82ad1ae6fd0e80d343cfa208631693e43596c00e
- uke 12-19 16K 状态（无 gpu-bundle 改动）：commit `d95ee12c4bf34726074904141416ad0eff8689c2`；`git show` 的 `patches/exp-16k/uke-enable-16k-pg.patch` 2082 B
- 上游 M4.8/M4.9：`UniXNU/UniXNU` commits `3bdecea908`, `2e257d4c53`, `60f73051ca`, `dee112037b`；PR **#785/#786**（M4.9 fixes）
- 上游 26C5035r patch（8493 B）：https://github.com/UniXNU/UniXNU/blob/main/profiles/os/macos-27.3-26C5035r/patches/xnu-12377/gpubundle-system-extensions-view.patch
- uke fork 旧 patch（2878 B）：https://github.com/TongHuaQWQ/UniXNU/blob/macos/profiles/os/macos-27.3-uke/patches/xnu-12377/gpubundle-system-extensions-view.patch
- PR #387（open）：https://github.com/UniXNU/UniXNU/pull/387
- sheng 默认 `gpu-bundle-system=1`：`UniXNU/UniXNU-sheng` PR #159（merged 11-29）/ `236cf4c302`；`package/BootWatchdogPolicy.c`；`UniXNU/UniXNU` `docs/zh/devices/sheng.md`
- 12-19 文档：`gh-repos/UniXNU-uke-macOS/docs/BRINGUP-MACOS27-UKE-20261219.md`（§1.2、§2）；PR #1（merged 12-20）
- NativeMetal：PR #148（`pr/adreno-732-support` @ 7035cd1）；PR #102（closed unmerged，`0ffa92e`）；9ab2d5af = PR #75；82c2454f = PR #82 merge（12-19 10:37Z）
- 9ab artifact：run 50053305573（`nativemetal-ci-9ab2d5af`，12-17）artifact `macos27-native-metal-9ab2d5af`，expires 2026-12-31 20:35:34 CST；82c2454f artifact：run 50482589495 / 50505742030
- 本地证据：`artifacts/uke128-clean/extracted/{package.manifest.json,kernel.macho}`；`logs/clean-boot-1255.log` L455-458/L1148/L1424；`logs/clean-boot-7035b.log` L94/L263/L284/L939/L998/L1041/L1171；`logs/ukelog-133826.bin`（offset 30227/30292）；`logs/ukelog-135158.bin`（0 次 addon）；`logs/run52674545294-joblog.txt`（core checkout daafee3）；`gh-repos/UniXNU-uke-macOS/patches/exp-16k/uke-enable-16k-pg.patch` L100-116；`gh-repos/UniXNU-uke-macOS/package/GpuPowerProbe.cpp` L1267-1340；`gh-repos/UniXNU-uke-macOS/drivers/GopFramebuffer/NativeLegacyDisplay.cpp` L4242-4257
- 本地工具：`tools/print_args.py`；`tools/make_clean_addon_v2.py`（cdhash/trustcache/ADT/payload/vendor_boot 全流程）；`tools/make_vendor_boot.py`；`scripts/check-gpu-addon-boot.py`（心跳/标记判读）；`tools/verify_7035b.py`
