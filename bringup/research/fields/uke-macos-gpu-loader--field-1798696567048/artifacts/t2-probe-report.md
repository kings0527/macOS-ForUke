# t2-probe 报告：NativeMetal 版本回归排查、9ab2d5af 黄金产物、IOGPU 信任条件与实验清单

> 只读调查（本地仓库/日志/二进制 + GitHub API）；除向本 field 的 `artifacts/` 写入下载产物与本报告外，未修改工程文件、未刷机。
> 证据分级：**[已验证]** 本地字节/源码/日志直接证明；**[强证据]** 上游 commit/PR/另一设备实机记录；**[推断]** 逻辑推导、待实机验证。
> 与 t3-seam / t6-spine 的收敛点：根因是 12-28 板仓把 `gpu-bundle-system` 默认改成 1，而 uke 钉的 core `TongHuaQWQ/UniXNU@macos`（daafee36）仍是旧版 union 补丁；P0 = `gpu-bundle-system=0`。本报告补：NativeMetal 三版本 diff 与 PR #2 实机证据、黄金 V2 产物清单、trustcache/CDHash 事实、以及 P1/P2 的精确可执行方案。

---

## 0. TL;DR

1. **NativeMetal 9ab2d5af → cb282cfd → 7035cd1 没有 marker / macOS 工厂路径回归。** 9ab2d5af 源码已含 `nm_check_publish_marker()`（`GPUBundles/NativeAdrenoMetal.publish` + `NATIVE_ADRENO_METAL_FORCE_PUBLISH=1`）、`IOGPUMetalDevice` 子类壳与 `FD735/A732`；其二进制字符串计数与 cb282cfd 一致。**cb282cfd 在 Allenwdk/NativeMetal PR #2 里做过 uke 实机 A/B（macOS 27.3 16K，r82n 全系统 Geekbench 6 Metal 10,561、WindowServer idle 2.9% CPU）**，因此 cb282cfd 本身不是“必崩”版本；第一因仍是内核默认 `gpu-bundle-system=1`（插件从未被加载：o0/K0）。
2. **12-19 黄金 V2（9ab2d5af）现成 artifact 已下载并落入本 field artifacts**：`artifacts/t2-9ab/9ab2d5af/`（CDHash `147baa40391b3ca0b96ceac30a1a7ec67b92be52`，sha256 `51f33d0e…`，15,678,112 B）；同时备份 `82c2454f`（12-19 11:36，CDHash `9864d72a…`）与 `82c2454f-pr81`（12-19 15:35，CDHash `bde14ffc…`），二者 2027-01-02 才过期。9ab artifact 原定 **2026-12-31 20:35 CST 过期**，已本地保存。
3. **`gpu-bundle-system=1` 在旧 core 上必失败**：clean 内核 = `TongHuaQWQ/UniXNU@macos` daafee36（12-06）的 49 行旧 `gpubundle-system-extensions-view.patch`（无上游 11-28 M4.8/M4.9 的 bindfs `BINDM_INHERIT_DEVVP`/mount-label 修复）+ 板仓 12-28 默认 1。老 core 仓库里搜不到 `BINDM_INHERIT_DEVVP`/`native_gpubundle_system_bind`；上游 main 补丁头注释明确 union 要靠 M4.8/M4.9 才过 rootless 检查。这与 `sheng.md:552,1056` 的 run64 记录（`gpu-bundle-system=1` → IOGPU 拒绝插件 → WindowServer abort in `WSSystemCanCompositeWithMetal`）逐字对上。
4. **上游真正解决 WebKit.GPU/replayd sandbox 的方案不是 gpu-bundle-system=1**，而是 `macos-gpu-bundles-sandbox-map.patch`（upstream main 自 f7ea553b，12-17）：保持 bundle 在 `/Library/GPUBundles`，让 WebKit.GPU/replayd/talagentd 只读打开 + 非共享写 mmap。**clean 内核未包含它**（二进制 `gpu-bundle-mmap` 计数 = 0）。所以 E1 后桌面应能点亮；Safari/WebKit GPU 可能仍被 `file-map-executable` 拒绝，需 P2 回移该补丁。
5. **实验排序**：E1 `gpu-bundle-system=0`（只改 1 个 boot-arg，不重编）→ 若 o 仍 0，E2 换 9ab2d5af 黄金 V2（`make_clean_addon_v2.py` 自动把 tc 中 oldV2 `bcb527c1…` 换成 `147baa40…` 并段内排序）→ E2b 82c2454f/PR81 做二分 → E3 板仓去掉 default-1（或 board.toml 固化 `gpu-bundle-system=0`）→ E4 回移 sandbox-map 补丁。**不要把 hint 里的 `gpu-bundle-system=1` 当修复：当前 clean 内核已经默认 1，它正是故障条件。**

---

## 1. Q2：NativeMetal 版本 diff 与 9ab2d5af 黄金产物

### 1.1 版本谱系（GitHub API 已核对）

