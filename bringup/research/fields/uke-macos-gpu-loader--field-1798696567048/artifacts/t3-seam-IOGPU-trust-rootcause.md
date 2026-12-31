# t3-seam: IOGPU 信任检查接缝 → o0 / WindowServer 循环的根因链

> 结论等级：**代码 + 二进制 + 提交历史 + 外部实机记录四重证据**（未在本机实机验证；实机验证步骤见 §4）。
> 一句话：**12-19 成功的“gpu-bundle-system 默认关（直写 `/Library/GPUBundles` + rootless xattr）”路径，在 12-28 被 uke 板仓改成“默认开（bindfs union 到 `/System/Library/Extensions`）”；但 uke 固定使用的 core 分支 `TongHuaQWQ/UniXNU@macos` 仍是 11-10 的旧版 `gpubundle-system-extensions-view.patch`，缺少上游 11-28 的 M4.8/M4.9 bindfs devvp/rootless 修复。结果 union 的 rootless 校验在 mount label 阶段就是 UNTRUSTED → IOGPU 拒绝加载插件 → 插件类型 open 永远为 0（`o0`）→ WindowServer 拿不到 Metal device，在 `WSSystemCanCompositeWithMetal` 30 s 超时 abort（AMFI: Denying core dump）。**

---

## 1. 机制：IOGPU 从哪里加载、需要满足什么信任条件

### 1.1 加载路径（macOS 27.3）
- `+[IOGPUMetalDevice registerAcceleratorService:]` 读取 accelerator 的 `MetalPluginName` / `MetalPluginClassName`，在 **`/Library/GPUBundles/<MetalPluginName>.bundle`** 查找插件；`libsystem_sandbox` 的 `gpu_bundle_find_trusted` 先查 `/Library/GPUBundles`，再查 `/System/Library/Extensions`。
  - 证据：`gh-repos/UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch:1-6,17-23`；`gpubundle-system-extensions-view.patch:3-7`。
  - 外部佐证：`UniXNU/LLM-Docs` `native-metal/MACOS_METAL_BUNDLE_CONTRACT.md` §1（“macOS 通过 IOAcceleratorES 的 MetalPluginName 属性在 `/Library/GPUBundles/<MetalPluginName>.bundle` 查找”；`NSPrincipalClass` 继承 `IOGPUMetalDevice`，入口 `initWithAcceleratorPort:`）。
  - 旁证：`becoolio/NootedGreen` README 直接 patch `libsystem_sandbox.dylib` 的 `gpu_bundle_find_trusted()` 把搜索从 `/Library/GPUBundles` 重定向到 `/Library/Extensions/`（说明这条路是真实 gate）。

### 1.2 信任条件（SIP on）
- `gpu_bundle_find_trusted` → `rootless_check_trusted_class(bundle, "KernelExtensionManagement")`。macOS 上 SIP 开启时，只有：
  1. bundle 在已封存的系统卷（authenticated root / sealed system volume）上；或
  2. bundle 路径带有 `KernelExtensionManagement` 这个 rootless storage class **且**带 restricted 标志（`com.apple.rootless=KernelExtensionManagement` + `SF_RESTRICTED`，即 kmutil 安装 kext 时的样子）。
- **关键接缝（mount 层，而不是文件 xattr 层）**：上游 `gpubundle-system-extensions-view.patch`（`UniXNU/UniXNU@main`，11-28 的 M4.8/M4.9 修复）头部注释把链路写得很清楚：
  ```
  Sandbox.kext::_match_rootless -> _rootless_protect_mount reads the cached rootless_protection field from
  vfs_mntlabel(mp), which is written ONLY by Sandbox.kext::_hook_mount_label_associate(cred, x1=mp, x2=mntlabel).
  That hook ignores x2 and reads vfs_mntlabel(x1) + _mount_has_backing_rdev(x1) -> vfs_devvp(x1) -> _rootless_protect_device(rdev).
  Because vfs_syscalls.c runs mac_mount_label_associate() before VFS_MOUNT() (while xmp == NULL) and bind_vfsops.c:289 passes
  vnode_mount(lowerrootvp) as x1 instead of mp, vfs_mntlabel(bindfs_mp)->rootless_protection stayed 0 -> UNTRUSTED.
  ```