| 版本 | 仓库/分支/PR | 日期 | 说明 |
|---|---|---|---|
| `9ab2d5af` | `UniXNU/NativeMetal` main，Merge PR #75（`pr/desktop-120hz-ws-async-and-small-heap-tile63`） | 2026-12-16 | 12-19 BRINGUP 成功记录里的 V2。12-17 旧 workflow 在其上叠加 `.github/patches/a732-on-9ab2d5af.patch` 构建 |
| `cb282cfd` | `Allenwdk/NativeMetal` PR **#2**（head `feat/uke-a732-v3-vsc-gmem` → base `feat/a735-bringup`，open） | 2026-12-27 | A732 五点优化 + v2 specialization + HW-VSC/Binning VS/Empty-Tile Skip；**PR body 有 uke 实机 A/B**。与 9ab 差 53 commits / 49 files，`.mm` +5616/−943 |
| `82c2454f` | `UniXNU/NativeMetal` main，PR #82（UBWC 4.0 scanout）merge | 2026-12-19 10:37 UTC | 12-19 晚间构建；`82c2454f + PR#81(7079ab9f) + A732 patch` 另有一个 artifact（`82c-pr81`，CDHash `bde14ffc…`） |
| `7035cd1` | `TongHuaQWQ/NativeMetal` `pr/adreno-732-support`，A732 specialization **rebase 到 `19d7e705`**（main 12-27）后的 11 连提交（`f1a97325`…`7035cd1`） | 2026-12-28 05:02 UTC | uke 仓 12-29 `18024cde` 钉到它 + PR #102 Mesa patch。**与 cb282cfd 已分叉**：GitHub compare `cb282cfd...7035cd1` = ahead 35 / behind 12 / 38 files |

**关键源码结论 [已验证]**：
- `nm_check_publish_marker()` 在 9ab2d5af（`.mm:1527-1543`）与 cb282cfd（`.mm:1718-1740`）逻辑**逐行相同**：`dladdr` 自身 → `Contents/MacOS` 上溯 3 层到 `.../GPUBundles` → `access(.../GPUBundles/NativeAdrenoMetal.publish, F_OK)` → 失败再读 `NATIVE_ADRENO_METAL_FORCE_PUBLISH=1`。9ab 二进制里三串均存在：`NativeAdrenoMetal.publish`=1、`GPUBundles`=1、`NATIVE_ADRENO_METAL_FORCE_PUBLISH`=1、`IOGPUMetalDevice`=5、`NativeAdrenoMetalDevice`=3、`FD735`=1。→ **marker 检查不是 9ab→cb282cfd 的新增回归**。
- macOS 工厂路径相同：9ab（`.mm:43617-43650`）与 cb282cfd（`.mm:48215-48245`）的 `NativeAdrenoMetalDevice -initWithAcceleratorPort:` 都是 `keptShells` 保活 → `if (!port || !nm_check_publish_marker()) return nil;` → `NMV2DeviceState` → 动态子类 `NMV2MetalDevice`；cb282cfd 仅把 `keptShells` 包进 `#if TARGET_OS_OSX`，iOS 走 `[super init]`。macOS 行为不变。
- `Info.plist` 三者一致：`CFBundleExecutable=NativeAdrenoMetalV2`、`NSPrincipalClass=NativeAdrenoMetalDevice`、`LSMinimumSystemVersion=15.0`；`gpu-build.json` `target=arm64e-apple-macos15.0`、`chip_id=0x43030b00`。9ab 构建用 rust 1.98.0 / Mesa 85fda3b3，cb282cfd/7035 用 rust 1.100.1（Mesa 同为 85fda3b3）。
- **cb282cfd 的实机验证 [强证据]**：Allenwdk/NativeMetal PR #2 body 写明 "Real-device interleaved A/B on Xiaomi Pad 7 (uke, SM7675 / Adreno 732, macOS 27.3 26C5035r 16K)"，帧率提升（3-MRT G-Buffer 1,299.5→2,044.3 fps；sparse 16-draw 4,041.1→5,573.3 fps），"Full-system r82n verification: Geekbench 6 Metal 10,561 …, WindowServer idle 2.9% CPU, disp_rej rej=0, ubwc_diag errs=0"。PR 创建于 12-28 05:00 UTC，测试内核应早于/不晚于 12-28 default-1 改动（[推断]，PR 未写 kernel commit）。→ 它证明 **cb282cfd + 正确内核配置能让 WindowServer 正常跑**，当前 o0 不能用“cb282cfd 天生不行”解释。

### 1.2 现成 V2 artifact 清单（已下载到本 field artifacts）

| 本地产物（相对 `artifacts/`） | V2 commit | V2 大小 | CDHash | sha256（前 16） | 来源 run / artifact |
|---|---|---|---|---|---|
| `t2-9ab/9ab2d5af/`（`t5-9ab2d5af/` 同物） | `9ab2d5af` + a732-on-9ab patch | 15,678,112 | `147baa40391b3ca0b96ceac30a1a7ec67b92be52` | `51f33d0e59497a33` | run **50053305573**（12-17，分支 `nativemetal-ci-9ab2d5af`），artifact `macos27-native-metal-9ab2d5af`，3,393,156 B；原定 12-31 20:35 CST 过期 |
| `t2-9ab/82c2454f/`（`t5-82c2454f/` 同物） | `82c2454f`（PR#78–#82）+ A732 patch | 15,898,112 | `9864d72af4e811c71e9150e9112b611a3b17a348` | `46b55ed8fc09c55f` | run **50482589495**（12-19 11:36 UTC），artifact `macos27-native-metal-82c2454f`；2027-01-02 过期 |
| `t2-9ab/82c-pr81/` | `82c2454f` + PR#81（`7079ab9f`）+ A732 | 15,949,024 | `bde14ffc0d632eb8151aa9ad7c17b04a9124c20a` | `d207a00896e44064` | run **50505742030**（12-19 15:35 UTC），artifact `macos27-native-metal-82c2454f-pr81`；2027-01-02 过期 |
| `artifacts/nmv2/`（本地已有） | `cb282cfd`（12-29 构建） | 16,102,976 | `62d2fdf777664a902a27838e32504ba664366cb2` | `f290dd752425968a` | 12-29 build-nativemetal-v2 |
| 旧 addon 内 V2（`build/addon-merge-7035b/old.gpuaddon`） | `cb282cfd`（12-28 构建） | 16,197,056 | `bcb527c1b45a5f9a31745023f369f315403936d7` | `f88c8f46f79730a7` | 12:55/13:38 轮实际用的旧 addon；`gpu-build.json` commit cb282cfd |
| `artifacts/nmv2-7035/` | `7035cd1`（未重签 bundle / 仅 exe 签） | 16,374,976 | `7154334a38019f7e422f31c5af1e600f26690c34` | `286e9dba509d3562` | 12-29 构建 |
| `artifacts/nmv2-7035b/` | `7035cd1`（完整 bundle 重签） | 16,470,624 | `cfa6cee8131cd73177f6440c4d02823182e6243f` | `32e98ce6bcbc4566` | 12-31 构建；13:51 轮用 |

- 9ab artifact 由旧 `.github/workflows/build-macos27-native-metal.yml` @`c875c184` 构建：`UniXNU/NativeMetal@9ab2d5af` → `git apply .github/patches/a732-on-9ab2d5af.patch` → Mesa pin `85fda3b3`（含旧 `ir3_sched.c` patch）→ `rust-pac-rewrite.py` → `codesign --force --sign - --pagesize 4096 --identifier …` → 打包并生成 `trust.json`（CDHash/sha256 与上表一致，已本地复算）。**它是 12-17 为 12-19 点亮准备的那颗黄金 V2 的最直接候选**（BRINGUP 文档写明 V2=9ab2d5af；19 文件 addon 未留档，但 addon 布局可由 30 文件旧 addon 去掉 BT/absentd 等 9 项 + 2 个 LaunchDaemons 复现）。
- **使用 9ab bundle 前建议在 macOS/CI 上 `codesign --verify --strict` 一次**；旧 workflow 的签名顺序若与 7035 一样存在“先签 exe 后写 plist”风险，则按 7035b 的做法对完整 bundle 重签（`codesign --force --sign - --pagesize 4096 --identifier org.unixnu.NativeAdrenoMetalV2 NativeAdrenoMetalV2.bundle`），CDHash 会变，需以重签后的 CDHash 替换 trustcache。若 `--verify --strict` 通过则直接用 `147baa40…`。

---

## 2. Q3：IOGPU 加载路径、rootless 条件，以及为什么 default-1 在这颗内核上必失败

### 2.1 加载与信任条件（[已验证] 源码/上游补丁 + [强证据] 跨设备记录）

- `+[IOGPUMetalDevice registerAcceleratorService:]` 读加速器的 `MetalPluginName`（本机 `NativeAdrenoMetalV2`）与 `MetalPluginClassName`（本机固定 `NativeAdrenoMetalDevice`），在 **`/Library/GPUBundles/<MetalPluginName>.bundle`**、其次 `/System/Library/Extensions` 找 bundle；`libsystem_sandbox::gpu_bundle_find_trusted` → `rootless_check_trusted_class(bundle, "KernelExtensionManagement")`。
- SIP 开启且根卷无 Apple seal 时，Data 卷上的 bundle 必须：
  1. 文件与每一级目录带 xattr `com.apple.rootless=KernelExtensionManagement`，且
  2. 带 `SF_RESTRICTED` 标志，让只有该 storage class 的写入者能改它（即 kmutil 安装 kext 的形态）。