- 外部实机文档（`steelbrain/reims-vgpu` `docs/graphics-kext/design.md`，Trusted-bundle gate 一节）完全一致：
  - “Metal asks the system whether that path is trusted, and the answer is yes only for a path carrying the particular SIP 'rootless' storage class the OS gives the bundles its own kext-staging writes there (or for a path sealed on the system volume). A bundle merely copied onto the data volume does not carry it, so with SIP on Metal declines to load it and **WindowServer, finding the accelerator registered, crashes and restarts in a loop**.”
  - 其 install kext 从 kernel context 给 Data 卷上的 bundle 整棵树设置同样的 storage class + restricted flag；并且指出 Data 卷模板中 `/Library/GPUBundles` 本已带该 class/restricted（x86-64 26.6.1 / 27.0.1 实测）。
  - 该文档同时提醒：未签名 bundle 还要过 library-validation/mmap/signature 的 MAC 检查（reims 用 kext 按 CDHash 放行）；我们是 ad-hoc 签名 + trustcache，插件 executable CDHash 已在 owner trustcache（事实：cfa6cee8…），这一层与 rootless gate 是两堵墙，先过 rootless 才轮到它。

### 1.3 为什么上游要 union（`gpu-bundle-system=1`）
- WebKit GPU process 与 replayd 的 sandbox profile **只允许从 `/System/Library/Extensions` 映射代码**；bundle 只在 `/Library/GPUBundles` 时这两个进程拿不到 Metal（`gpubundle-system-extensions-view.patch:3-7`）。
- 所以上游方案：`gpu-bundle-system=1` 时把 Data 卷的 `/Library/GPUBundles` 以 `MNT_UNION` 展示到 `/System/Library/Extensions`，再用空目录 cover 掉 `/Library/GPUBundles`；文件、rootless 保护不变。**要让 union 视图通过 IOGPU 的 rootless 检查，必须有 M4.8/M4.9 的 bindfs devvp 继承修复。**
- 实机存在性证明：`UniXNU/UniXNU` PR **#387**（open，12-18，zjpyb）明确写“Yoga Slim 7x … 日常桌面入口带 `gpu-bundle-system=1`，并包含该设备副本”；`UniXNU/UniXNU-sheng` commit `236cf4c302`（11-28 16:49 UTC）把 `gpu-bundle-system=1` 加入 macOS `PE_builtin_boot_args`（`gpu-bundle-system=0` 可覆盖）。即：**修好 M4.8/M4.9 后，`gpu-bundle-system=1` 是其它 SM8550/SM8650 设备的日常工作配置。**

---

## 2. 根因链：uke 当前 clean 内核为什么必然 `o0`

1. **12-19 成功时**：uke 板仓 `patches/exp-16k/uke-enable-16k-pg.patch` 不含 `gpu-bundle-system` 逻辑（commit `d95ee12c4b`，12-19 15:10 UTC 创建该文件时仅 2128 B、无 gpu-bundle）。boot args 没有 `gpu-bundle-system` → 默认 0 → 不建 union；插件由 `macos-gpu-bundles.patch` 直接写到 Data 卷 `/Library/GPUBundles`，并设置 `com.apple.rootless=KernelExtensionManagement` + `SF_RESTRICTED`（日志 `protected 36 (0)`）。Data APFS 挂载有真实 `mnt_devvp` → rootless 校验通过 → 插件加载 → `o>0` → 12-19 桌面点亮（`gh-repos/UniXNU-uke-macOS/docs/BRINGUP-MACOS27-UKE-20261219.md` §1.2、§2）。
2. **12-28 回归**：uke 板仓 commit **`82ad1ae6fd0e80d343cfa208631693e43596c00e`**（12-28 04:58 UTC，“xnu(16k): wire native 16K + SM7675 3-cluster PME + CMA + swap/jetsam patches into series”）改了 `patches/exp-16k/uke-enable-16k-pg.patch`：
   ```diff
   +#   - Default gpu-bundle-system=1 so WebKit GPU process / replayd map Metal bundle
   -	uint32_t system_view = 0;
   -	if (native_gpu_addon_stage == 5 && PE_parse_boot_argn("gpu-bundle-system", &system_view, sizeof(system_view)) && system_view == 1) {
   +	uint32_t system_view = 1;
   +	PE_parse_boot_argn("gpu-bundle-system", &system_view, sizeof(system_view));
   +	if (native_gpu_addon_stage == 5 && system_view == 1) {
   ```
   该文件在 `patches/xnu/series` 中被应用（本地 `series:278`）。从 12-28 起的所有 16K uke 内核（含 12-30 clean 内核、10:50 旧内核）**无条件默认走 union**。