- 内核补丁 `macos-gpu-bundles.patch`（core `daafee3` 与 upstream main 同义）在 `native_owner_macos_gpu_addon()` 里给 `GPUBundles/` 下每个文件及目录设 xattr+SF_RESTRICTED；12:55/13:38 日志 `protected 36 (0)` 表示 36 项全部成功、0 失败。**`/Library/GPUBundles` 路径本身在 12-19 成功内核里就存在**（该补丁 11-10 已入库），不是 12-30 才加的。
- **12-19 成功内核**：uke 仓 `d95ee12c` 的 `patches/exp-16k/uke-enable-16k-pg.patch` 只有 47 行（无 gpu-bundle 段）→ 上游 core 补丁默认 `system_view=0` → 插件直写 `/Library/GPUBundles` → rootless 检查通过 → IOGPU 接受 → WindowServer 拿到 Metal。

### 2.2 为什么 clean 12-30 内核的 union 一定不可信（[已验证]）

- `gpu-bundle-system=1` 分支：`bindfs` 把 Data 的 `/Library/GPUBundles` 以 `MNT_UNION` 挂到 `/System/Library/Extensions`，并用空目录 `/private/var/ngpu/no-bundles` cover `/Library/GPUBundles`；打印 `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`（仅此分支打印）。
- 旧 core `daafee3` 的 `gpubundle-system-extensions-view.patch` 只有 **49 行**，用 `native_cryptex_os_bind(..., MNT_UNION)`；在 `gh-repos/UniXNU-core` 全仓搜索 `BINDM_INHERIT_DEVVP|native_gpubundle_system_bind|_hook_mount_label_associate` **均不存在**（只有无关 `mockfs` 的 `mnt_devvp`）。
- 上游 main 的同一补丁（已用 API 取回，文件头 9-20 行）写明：bindfs 的 `vfs_mntlabel(mp)->rootless_protection` 只有在 M4.8/M4.9 修复后（仅对 `/Library/GPUBundles → /System/Library/Extensions` 的 boot mount 设 `BINDM_INHERIT_DEVVP`、`bind_vfsops.c:289` 传 `mp` 为 x1）才会被 Sandbox 记为受保护；否则为 0 → UNTRUSTED。它由 11-28 的 `3bdecea9`/`2e257d4c`/`60f73051`/`dee11203` 修复，uke 钉的 core 没有。
- 于是 clean 内核（旧 core + 板仓 12-28 `82ad1ae6` 把默认改成 1）在 `system_view=1` 下：`/Library/GPUBundles` 被空目录盖住，`/System/Library/Extensions` union 里的 bundle 因 mount rootless 标记为 0 被 IOGPU 拒绝 → **o0**。
- 实机记录完全吻合：`gh-repos/UniXNU-core/docs/devices/sheng.md:552`："gpu-bundle-system=1 is off: with the plugin only under /System/Library/Extensions IOGPU refuses it and WindowServer gets no Metal device."；`:1056`："gpu-bundle-system=1 (…union over /System/Library/Extensions, /Library/GPUBundles covered) left WindowServer without a Metal device: IOGPU's trusted-bundle check refuses the plugin there, WindowServer aborted in WSSystemCanCompositeWithMetal (run64). It stays off."（sheng 用的是**修好的**新 core，union 仍失败；uke 用旧 core 更不可能通过。）
- 日志直接证据：`logs/clean-boot-1255.log:455-458`（12:55）依次为 `UKE GPU addon: stage=0 files=30 bytes=30 error=0` → `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0` → `GPU shader cache … step 4, 0` → `owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)`；随后 `:1148` `UKE GPU3: M a5.0/0.ffffffff k0 s5/0 r1 o0/0/0 n1`。13:38/11:37 原始 `ukelog-133826.bin`/`ukelog-113523.bin` 同样有 union 行 + `o0`。**所有失败轮都是 default-1 内核；没有任何一轮用过 `gpu-bundle-system=0`。**

### 2.3 上游真正路径：`/Library/GPUBundles` + sandbox-map 补丁（不是 gpu-bundle-system=1）

- 上游 main 的 `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/macos-gpu-bundles-sandbox-map.patch`（commit `f7ea553b`，12-17；本机 core 无）头注释：
  > IOGPU's gpu_bundle_find_trusted loads `<MetalPluginName>.bundle` from `/Library/GPUBundles` (a firmlink into the Data volume protected with com.apple.rootless = KernelExtensionManagement and SF_RESTRICTED; **showing the bundle under /System/Library/Extensions fails IOGPU's unsealed-root check**). Sandboxed helpers such as com.apple.WebKit.GPU and replayd restrict file-map-executable to /System/Library/Extensions… Under XNU_TARGET_OS_OSX, strictly read-only open/access/readdir and non-shared-writable mmap of root-owned, SF_RESTRICTED vnodes under /Library/GPUBundles skip only the Sandbox policy while AMFI … still enforce full validation and maxprot retains VM_PROT_EXECUTE.