3. **core 固定分支缺修复**：uke 的 CI 默认 `core_repository: TongHuaQWQ/UniXNU`、`core_ref: macos`（`.github/workflows/build-kernel-linux.yml:20-24,56-57`）。该 fork 最新提交 `daafee36c6f16d3d0734cf403170e074755ea6cb`（12-06），其 `profiles/os/macos-27.3-uke/patches/xnu-12377/gpubundle-system-extensions-view.patch` 是 **49 行旧版**（`Has not run on hardware`，不含任何 bindfs/vfs_devvp/mount_label_associate 改动）。上游 `UniXNU/UniXNU@main` 的同名文件为 **8683 B**（多 145 行），含 11-28 的四连修：
   - `3bdecea908ae382969a3164504c0b984dbe139c1` 15:35 UTC：`m4.8 (3D-0): fix gpu-bundle-system=1 rootless devvp inheritance on bindfs`
   - `2e257d4c530ea8c1dcede2fdc6f2a96ad1a5ca90` 16:38 UTC：audit fixes（`bindfs_boot_lower_devvp` 声明、`mp->mnt_op != &bindfs_vfsops` 等）
   - `60f73051caf28c05c8833412d10a07d5dab2943e` 17:02 UTC
   - `dee112037be93f52a524603aa784991faa851067` 20:27 UTC：`M4.9 fixes (#785/#786): 3D-0 bindfs mount_label_associate+rootfs devvp`
4. **结果**：12-28 之后，uke clean 内核走 union：`native_gpubundle_system_bind` 用 `native_bindfs_boot_mount=2` 建 `/Library/GPUBundles` → `/System/Library/Extensions` 的 `MNT_UNION`。旧版 patch 的 bindfs mount 没有 `mnt_devvp`、`mount_label_associate` 传的是 lower mount → `vfs_mntlabel(mp)->rootless_protection = 0` → Sandbox `_match_rootless` 判 **UNTRUSTED**（即使文件/目录的 xattr 和 SF_RESTRICTED 都设对了、`protected 36 (0)`）→ `gpu_bundle_find_trusted` 拒绝 → IOGPU 不加载插件。
5. **观测与已知实机现象完全吻合**：
   - `o0/0/0`（`opens=0`）：插件类型（0x4147）open 一次都没发生；`K0`：插件 0 条 marker（`K` 行计数 0）——插件的 `initWithAcceleratorPort:` 根本没执行。
   - `M a5.0/0.ffffffff k0 s5/0 r1 … n1`：addon 视图 stage 5/status 0；`k0` = `OSKextLoadKextWithIdentifier("com.apple.iokit.IOGPUFamily")` 返回 0（成功，见 `package/GpuPowerProbe.cpp:1268-1282`）；`s5/0 r1` = 发布 stage 5/status 0、accelerator 已注册；`n` 递增 = IOGPU 每轮读取 `MetalPluginName`（WindowServer 每轮启动读一次）。即：**驱动/加速度器就绪、名字被读到，但插件因信任检查从未被加载**。
   - WindowServer 与 `n` 同步循环：WS 启动约 46.0/75.98/106.7/… s，`n` 约 49.25/77.7/108.2/138.6 递增；WS 打开 accelerator 是 **foreign 类型**（`S … WindowF0`，t4-invert 观测）——插件未注册，只能落到非插件 open，失败后 ~30 s `WSSystemCanCompositeWithMetal` abort（AMFI: Denying core dump）。
   - 与上游 sheng 的旧观测逐字对应：`docs/devices/sheng.md`（旧记录，line 1056/1829）——“gpu-bundle-system=1 … left WindowServer without a Metal device: **IOGPU's trusted-bundle check refuses the plugin there, WindowServer aborted in WSSystemCanCompositeWithMetal (run64). It stays off.**” 随后 11-28 M4.8/M4.9 修复、11-28 `236cf4c302` 把默认改回 1（`docs/devices/sheng.md:99`：“Moved … into PE_builtin_boot_args (alongside gpu-bundle-system=1, preserving explicit =0 overrides …)”）。
6. **二进制级验证**（本机 `payload-clean-addon-7035b.img` 解压 kernel 146,833,408 B，sha 首 12 位 `949946a42a65`）：
   - `native_gpu_bundle_system_view` 出现 2 次（union 代码在）
   - `native_gpu_bundle_protect` 6 次、`native_bindfs_boot_mount` 2 次
   - **`bindfs_boot_lower_devvp` = 0、`native_gpubundle_system_bind` = 0、`BINDM_INHERIT_DEVVP` = 0** → 证实 clean 内核编译的是旧版 gpubundle patch。
   - 所有 clean 镜像（clean-seeded / clean-addon / clean-addon-7035 / 7035b）内嵌 kernel.lzma 完全相同（`fb0b29ecad95`，解压 sha `949946a42a65`），所以 12:55、13:38、13:51 三轮内核一致。

### 为什么 12:55/13:38 有 union 日志而 13:51 没有（Q5）
- 12:55/13:38/13:51 **都默认开了 union**（同一内核、同一 66-token args、无 `gpu-bundle-system`，默认 1）。12:55（40.009 s）与 13:38（37.274 s）日志里有 `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0` 与 `GPU addon 30 files … protected 36 (0)`。
- 13:51 的 `clean-boot-7035b.log` 缺这些行，是 **UkeLastLog 16 KiB 快照的尾部盲窗**（t6-spine 已证）：`ukelog-135158.bin` 的 seq1 截止 38.029（`App cryptex`），seq2 的 16 KiB 尾部从 38.458 的电池 burst 开始；addon/union/print 行落在两者之间，未进入 16 KiB 快照尾部。adon 安装并未被跳过——`a5.0` 即 `native_gpu_addon_stage=5/status=0`，只有 `native_owner_macos_gpu_addon()` 会置 5；该函数只有在 install 之后才执行 probe/union。
- 顺便：`a5.0` 与“addon 安装成功”不是一回事。格式见 `package/GpuPowerProbe.cpp:1314-1337`：
  ```
  M a<addon stage>.<status>/<addon2 stage>.<status> k<kext load> s<publish stage>/<status> r<registered>
    o<opens>/<busy>/<closes> n<name reads> d<seen><alive>:<pid>/<procs>
  ```
  `a5.0` = GPUBundles 视图已挂载且 `NativeAdrenoMetal.bundle/Contents/Info.plist` 可见；`/0.ffffffff` = 第二 addon 视图未用；`k0` = IOGPUFamily kext 加载返回 0（成功）；`s5/0` = publish stage 5/status 0；`r1` = accelerator 注册=1；`o0/0/0` = 插件 open 0；`n1` = MetalPluginName 读取 1 次；`d00:0/10` = adrenoprobed 从未出现。

---

## 3. 对 6 个问题的直接回答（本接缝视角）

1. **12-19 之后的已知根因/修复**：
   - 板仓回归：`TongHuaQWQ/UniXNU-uke-macOS` commit `82ad1ae6fd`（12-28）加默认 `gpu-bundle-system=1`；块内 core fork 停在 `daafee36c6`（12-06）缺修复 → 与 12-19 成功条件（默认关）相反。
   - 上游修复：`UniXNU/UniXNU` 11-28 四连 commit（见 §2.3）；sheng 11-28 `236cf4c302` 重新默认开并实机使用；12-18 PR #387 记录 Yoga Slim 7x 以 `gpu-bundle-system=1` 为日常桌面（附带 authenticated-open 安全加固，未合并，非功能必需）；sheng 文档旧记录 line 1056/1829 正是 union 失败现象（run64）。
   - 社区旁证：`reims-vgpu` trusted-bundle gate 一节（Data 卷 bundle 需 rootless class + restricted，否则 WS 循环崩溃）；`NootedGreen` patch `gpu_bundle_find_trusted`；`LLM-Docs` Metal bundle contract。
   - 本地板仓 issues 只有 5 条，无此问题记录。