- 结论：**保留 bundle 在 `/Library/GPUBundles`（gpu-bundle-system 默认 0）**，再让 WebKit.GPU/replayd/talagentd 从该路径只读/映射，才是上游 12-17 之后的方案。clean 内核二进制 `gpu-bundle-mmap` 计数 0 → 未含该补丁。
- 所以 E1（`gpu-bundle-system=0`）后：WindowServer（非这些 sandbox）应直接成功 → 桌面点亮；Safari/WebKit GPU 可能仍被 `Sandbox: com.apple.WebKit.GPU deny file-map-executable` 挡住，需要回移 sandbox-map 补丁（P2，不是点亮桌面的前置）。
- 上游 open PR **UniXNU/UniXNU#387**（12-18，zjpyb）是 union 视图的安全加固：`gpu-bundle-system=1` 视图内文件被 owner authenticated-open 回退误当“已校验根卷文件”，修法为回退只接受自身带设备的挂载（`mp->mnt_devvp`）。只在 union 启用时相关；E1 后不适用，不影响 o>0。

### 2.4 运行时如何验证“bundle 被接受”

- 最直接：心跳 `M … o>0` 且 `K` 非 0（`o` = type 0x4147 插件打开成功数；`K` = 插件 marker 进度；`K0` = 插件代码从未执行）。见 t6 报告 §2 与 `drivers/Adreno740/NativeAdrenoPublish.cpp:2071-2250`。
- 内核日志：E1 后 `owner Data: GPU bundles over …` 行应**消失**；`owner Data: GPU shader cache /private/var/tmp/NativeAdrenoMetal.cache shown at /Library/GPUBundles/NativeAdrenoMetal.cache: step 4, 0` 应仍在（covered=false 路径）；`owner Data: GPU addon … protected 36 (0)` 仍在。
- 若有 macOS shell（SSH/串口）：`ls -lO /Library/GPUBundles/NativeAdrenoMetal.bundle` 应见 `restricted`；`xattr -p com.apple.rootless /Library/GPUBundles/NativeAdrenoMetal.bundle` 应为 `KernelExtensionManagement`；`ls /Library/GPUBundles` 应见 `NativeAdrenoMetal.publish`/`NativeAdrenoMetalV2.publish` 与 bundle（E1 后不再被空目录覆盖）。`kmutil` 不可用（1255 日志：`AppleImage4: caller not entitled: kmutil.184`）。
- `codesign -dv --verbose=4` 可核对 `CDHash=…` 与 tc/trust.json 一致；AMFI 拒绝应表现为 start 时被杀（`Killed: 9` 或 `AMFI` 拒绝），而非当前“插件从未开始”（K0/o0）。

---

## 3. Q1：上游 issue/PR/commit 检索结果（12-19 之后 + 相关旧修复）

| 项 | 链接 | 状态/日期 | 与本问题的关系 |
|---|---|---|---|
| 板仓 default-1 回归 | https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/82ad1ae6fd0e80d343cfa208631693e43596c00e | 12-28 04:58 UTC | 把 `uke-enable-16k-pg.patch` 从 `uint32_t system_view = 0; if(... PE_parse_boot_argn(...) && ==1)` 改成 `uint32_t system_view = 1; PE_parse_boot_argn(...); if (... && system_view == 1)`；文件头加 `Default gpu-bundle-system=1 so WebKit GPU process / replayd map Metal bundle`。后续 `4bf06cc333`、`zz324-full a5d2a8e` 保留 |
| 12-19 无 override 状态 | https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/d95ee12c4bf34726074904141416ad0eff8689c2 | 12-19 15:10 UTC | `uke-enable-16k-pg.patch` 47 行，无 gpu-bundle 段 → 默认 0 → 12-19 成功 |
| 旧 core pin | `TongHuaQWQ/UniXNU` branch `macos` @ `daafee36`（当前 head 仍 12-06） | 12-06 | 49 行旧 `gpubundle-system-extensions-view.patch`；无 M4.8/M4.9 bindfs devvp 修复；zz324 clean workflow 默认 core_repository=`TongHuaQWQ/UniXNU`, core_ref=`macos` |
| 上游 union 修复（未进 uke core） | `UniXNU/UniXNU@main` `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/gpubundle-system-extensions-view.patch` | 11-28（`3bdecea9`→`dee11203`） | `BINDM_INHERIT_DEVVP` + `native_gpubundle_system_bind`；修好 union mount rootless 继承 |
| 上游 sandbox-map（未进 uke core） | 同上目录 `macos-gpu-bundles-sandbox-map.patch`，commit `f7ea553b` | 12-17 | `/Library/GPUBundles` 直读/mmap 放行 WebKit.GPU/replayd/talagentd；替代 gpu-bundle-system=1 |
| PR #387（open，安全加固） | https://github.com/UniXNU/UniXNU/pull/387 | 12-18 | union 视图文件被 authenticated-open 回退误放行；修 `mp->mnt_devvp`；union 关闭时不需要 |
| PR #326（open） | https://github.com/UniXNU/UniXNU/pull/326 | 11-26 | 图形交接清 GOP framebuffer（`dc zva` alignment fault）；与本 o0 无关 |
| PR #332（closed） | https://github.com/UniXNU/UniXNU/pull/332 | 11-29 | 120Hz/Turnip/Metal + rootless/component pins 背景 |
| Allenwdk/UniXNU-uke PR #12（open） | https://github.com/Allenwdk/UniXNU-uke/pull/12 | 12-07 | `MetalPluginClassName` 在 macOS 必须是 `NativeAdrenoMetalDevice`（V2 只在 iOS 改名）；**uke 现行 `GpuPowerProbe.cpp:1302` 已固定为 `NativeAdrenoMetalDevice`，clean 内核字符串 `NativeAdrenoMetalV2Device`=0、`NativeAdrenoMetalDevice`=1 → 已排除** |
| Allenwdk/NativeMetal PR #2（open） | https://github.com/Allenwdk/NativeMetal/pull/2 | 12-28 | cb282cfd；**uke 实机 A/B 通过，Geekbench Metal 10,561，WindowServer idle 2.9% CPU**；说明 cb282cfd 非第一因 |
| sheng 实机 run64 记录 | 本地 `gh-repos/UniXNU-core/docs/devices/sheng.md:552,1056` | 旧记录 | `gpu-bundle-system=1` → IOGPU 拒绝插件 → WindowServer abort in `WSSystemCanCompositeWithMetal`；所以 sheng 保持 off |
| 上游 issue 检索 | repo 范围搜索 `gpu-bundle / WindowServer / display object / registerAccelerator / MetalPlugin / rootless / publish marker / gpu addon` | 12-31 | 未发现针对 uke macOS 27.3 `o0`/崩溃循环的独立 issue；最贴近的是上面 PR #387、#12、#2 与 sheng run64。`display object not attached` 命中 #273/#130（本地 NativeLegacyDisplay 告警见 §4） |