2. **NativeMetal 版本差异**：在本接缝看，9ab2d5af→cb282cfd→7035cd1 的 macOS 差异**不是第一因**：插件从未被加载（`K0`、`o0`），任何 V2 版本的代码都没执行到；`nm_check_publish_marker` 计算的 marker 路径在 union 与直写两种布局都存在（`gpuBundlesDir = bundleDir 的父目录`，addon 同时含 `GPUBundles/NativeAdrenoMetal.publish` 与 `NativeAdrenoMetalV2.publish`）。9ab2d5af 现成 artifact 已由 t5-scout 找到（`TongHuaQWQ/UniXNU-uke-macOS` run 50053305573 / `macos27-native-metal-9ab2d5af`，12-17，过期 12-31 20:35 CST；run 50049386702 同 artifact）——留作 E1 无效时的回退对照（E3）。
3. **IOGPU 实际路径与验证**：见 §1；运行时验证最可靠是 `o>0` + `K` 行出现 + `AMFI: Denying core dump for pid … (WindowServer)` 消失。文件层可在有 shell 时看 `xattr -l /Library/GPUBundles/...`、`ls -lO@`；union 开启时 `/Library/GPUBundles` 是空目录（cover），`/System/Library/Extensions/NativeAdrenoMetal*` 是 union 视图；关闭时相反（`/Library/GPUBundles/NativeAdrenoMetal*` 直接可见）。`GPUBundles stage 5, status 0, protected 36 (0)` 只证明文件和 xattr 写成功，**不证明 mount 被 Sandbox 认作 trusted**——这正是本次误判点。
4. **`o0`/`n` 精确含义**：见 §2.5 与 §2“a5.0”段。`o0` = 插件类型 open 0 次（插件或其 daemon 从未打开 AGX user client）；`n` 每次 WindowServer 启动 +1（MetalPluginName 读取计数），非“插件已加载”。WS 崩溃是“accelerator 已注册但插件未加载 → 无 Metal device → WSSystemCanCompositeWithMetal abort”的典型链（sheng 文档同款），不是 `NativeLegacyDisplay: display object not attached (kext 0)` 直接导致；后者来自 `drivers/GopFramebuffer/NativeLegacyDisplay.cpp:4257`（`display->attach(self)` 返回 false），35.8 s 出现、早于 WS，且 10:50 旧轮同样出现，属既有显示栈问题/噪声，优先级低于信任 gate。
5. **7035b 无 addon 日志却 `a5.0`**：见 §2 末段。是 16 KiB 快照盲窗 + `a` 字段语义误读；union 在 13:51 同样生效。
6. **优先级实验**：见 §4。

---

## 4. 优先级实验（只读结论 → 可执行命令）

> 说明：以下命令会改写 `build/` 产物并刷机，由执行者运行；本报告未执行刷机。E1 的 payload/TOML/vendor_boot 改写已在 `%TEMP%\gpu-test-e1` 拷贝上验证通过（TOML 1464→1484 B，args 1002→1022 B ≤ 1023；vendor_boot 100,663,296 B 重打包成功）。

### E1（P0，零重编，最可能立即让 o>0 / 桌面恢复）：运行时关闭 union：`gpu-bundle-system=0`
- 改动点：`vendor_boot-clean-addon-7035b.img` 内 `payload-clean-addon-7035b.img` 的 `/EFI/UniXNU/unixnu.toml`，在 `xnu` entry 的 `args` 末尾追加 ` gpu-bundle-system=0`（1002→1022 B；DarwinBoot `CommandLine[1024]` 上限 1023，见 `DarwinBoot_r16-uke.c:1093,1132-1138`）。
- 预期行为：命中 `uke-enable-16k-pg.patch` 的 `PE_parse_boot_argn("gpu-bundle-system", &system_view)` 覆盖默认 1 → 跳过 `native_gpu_bundle_system_bind` 与 cover → 不再建 union；插件直接来自 Data `/Library/GPUBundles`（rootless xattr+SF_RESTRICTED，`protected 36 (0)`）→ 复现 12-19 成功路径。
- 代价：WebKit GPU process / replayd 的 sandbox 仍只允许 `/System/Library/Extensions`，Safari/WebGL、录屏类进程可能仍无 Metal；但 WindowServer 应先拿到 Metal、o>0、桌面稳定（12-19 文档即此配置稳定点亮）。
- 步骤：
  ```powershell
  $d='D:\mipad\build\images-clean'; $tmp='D:\mipad\build\images-clean\e1'
  New-Item -ItemType Directory -Force $tmp | Out-Null
  Copy-Item "$d\payload-clean-addon-7035b.img" "$tmp\payload-sys0.img" -Force
  # (python: pyfatfs 读/改/写 TOML，见下)
  python D:\mipad\tools\make_vendor_boot.py D:\uke-dump\stock\vendor_boot_a.img "$tmp\payload-sys0.img" "$tmp\vendor_boot-sys0.img"
  ```
  Python（已在 TEMP 拷贝验证）：
  ```python
  import sys, tomllib
  sys.path.insert(0, r"C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages")
  from pyfatfs.PyFatFS import PyFatFS
  p = r"D:\mipad\build\images-clean\e1\payload-sys0.img"
  fs = PyFatFS(p, read_only=False)
  raw = fs.readbytes("/EFI/UniXNU/unixnu.toml"); t = tomllib.loads(raw.decode())
  a = [e for e in t["entry"] if e.get("id")=="xnu"][0]["args"]
  assert "gpu-bundle-system" not in a
  na = a + " gpu-bundle-system=0"; assert len(na.encode()) <= 1023
  nt = raw.decode().replace('args = "'+a+'"', 'args = "'+na+'"', 1).encode()
  fs.remove("/EFI/UniXNU/unixnu.toml"); fs.writebytes("/EFI/UniXNU/unixnu.toml", nt); fs.close()
  ```
  刷机（沿用 `tools\flash-clean-addon-v2-7035b.ps1`，仅把 `vendor_boot-clean-addon-7035b.img` 换成 `e1\vendor_boot-sys0.img`；boot_a/recovery/misc 不变）：
  ```powershell
  fastboot flash vendor_boot_a D:\mipad\build\images-clean\e1\vendor_boot-sys0.img
  fastboot set_active a; fastboot reboot
  ```
- 验收指标（读回日志，等 ~90–120 s；日志可能再遇 16 KiB 快照盲窗，优先看心跳）：
  - **o>0**：`UKE GPU3: M a5.0/0.ffffffff k0 s5/0 r1 o1/…`（`o<opens>` ≥1，且 `K` 行出现 6xxx/3xxx marker）。
  - 日志**不应**再出现 `owner Data: GPU bundles over …`（union 未建）；应出现 `GPU addon … protected 36 (0)`（若被快照截掉，`a5.0` 仍在）。
  - `AMFI: Denying core dump for pid … (WindowServer)` 停止出现；WindowServer 不再 30 s 周期重启；屏幕由 text console 切入桌面（`NativeLegacyDisplay::handOffConsole`）。
- 若 E1 后 o 仍 0：先确认 `GPU bundles over` 确实没有出现（证明参数生效）；再走 E3。

### E2（P0 持久修复，恢复默认开 union 且通过信任检查）：把上游 M4.8/M4.9 的 `gpubundle-system-extensions-view.patch` 移植进 core fork
- 改动点（core fork，建议在 `TongHuaQWQ/UniXNU` 的 `macos` 或新分支）：
  1. 用上游 `UniXNU/UniXNU@main` 版本（8,683 B，含 `dee112037be93f52a524603aa784991faa851067`）替换 `profiles/os/macos-27.3-uke/patches/xnu-12377/gpubundle-system-extensions-view.patch`（以及 `macos-27.3-26C5035r` 同名文件，如板仓用到；本地 core 两个 profile 各一份）。它包含：`native_gpubundle_system_bind()`（`native_bindfs_boot_mount=2` 建 union）、`BINDM_INHERIT_DEVVP`、`bind_vfsops.c` 对 `BINDM_INHERIT_DEVVP` 传 `mp` 给 `mount_label_associate`、`vfs_devvp()` 返回被覆盖 `MNT_ROOTFS` 的 devvp（`bindfs_boot_lower_devvp`）。
  2. `patches/exp-16k/uke-enable-16k-pg.patch` 的默认开 hunk 需要按新上下文重锚（仍是同样三行 `system_view=0→1` / 去掉 `if` 内 `PE_parse_boot_argn`，只是行号与上邻 `native_gpubundle_system_bind` 改变）；或用更省事做法：把该 hunk 还原成“需 boot-arg 才开”，把 `gpu-bundle-system=1` 写进 payload args（1002→1022 B，同 E1 改法）——待验证后也可再改回默认开。
  3. 可选：cherry-pick PR #387 的 `macos-gpu-bundle-view-authenticated-open.patch`（`1a82310cd42b8f1d0e5ea089732aa91b5fea392c`，open 未合入；防止 union 文件被 owner authenticated-open 回退当根卷文件，安全加固，不影响 o>0）。
  4. 重新走 `build-kernel-linux.yml`（`core_repository` 指向改好的 fork/branch，`core_ref` 指向该分支；clean 12-30 同一 baseline），重打 vendor_boot（保留 7035b addon/trustcache/seed），刷机。