---

## 4. Q4/Q5 补充：o0/n、display 告警、a5.0 与日志丢失

（与 t6-spine/t3-seam 结论一致，这里只列我独立核对到的字节与行号。）

- **o0 是“插件从未被加载/打开”，不是 display 未附加**：`o`=`type==0x4147` 插件打开成功数；`n`=`MetalPluginName` 属性读次数（每轮 WindowServer 启动 +1：7035b n1@49.25→n2@77.71→n3@108.23→n4@138.57；WS corpse 75.79/106.63/137.31/168.29，约 30.8 s 一次）；`K0`、`S WindowF0`（WindowServer foreign type open 被驱动按设计拒绝）、`k0`=IOGraphicsFamily kext load 成功（非 IOGPU）、`s5/0 r1`=publish 成功已注册、`a5.0/0.ffffffff`=addon stage 5/status 0。
- `NativeLegacyDisplay: display object not attached (kext 0)`：`drivers/GopFramebuffer/NativeLegacyDisplay.cpp:4242-4257` 的异步 `IODisplay` 探测告警；发生在 35.8 s（WindowServer 约 46–49 s 才启动），文本控制台/DPU scanout 不受影响，12-19 成功前的工作状态同样有。**良性，不作为 o0 归因**。
- **a5.0 的 a** = `native_gpu_addon_stage`（不是 AGX/adreno 版本），唯一写 5 的路径是 `native_owner_macos_gpu_addon()` 在 `/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist` 探测成功后（`macos-gpu-bundles.patch:150-157`）。→ 7035b 的 `M a5.0` 证明 addon 安装/probe 跑了；缺的三行是 `UkeLastLog` 只存 msg buffer 尾部 16,352 B 的快照盲区（t6 报告 §1.3 原始字节证明：seq1 止于 38.029，seq2 起于 38.458，addon 安装窗口 38.03–38.46 被挤出；1255 的安装发生在 40.0 落在窗口内才可见）。**7035b 不是安装被跳过。**
- **AMFI: Denying core dump** 是 WindowServer abort 的结果，不是原因；core report 当前拿不到（无 SSH；`/Library/Logs/DiagnosticReports` 在 Data 内；`kmutil` 被 AppleImage4 entitlement 拒）。最小判据就是 `o>0/K>0` 与 union 行是否消失。

---

## 5. Q6：按优先级排序的可执行实验

> 工作目录 `D:\mipad`；当前设备可刷（fastboot）。所有命令仅建议，未由本 tentacle 执行。

### E1（P0，必需，先做）：boot-arg `gpu-bundle-system=0`，不重编内核