- 验收：
  - 新内核二进制出现 `bindfs_boot_lower_devvp`、`native_gpubundle_system_bind`、`BINDM_INHERIT_DEVVP` 字符串/符号；日志出现 `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0` 且 `protected 36 (0)`；**o>0**、K markers、WS 稳定。
  - 额外收益：插件在 `/System/Library/Extensions` 视图下对 WebKit GPU/replayd 可见，Safari/WebGL 等沙箱客户端也可用 Metal。
- 风险：上游 patch 上下文与 uke fork 的 `macos-27.3-uke` 系列可能因其它 patch 顺序产生偏移，需实际 `./unixnu tree` / CI 校验；bindfs/vfs 改动必须在 uke 16K 内核上实机验证（上游已在 sheng/Yoga 26C5035r 上验证，但 uke 非同一板）。

### E3（P1，隔离 NativeMetal / addon 因素）
- 若 E1（`gpu-bundle-system=0`）后仍 `o0`：用 t5-scout 找到的 12-19 黄金 V2 **9ab2d5af** artifact（run 50053305573，12-17，`macos27-native-metal-9ab2d5af`）+ 19 文件 addon 重建 payload（保持 `gpu-bundle-system=0`），对照当前 7035cd1+PR#102+30 文件 addon。若黄金组合 o>0 而当前仍 0 → 才是 NativeMetal V2/7035 回归或 30 文件合并问题。
- 同时对照 12-19 稳定参数去掉 `data-reset=1 data-fua=1`（省 23 B；`BRINGUP-20261219.md` §2 日常参数不含二者），验证是否 `data-reset=1` 每轮重建 Data 干扰 addon 持久化（当前 66 参数里一直带；12-19 成功文档仅首次带）。
- 若 E1+黄金仍 o0：进入第二道墙（library validation / mmap / signature MAC，对应 reims-vgpu 的 kext 放行层）：抓 `AMFI` / `Sandbox` / `IOGPU` 拒绝日志与 WindowServer crash report（t4-invert 方向），并试 probe bundle 看 `K` 行是否出现。此时才需要 `NATIVE_ADRENO_METAL_FORCE_PUBLISH` 之类兜底。

### 快速判定表
| 实验 | 改动 | 期望关键日志 | 判定 |
|---|---|---|---|
| E1 | args + `gpu-bundle-system=0` | 无 `GPU bundles over`；`M … o1+`；`K6…`；WS 不重启 | o>0 = 根因确认（union 旧 patch 不可信）；桌面恢复 |
| E2 | 上游 8.6 KB gpubundle patch 进 core + 重编 | `GPU bundles over …: 0, …: 0`；`M … o1+`；WS 稳 | 持久修复；WebKit 也可用 |
| E3 | 黄金 9ab2d5af + 19 文件 addon + E1 配置 | 同上或仍 o0 | 区分 V2/合并回归 vs 信任层 |

---

## 5. 未决 / 不确定性（明确标注）
- **尚未实机验证**：E1 的 payload 改写/重打包仅在本机 TEMP 拷贝验证格式与长度（通过）；o>0 与桌面恢复需刷机验证。
- **`gpu-bundle-system=0` 直写路径在 uke 12-30 内核上是否确实通过 rootless**：由 12-19 成功 + 机制推断（高置信），但 12-19 用的是更早内核与 9ab2d5af/19 文件 addon；需 E1 实测确认（若失败，检查 `protected 36` 与实际 xattr/mount label）。
- **窗口盲区**：`UKE GPU addon`/`GPU bundles over` 行可能被 16 KiB 快照截掉，不能以“没看到日志”判定未执行；以 `a5.0`、`o`、K、AMFI 为准。
- **`NativeLegacyDisplay: display object not attached (kext 0)`**：来自 GopFramebuffer `display->attach(self)` 失败；各轮均有、早于 WS。是否影响 12-19 之外的桌面仍需 t4-invert 结论；我判断不是 30 s WS 循环的直接原因。
- **PR #387 的 authenticated-open 回退**：仅在 union 启用且旧 owner-root-authenticated-open 逻辑把视图文件当根卷文件时相关；是安全/语义问题，不是当前 o0 的阻塞点；E2 时可一并加。