- **修改点**：`build/images-clean/payload-clean-addon-7035b.img` 的 `/EFI/UniXNU/unixnu.toml` args 中，把 ` bluetooth=0` 替换为 ` gpu-bundle-system=0`（1002→约 1010–1011 B；r16-uke DarwinBoot `CommandLine[1024]` 上限 1023 B，仍可；更稳可同时删 ` data-fua=1` → 约 1000 B）。`PE_parse_boot_argn` 无条件解析，`=0` 会覆盖 `system_view = 1` 默认值 → 不进 union/cover 分支。
- **做法（Python + pyfatfs，读改写 TOML 后重打包）**：
  ```powershell
  $py = @'
  import sys, tomllib
  from pathlib import Path
  sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
  from pyfatfs.PyFatFS import PyFatFS
  src = Path(r'D:\mipad\build\images-clean\payload-clean-addon-7035b.img')
  dst = Path(r'D:\mipad\build\images-clean\payload-clean-addon-g0.img')
  fs = PyFatFS(str(src), read_only=True); raw = fs.readbytes('/EFI/UniXNU/unixnu.toml'); fs.close()
  t = tomllib.loads(raw.decode()); a = t['entry'][0]['args']
  new = a.replace(' bluetooth=0', ' gpu-bundle-system=0')
  assert new != a and len(new.encode()) <= 1023, len(new.encode())
  body = raw.decode().replace(a, new)
  tomllib.loads(body)
  import shutil; shutil.copyfile(src, dst)
  fs = PyFatFS(str(dst), read_only=False); fs.remove('/EFI/UniXNU/unixnu.toml'); fs.writebytes('/EFI/UniXNU/unixnu.toml', body.encode()); fs.close()
  print('args bytes', len(new.encode()), 'tokens', len(new.split()))
  '@
  $py | python -
  python tools\make_vendor_boot.py D:\uke-dump\stock\vendor_boot_a.img build\images-clean\payload-clean-addon-g0.img build\images-clean\vendor_boot-clean-addon-g0.img
  ```
  然后按 `tools/flash-clean-addon-v2-7035b.ps1` 的流程刷 `boot_a`=`build/images-16k/boot-props-avb-16k-r16.img`、`vendor_boot_a`=新 `vendor_boot-clean-addon-g0.img`、`recovery_a`←stock、misc 清、`set_active a`、reboot。`data-reset=1 data-fua=1` 可保留（首启重建 Data 并重装 addon），也可删掉减少字节（Data 已持久化）。
- **验证指标**：启动日志中 `owner Data: GPU bundles over /System/Library/Extensions…` **消失**；`owner Data: GPU shader cache … step 4, 0` 仍在；`M a5.0 … o>0`（`o1`+）、`K` 非 0（`K1`…）；`AMFI: Denying core dump for pid … (WindowServer)` 循环消失（等待 ≥60 s，至少过 2 个原 30.8 s 周期），屏幕出桌面/首帧。
- **若失败判读**：union 行仍在 → TOML 未生效/boot-arg 写错；union 行消失但 o 仍 0 → 转 E2，并看是否有 `AMFI` 拒绝/`Killed`（签名/trustcache）或 `S` 行仍有 `WindowF0`。

### E2（P1，E1 后 o 仍 0）：回退 9ab2d5af 黄金 V2

- 用 `tools/make_clean_addon_v2.py` 以黄金 bundle 重建 addon+trustcache（脚本会把 old addon 的 `bcb527c1…` 换成 `147baa40…`，并在其 segment 内按 20 B 严格升序排序、按 ValidTrustCaches 校验）：
  ```powershell
  python tools\make_clean_addon_v2.py --bundle-dir .pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t2-9ab\9ab2d5af --tag 9ab-g0
  ```
  产出 `build/images-clean/payload-clean-addon-9ab-g0.img` + `vendor_boot-clean-addon-9ab-g0.img`；若 bundle `codesign --verify --strict` 失败，先在 macOS/CI 完整重签 bundle，重跑脚本（CDHash 以重签后为准，脚本会自动替换并排序）。随后按 E1 的方式给该 payload 的 TOML 加 `gpu-bundle-system=0` 再 `make_vendor_boot.py`、刷机。
- **验证指标**：同 E1；预期最接近 12-19 黄金组合（9ab2d5af + rootless `/Library/GPUBundles` 直读 + 默认 0）。

### E2b（P1，若需二分 9ab→cb282cfd）：82c2454f / 82c2454f-pr81

- 12-19 11:36 的 `82c2454f`（CDHash `9864d72a…`）与 15:35 的 `82c2454f+PR#81`（`bde14ffc…`）在 `artifacts/t2-9ab/`，原 artifact 2027-01-02 到期。分别用 `make_clean_addon_v2.py --bundle-dir …\82c2454f --tag 82c-g0` / `…\82c-pr81 --tag pr81-g0`，同样加 `gpu-bundle-system=0` 测试。若 82c 通过而 cb282cfd 不通过，则回归窗口缩到 12-19→12-27 的 53 commits（重点 A732 specialization `742852ba`/`211c5f87`/`cb282cfd` + iOS 改动，但 PR #2 实机已证 cb282cfd 可行，故先怀疑内核/构建差异）。

### E3（P2，持久修复，改源码重编）：去掉板仓 default-1，恢复上游默认 0