---

## 6. 证据索引（链接）
- 板仓回归：https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/82ad1ae6fd0e80d343cfa208631693e43596c00e （12-28；此前 12-19 创建文件无该 hunk：`d95ee12c4bf34726074904141416ad0eff8689c2`）
- 板仓当前 patch：`gh-repos/UniXNU-uke-macOS/patches/exp-16k/uke-enable-16k-pg.patch:101-115`；`patches/xnu/series:278`
- 板仓 CI core 固定：`gh-repos/UniXNU-uke-macOS/.github/workflows/build-kernel-linux.yml:20-24,56-57`（`TongHuaQWQ/UniXNU@macos`）
- core fork 旧 patch：`gh-repos/UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu-12377/gpubundle-system-extensions-view.patch`（49 行）
- 上游修复版：https://github.com/UniXNU/UniXNU/blob/main/profiles/os/macos-27.3-26C5035r/patches/xnu-12377/gpubundle-system-extensions-view.patch
  - https://github.com/UniXNU/UniXNU/commit/3bdecea908ae382969a3164504c0b984dbe139c1
  - https://github.com/UniXNU/UniXNU/commit/2e257d4c530ea8c1dcede2fdc6f2a96ad1a5ca90
  - https://github.com/UniXNU/UniXNU/commit/60f73051caf28c05c8833412d10a07d5dab2943e
  - https://github.com/UniXNU/UniXNU/commit/dee112037be93f52a524603aa784991faa851067
- sheng 在修复后默认开：https://github.com/UniXNU/UniXNU-sheng/commit/236cf4c3027ec966a8aeb649d8f9761416c938f4 （改 `package/BootWatchdogPolicy.c` 的 `PE_builtin_boot_args` 加 `gpu-bundle-system=1`）
- sheng 文档旧失败记录：`gh-repos/UniXNU-core/docs/devices/sheng.md:1056,1829`；新默认：`sheng.md:99`；bundle 发布位置：`sheng.md:909`
- PR #387：https://github.com/UniXNU/UniXNU/pull/387 （`1a82310cd42b8f1d0e5ea089732aa91b5fea392c`）
- Metal bundle 契约：https://github.com/UniXNU/LLM-Docs/blob/main/native-metal/MACOS_METAL_BUNDLE_CONTRACT.md
- reims-vgpu 信任 gate：https://github.com/steelbrain/reims-vgpu/blob/main/docs/graphics-kext/design.md
- NootedGreen：https://github.com/becoolio/NootedGreen
- 本地：`macos-gpu-bundles.patch:1-6,17-23`（/Library/GPUBundles + rootless）；`gpubundle-system-extensions-view.patch:1-9,16-49`；`package/GpuPowerProbe.cpp:1268-1282,1314-1337,1360-1372`；`drivers/GopFramebuffer/NativeLegacyDisplay.cpp:4257`；`DarwinBoot_r16-uke.c:1093,1132-1138`
- 12-19 成功记录：`gh-repos/UniXNU-uke-macOS/docs/BRINGUP-MACOS27-UKE-20261219.md` §1.2、§2
- 日志：`logs/clean-boot-1255.log:455-458`（addon/union/protected）、`:744-746`（M o0）、`logs/clean-boot-7035b.log:939+`（M o0 n 递增）；`logs/ukelog-133826.bin`（13:38 有 union 行）
- 二进制验证（clean kernel 146,833,408 B / sha256 首 12 `949946a42a65`）：`bindfs_boot_lower_devvp`=0、`native_gpubundle_system_bind`=0、`BINDM_INHERIT_DEVVP`=0；`native_gpu_bundle_system_view`=2、`native_gpu_bundle_protect`=6、`native_bindfs_boot_mount`=2
- E1 TEMP 验证：TOML 1464→1484 B；args 1002→1022 B（≤1023）；`vendor_boot_e1.img` 100,663,296 B