- 修改 `TongHuaQWQ/UniXNU-uke-macOS`（及 zz324/fork）`patches/exp-16k/uke-enable-16k-pg.patch` 的 gpu-bundle hunk 回到上游语义：`uint32_t system_view = 0; if (native_gpu_addon_stage == 5 && PE_parse_boot_argn("gpu-bundle-system", &system_view, sizeof(system_view)) && system_view == 1) {`（即 revert 82ad1ae6 中此改动；保留 16K 其它 hunk）。更省事的等价做法：在 `board.toml` `[payload].kernel_args` 追加 `gpu-bundle-system=0`（仅当 TOML args 总长 ≤1023 B；目前 1002 B，再加 21 B + 空格需同时删 `bluetooth=0`/`data-fua=1` 之类）。
- 重新构建 clean 内核并沿用现有 addon 流程；验证：所有轮默认无 union 行、o>0；再考虑 P2 的 sandbox-map 回移。**不要改成 gpu-bundle-system=1。**

### E4（P2，桌面点亮后做）：回移上游 `macos-gpu-bundles-sandbox-map.patch`

- 把 `UniXNU/UniXNU@main`（`f7ea553b` 起）的 `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/macos-gpu-bundles-sandbox-map.patch` 适配进 uke core series（或升级 core pin 到含它的 main；但升级 core 会带入大量其它变更，且需同时撤掉板仓 default-1）。目的：让 `com.apple.WebKit.GPU`、`replayd`、`talagentd` 对 `/Library/GPUBundles` 下 root-owned、SF_RESTRICTED 文件只读 open/readdir 与非共享写 mmap 放行（AMFI 仍全量校验）。
- 验证指标：`o>0` 桌面稳定后，启动 Safari/WebKit GPU 进程不再出现 `Sandbox: com.apple.WebKit.GPU deny file-map-executable /Library/GPUBundles/...`，Safari 能渲染；`sysctl`/日志无新 panic。若仅要桌面，可先不做。

### E5（P3，低优先）：复现 19 文件 addon / 检查 golden 签名

- 19 文件 = 30 文件旧 addon 去掉 `Library/LaunchDaemons/` 2 项与 BT/absentd/User Template 7 项（索引 12,13,21–29），只留 V1 bundle(5)+Shader Cache.app(5)+LaunchAgent(1)+bootshim(1)+test(1)+markers(2)+V2 bundle(4)=19。没有证据表明多出的 11 个文件影响 o；仅在 E1/E2 均失败且怀疑 addon 内容时做。

### E6（P3）：若坚持 union 方案

- 回移上游 M4.8/M4.9 `bindfs` devvp/mount-label 修复（`3bdecea9`…`dee11203` 对应的 `gpubundle-system-extensions-view.patch` + `bindfs` 支持），或把 core pin 切到已含修复的 `UniXNU/UniXNU@main`；并 cherry-pick PR #387 的 authenticated-open 加固。成本远高于 E1/E4，不推荐作为第一步。

---

## 6. 证据索引（便于复核）

- 板仓 patch：`gh-repos/UniXNU-uke-macOS/patches/exp-16k/uke-enable-16k-pg.patch:6,108-114`；`gh-repos/zz324-full/patches/exp-16k/uke-enable-16k-pg.patch` 同。
- core 旧补丁：`gh-repos/UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu-12377/gpubundle-system-extensions-view.patch`（2,878 B / 49 行）；`macos-gpu-bundles.patch:1-6,17-23,150-157`；`docs/devices/sheng.md:552,1056`。
- 上游 main：`UniXNU/UniXNU` `profiles/os/macos-27.3-26C5035r/patches/xnu-12377/{gpubundle-system-extensions-view,macos-gpu-bundles-sandbox-map,macos-gpu-bundles}.patch`（GitHub API 取回核对）。
- 日志：`logs/clean-boot-1255.log:455-458,1148`；`logs/ukelog-133826.bin` / `ukelog-113523.bin`（同 union 行 + o0）；`logs/clean-boot-7035b.log:939`（a5.0）与 `:1210`（AMFI WS corpse 75.790）。
- NativeMetal 源码：`artifacts/nativemetal-src/NativeMetal-cb282cfd.../objc/NativeAdrenoMetalV2/NativeAdrenoMetalV2.mm:1718-1740,48215-48245`；9ab 快照（临时目录 `%TEMP%\nm-9ab\NativeMetal-9ab2d5af.../NativeAdrenoMetalV2.mm:1527-1543,43617-43650`；另 t1-scout 已存 `artifacts/t1-scout/NativeAdrenoMetalV2-{9ab2d5af,cb282cfd,7035cd1}.mm`）。
- 产物与 CDHash：本报告 §1.2；本地复算脚本与结果一致（9ab `147baa40…`、82c `9864d72a…`、pr81 `bde14ffc…`、7035 `7154334a…`、7035b `cfa6cee8…`、old addon V2 `bcb527c1…`）。
- trustcache 事实：clean `artifacts/uke128-clean/extracted/payload.img` tc 451,264 B，无任何 V2 CDHash；old `build/images-16k-ufslog/.../payload.img` tc 451,556 B 含 `bcb527c1…`；`build/images-clean/payload-clean-addon-7035b.img` tc 含 `cfa6cee8…`；`make_clean_addon_v2.py:110-163` 负责替换 + 段内严格升序校验。
