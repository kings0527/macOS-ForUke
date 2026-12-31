# t4-invert（Falsifier）补充报告：崩溃因果链、外部实机佐证与回退支路

> 只读调查；未改文件、未刷机。证据分级：**[已验证-本地原始字节/源码]**、**[已验证-上游文档]**、**[强证据-外部项目实测]**、**[建议实验]**。
> 与 t6-spine 报告（t6-spine-report.md）交叉：t6 已定位主根因（12-28 `uke-enable-16k-pg.patch` 把 `gpu-bundle-system` 默认改为 1）与 P0（`gpu-bundle-system=0`）。本报告独立复现关键事实，并补充：**外部 macOS 27 实机对 30 秒 abort 的精确归因、S 行/`WindowF0` 的完整解释、`lp-sip0=2` 第二支路、9ab 回退的 trustcache 具体缺口**。

## 0. 先更正我自己的 pulse #8 第 (3) 条

我此前写“`gpu-bundle-system` 已生效，加 `=1` 是 no-op”——**只对了一半**：union+cover 确实已生效（因为 12-28 之后内核**默认值=1**），所以再加 `=1` 是 no-op；但它是**根因开关**而不是无害默认。`=0` 可以关闭它（[已验证-本地]）：
- `gh-repos/UniXNU-uke-macOS/patches/exp-16k/uke-enable-16k-pg.patch:113` 顶部注释：`Default gpu-bundle-system=1 so WebKit GPU process / replayd map Metal bundle`；
- 同文件 hunk（约 99-104 行）：`- uint32_t system_view = 0; if (... && PE_parse_boot_argn("gpu-bundle-system", &system_view, ...) && system_view == 1) {` → `+ uint32_t system_view = 1; PE_parse_boot_argn(...); if (native_gpu_addon_stage == 5 && system_view == 1) {`。因此**无参=1；传 `gpu-bundle-system=0` 即恢复 12-19 的 `/Library/GPUBundles` 模式**。
- 实测：12:55（`ukelog-125851.bin` seq2）与 13:38（`ukelog-133826.bin` seq1）都打印 `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0`；而两轮实际刷入的 `vendor_boot-clean-addon.img` / `-7035b.img` 的 `unixnu.toml` args 都不含 `gpu-bundle-system`（我从 VNDRBOOT header `hdr_sz=2128, ram_off=4096, vram=80MiB` 解出 FAT 重新读 toml 核对；原始 payload 字节中 `gpu-bundle-system` 出现 0 次）。**只有 default=1 能解释该行**。
- 结论不变：**P0 = `gpu-bundle-system=0`**（t6-E1）。

## 1. 崩溃因果链（回答 Q4，补强 t6 §2）

### 1.1 `WindowServer` 每 ~30 s 崩 = “没有 Metal 设备”的已知签名
外部项目 reims-vgpu 的 macOS 27 实机设计记录（`steelbrain/reims-vgpu@b61e06a` `docs/graphics-kext/design.md`）：
> “with no Metal device it aborts **30 s after it starts, in SkyLight's `WSSystemCanCompositeWithMetal`**, and launchd starts another, the screen black (measured on 15.6.1 with no RgfxGate: four aborts in four minutes, each at 30 s).”
> 以及 macOS 27.2.1 的失败序列：“the bundle written and tagged, **the accelerator registered, WindowServer reading `MetalPluginName`, then aborting every 30 s**”。
- 我们 7035b 的 WS corpse 时间：75.790（pid 105，起 ~46.0）、106.634（pid 342，起 75.98）、137.3?（pid 360，起 106.78）→ **约 30.0–30.8 s 一次**（[已验证-本地] `clean-boot-7035b.log:1210,1379,1495`）。
- 这两条独立证据把“30 s 崩溃循环”钉在 **Metal 设备缺失**，不是 display 未附加：reims 的同一段还说明沙箱对 bundle 映射的拒绝会表现为“mapped 但从未打开 user client”，而我们的 `WindowF0`/`o0`/`K0` 正是该形态。

### 1.2 每轮日志里的完整链条（7035b 与 1255 一致）
1. 35.99 `NativeLegacyDisplay: display object not attached (kext 0)`：来自 `drivers/GopFramebuffer/NativeLegacyDisplay.cpp:4242-4257` 的**异步** `attachDisplayObject` 线程：`OSKextLoadKextWithIdentifier("com.apple.iokit.IOGraphicsFamily")` 返回 0（成功），但 `display->attach(self)` 为 false。此时 IOMobileFramebuffer 已发布（无 `NativeLegacyDisplay: not published:` 行），`PMRD: joinAggressiveness NativeLegacyDisplay` 也出现。该消息在**所有** 12-31 轮（10:50/11:37/12:55/13:38/13:51）都有，是既有噪音；且与 30 s 周期无对应关系。
2. 47.74–47.78 `UKE GPU: H d63/64 a1 ... -> on`、`UKE GPU2: P start`、`UKE GPU2: P published (rounds skipped)`、`NativeAdreno: external preflight enabled after GPU publication`：`k0`（`GpuPowerProbe.cpp:1277` 在 macOS 是 `IOGraphicsFamily` 加载返回 0，**不是** IOGPUFamily）、`s5/0 r1`（`publishMetal()` 成功注册 accelerator，`MetalPluginName=NativeAdrenoMetalV2`、`MetalPluginClassName=NativeAdrenoMetalDevice`、`NativeSandboxGrant*` 已设）。
3. 49.25 起 `WindowServer` 启动：`n=1`；同时 `UKE GPU2: S WindowF0 x0 c0 f0 l0/0 g30 u0`。S 行语义（`GpuPowerProbe.cpp:1359-1371`）：`<进程名6字符><P=插件type 0x4147 | F=其它type><MACF结果>`；`WindowF0` = WindowServer 用**非插件 type**（stock IOGPUDeviceUserClient 路径）打开 accelerator，MACF 允许（0），随后 `NativeAdrenoPublish.cpp:2190-2197` 按设计返回 `kIOReturnUnsupported` 并增加 `foreign_opens`。
4. 之后 `n` 每次 WS 启动 +1（49.25 n1、77.71 n2 [WS342 起 75.98]、108.23 n3 [WS360 起 106.78]、138.57 n4 [WS366 起 137.58]）；`o` 始终 0、`busy`=0、`K0`、`UKE GPU7/8` 无输出。即：**WindowServer 已读到 MetalPluginName，但 V2 插件从未被加载/执行，也从未发起 `type=0x4147` 的 open**。
5. `n` 的读者由内核 `NativeAdrenoAccelerator.cpp:40-50` 的 `getProperty` 拦截记录（`NativeAdrenoPublish.cpp:2235-2249` 写 `name_reads`/`name_reader`/`askers`），与 WS 启动一一对应。`S WindowF0` 在成功场景也会先出现（stock open 被拒后 IOGPU 才走插件），所以它只证明“WS 走到了 accelerator 发现路径”，**不**证明插件失败点。
6. 因此失败点在 **MetalPluginName 读取之后、插件代码执行之前**：IOGPU 在 `/Library/GPUBundles`（已被空目录覆盖）与 `/System/Library/Extensions`（仅 union 视图）找不到/不接受 `NativeAdrenoMetalV2.bundle`。这排除：
   - 插件内 `nm_check_publish_marker()` 失败（插件没执行；且两个 publish 文件都在 addon 里）；
   - `MetalPluginClassName`/`IOGPUMetalDevice` 子类问题（`NativeAdrenoMetalDevice` 是内核固定设置；三个 V2 版本该逻辑一致，t2 已比对）；
   - CDHash/AMFI 拒绝（7035b trustcache 已含 `cfa6cee8…`，且无 AMFI kill 日志；`amfi-only-platform-code=1` 下若签名不被信任通常会有 AMFI 日志/杀进程）；
   - `display object not attached`（见 1.1/1.2(1)）。

### 1.3 内核源码自身的实机结论（决定性）
`gh-repos/UniXNU-core/docs/devices/sheng.md`：
- L552：`gpu-bundle-system=1 is off: with the plugin only under /System/Library/Extensions IOGPU refuses it and WindowServer gets no Metal device.`
- L1056：`macOS 27.3: gpu-bundle-system=1 (the Metal plugin only through a union over /System/Library/Extensions, /Library/GPUBundles covered) left WindowServer without a Metal device: IOGPU's trusted-bundle check refuses the plugin there, WindowServer aborted in WSSystemCanCompositeWithMetal (run64). It stays off.`
即 **同一个内核作者在 sheng 实机（macOS 27.3）实测确认：cover+union 会使 IOGPU trusted-bundle check 拒绝插件、WS 在 WSSystemCanCompositeWithMetal abort，并保持该选项关闭**。这既解释“为什么 union 返回 0 也没用”，也解释“为什么 12-19 成功（当时默认 0）而 12-28 之后全败（默认 1）”。

## 2. 外部项目对 macOS 27 信任检查的机制说明（回答 Q3，供 E5/兜底）

reims-vgpu 文档（同上）对 macOS 27 的记录：
- IOGPU 只从 trusted path 加载 GPU bundle；SIP 开启时 `libsystem_sandbox` 的 `gpu_bundle_is_path_trusted` 通过 `mac_syscall(2)` call 2 询问 Sandbox policy：该路径是否对存储类 `KernelExtensionManagement` 做了 rootless 写保护。
- “14, 15 and 26 answer yes for the tagged bundle on the tmpfs; **27 answers no** (measured on 27.2.1: the bundle written and tagged, the accelerator registered, WindowServer reading MetalPluginName, then aborting every 30 s…)”。——与我们的 `a5.0` + `s5/0 r1` + `n` 递增 + 30 s abort 完全同构。
- reims 的绕过：在 kernel 里把 Sandbox policy 的 `policy_syscall` 包一层，对“该 bundle 路径的 rootless trust 查询”回答 yes（`wrapSandboxPolicySyscall` / `rgfx_rootless_trust_ours`），其余转发原 handler。
- 对我们：即使 `gpu-bundle-system=0` 后仍 o0，可走同构兜底：**(a)** 关闭 SIP 相关位（见 §3 lp-sip0=2）；**(b)** 在 root 镜像或运行时覆盖里 patch `libsystem_sandbox.dylib` 的 `gpu_bundle_is_path_trusted`（对 `/Library/GPUBundles/` 前缀直接返回 true）；**(c)** 在 XNU 里拦截该 `mac_syscall(2)` 查询返回 0。注意 reims 的是 BaseSystem tmpfs 场景；我们 12-19 在**完整系统 Data 卷**用 `/Library/GPUBundles` + rootless xattr 成功过（lp-sip0=0），所以 **P0 仍应是 `gpu-bundle-system=0`**，上面只作 E5。

## 3. 兜底/替代开关：`lp-sip0 = 2`（不在 t6 报告中，供 E5 或 P0 失败时用）

- 当前刷入 ADT 的 SIP 配置（[已验证-本地] 解自 `payload-clean-addon*.img` 的 `kernel.macho.adt`）：
  - `lp-sip0` @ offset 13424：u64 值 **0**；`lp-sip1` @ 13468：u32 值 **1**；`amfi-only-platform-code` @ 12544 = 1。
  - 与 `gh-repos/UniXNU-uke-macOS/board.toml:1192`（`[adt.chosen.asmb.u64] lp-sip0 = 0`）、`UniXNU-core/profiles/os/macos-27.3-26C5035r/profile.toml:95-102` 一致。
- XNU `bsd/kern/kern_csr.c`：`csr_config = lp-sip0`（低 32 位）；`lp-sip1` 追加 `CSR_ALLOW_UNAUTHENTICATED_ROOT (0x800)`。`csrutil disable` 对应 0x77 等，其中 **0x2 = CSR_ALLOW_UNRESTRICTED_FS**。
- UniXNU 自己的实机记录 `UniXNU-core/docs/devices/sheng-mataht.md:605`（macOS 26.5）：
  > “Development policy: … (**Metal plug-in boots add the plug-in's two CDHashes and set lp-sip0 to 2**); …”
  即 **Metal 插件启动的标准 UniXNU 开发策略就是把 lp-sip0 设成 2**（配合把插件 CDHash 加进 trustcache）。`board.toml` 里 `lp-sip0=0` 是 public clean 配置（AGENTS.md 明令 public board.toml 不得放非零 lp-sip0 / amfi_get_out_of_my_way）。
- 机制吻合：XNU 的 `rootless_check_trusted_class` 在 `CSR_ALLOW_UNRESTRICTED_FS` 置位时直接放行（`macos-gpu-bundles.patch` 文件头注释也写 “passes with SIP off”）；于是 `gpu_bundle_find_trusted` 接受 `/Library/GPUBundles` 下带 rootless 类的 bundle，`gpu_bundle_is_path_trusted` 不再被 macOS 27 的 Sandbox policy 否决。另有一条 hosted-XNU 源码注释（网络检索片段，次级证据）：`lp-sip0 ... (0x2 lets rootless_check_trusted_class accept /Library/GPUBundles, where Metal finds the hosted system's plugin)`。
- **重要限定**：12-19 成功的 `board.toml`（`d95ee12c4b`，2026-12-19 15:10，`lp-sip0=0`）可工作（[已验证-上游] 由 `gh api .../board.toml?ref=d95ee12c4b` 读出 `lp-sip0 0, lp-sip1 1`；BRINGUP 文档 PR #1 于 12-20 合并）→ 在完整 Data 卷 + `/Library/GPUBundles` 模式下，**SIP 开启也能被接受**；所以 lp-sip0=2 是**兜底**，不是首选，且仅本地 bring-up 用（改 `[adt.chosen.asmb.u64] lp-sip0 = 2`，重新生成 payload/ADT；不要提交 public board.toml）。
- 若要用它，务必与 **`gpu-bundle-system=0`** 同用（否则 `/Library/GPUBundles` 仍被空目录盖住，SIP 关了也找不到）。

## 4. 回退 9ab2d5af 的具体缺口（回答 Q2 的实验细节，补 t6-E2）

- t2/t5 已取得 golden V2：`artifacts/t5-9ab2d5af/NativeAdrenoMetalV2.bundle`（sha256 `51f33d0e5949…`，`1528` 行 marker 逻辑同 7035；`gpu-build.json`: `native_metal_commit=9ab2d5afa41a32601cbdb9a6d870a22409c403e9`, `mesa=85fda3b3…`, `target=arm64e-apple-macos15.0`；`trust.json`）。
- **CDHash 缺口（[已验证-本地]）**：
  - 9ab2d5af 的 CDHash = `147baa40391b3ca0b96ceac30a1a7ec67b92be52`（`t2-9ab/9ab2d5af/trust.json`）；
  - 当前 7035b 的 `kernel.macho.trustcache`（451,556 B）含 `cfa6cee8…`（重签 7035cd1）而非 `147baa40…`；7035（未重签）含旧 `7154334a…`。`verify_7035b.py` 输出：7035 `hashes 1 0`；7035b `hashes 0 1`（分别计数 `7154334a38019f7e422f31c5af1e600f26690c34` 与 `cfa6cee8131cd73177f6440c4d02823182e6243f`）。
  - 因此 E2 **不是简单换 bundle**：必须把 `147baa40391b3ca0b96ceac30a1a7ec67b92be52` 加入 owner trustcache（保持严格升序，现有 `tools/fix_trustcache_sort.py` 可参考），并更新 `trust.json`；否则 AMFI 会拒绝 9ab（可能表现为加载失败或 kill，日志形态不同）。
- 但按 §1 因果链，V2 版本不是当前 o0 的原因：**先做 `gpu-bundle-system=0`**；只有它之后仍 o0/K0 才需要动 V2/trustcache。

## 5. 可直接执行的验证（只读清单；不刷机）

P0（唯一推荐的下一轮）：
1. 在 payload 的 `unixnu.toml` 主入口 args 末尾加 ` gpu-bundle-system=0`（1002→1010 B，r16-uke DarwinBoot 上限 1023 B；或把已无用的 ` bluetooth=0` 替换掉），重新生成 `vendor_boot`；不改内核、不改 addon、不改 trustcache。
2. 预期成功信号（按时间顺序）：
   - 启动日志**不再出现** `owner Data: GPU bundles over /System/Library/Extensions: …`；`owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)` 仍在；
   - `UKE GPU3: M a5.0/0.ffffffff k0 s5/0 r1 o<K>>0>…`，`o/busy` 从 `0/0` 变为非零；`UKE GPU4: K…` 出现 6802/6803/681x 等 marker；`UKE GPU7: R …` 出现；
   - `UKE GPU2: S …` 最新一条从 `WindowF0` 变为 `WindowP0`（插件 0x4147 open 成功）；
   - 75 s、106 s 处不再出现 `AMFI: Denying core dump for pid … (WindowServer)` / `Corpse allowed`；`UkeLastLog` 中 WS pid 稳定增长而非每 30 s 换一个；屏幕在 WindowServer 出帧后由 `handOffConsole()` 切到图形。
3. 判读：若 union 行消失但 `o` 仍 0/K0，按 §2/§3 依次试 `lp-sip0=2`（本地）→ patch `gpu_bundle_is_path_trusted` / Sandbox policy syscall；若 `o>0` 但 WS 仍崩，再抓 crash report（见下）。

诊断（若 P0 后仍崩，用来拿 WS 原因，而非猜）：
- 有 SSH/串口 shell 时：`log show --last 2m --predicate 'process == "WindowServer" OR process == "ReportCrashService"'`；查看 `/Library/Logs/DiagnosticReports/WindowServer-*.ips`（或 `/private/var/db/DiagnosticReports/`）；`ls -lO /Library/GPUBundles /System/Library/Extensions | grep -i NativeAdreno`、`xattr -l /Library/GPUBundles/NativeAdrenoMetalV2.bundle`、`ls /Library/GPUBundles`（确认是否被 cover 为空）、`ls /System/Library/Extensions | grep Native`（确认 union 是否可见）。这一步能直接验证 §1 的 cover/union 假设。
- ReportCrashService 本身在 7035b 里因内存上限（120 MB soft / 15 MB hard）在 50.5–64 s 被杀两次，且初次 WS 崩溃前 ReportCrash 记录可能丢失；因此“无 crash report”不等于 WS 没崩，优先看 `log show`/`DiagnosticReports` 新文件与 AMFI/WS 的 stderr（若有 `-v` 控制台）。

## 6. 结论（一句话）

`o0`+`K0`+`n` 每 WS 启动 +1+`WindowF0`+30 s abort = **WindowServer 读到 MetalPluginName 后，IOGPU 的 trusted-bundle check 拒绝了只通过 `/System/Library/Extensions` union 暴露的插件（`/Library/GPUBundles` 被默认 `gpu-bundle-system=1` 盖空）**，于是没有 Metal 设备，在 `WSSystemCanCompositeWithMetal` 约 30 s abort；`display object not attached` 是无关的既有异步 IODisplay attach 噪音；插件 marker、V2 版本、CDHash 均非当前失败点；**修复=P0 `gpu-bundle-system=0`**（或回退 12-28 的默认值改动）；`lp-sip0=2` 与 Sandbox-policy patch 是二线兜底。

## 6.1 与 t3-seam 报告的合并结论与新增 E1b

t3-seam 已把机制再下一层（`artifacts/t3-seam-IOGPU-trust-rootcause.md`）：uke 固定 core `TongHuaQWQ/UniXNU@macos daafee36` 缺上游 11-28 的 **M4.8/M4.9 bindfs `devvp`/rootless 继承修复**（`3bdecea908`/`2e257d4c53`/`dee112037b`），所以 `gpu-bundle-system=1` 的 union 视图 `vfs_mntlabel(bindfs_mp)->rootless_protection=0` → IOGPU 判 UNTRUSTED。与我的 §1–§3 拼合后：

- **P0（立即，零重建）**：`gpu-bundle-system=0` → 恢复 `/Library/GPUBundles` 直写 + rootless xattr（12-19 实证可工作）。
- **P0b（新增，一行 ADT、保留 union 供 WebKit/replayd）**：`[adt.chosen.asmb.u64] lp-sip0 = 2`（`CSR_ALLOW_UNRESTRICTED_FS`），**保留**当前默认 `gpu-bundle-system=1`。理由：`rootless_check_trusted_class` 在 SIP unrestricted-fs 置位时直接放行（`macos-gpu-bundles.patch` 头注释 “passes with SIP off”；hosted-XNU 源码注释 “0x2 lets rootless_check_trusted_class accept /Library/GPUBundles”），因此 union 的 devvp 缺陷被绕过，同时插件对 WebKit GPU/replayd 仍只出现在 `/System/Library/Extensions`（沙箱可映射）。代价：本地 bring-up 弱化 SIP；AGENTS 禁止写入 public board.toml；未在 uke 实机验证。若 P0 (`=0`) 后仍 o0 或你想要 WebKit 也拿到 GPU，这是最便宜的第二发（改 ADT 后重打包 payload，args 不变）。
- **E2（耐久）**：把 core pin/补丁升级到含 M4.8/M4.9 的版本（或移植 `bindfs_boot_lower_devvp`/`BINDM_INHERIT_DEVVP`），然后才能安全使用 `gpu-bundle-system=1`（与 sheng 12-28 后的 `PE_builtin_boot_args` 默认一致）。
- **E3（V2/trustcache）**：仅当 P0/P0b 后仍 `o0/K0` 时做；9ab 回退须加 CDHash `147baa40391b3ca0b96ceac30a1a7ec67b92be52`（§4）。
- **E4（诊断）**：SSH/串口下 `ls -lO /Library/GPUBundles /System/Library/Extensions`、`xattr -l`、`log show --predicate 'process=="WindowServer"'`、`/Library/Logs/DiagnosticReports/WindowServer-*.ips`，直接核实 cover/union 可见性与 WS abort 栈（`WSSystemCanCompositeWithMetal`）。

## 7. 引用索引

- 本地：`logs/clean-boot-7035b.log:94,879-941,1171,1210,1379,1495`；`logs/clean-boot-1255.log:455-458,1150`；`logs/ukelog-135158.bin` seq1/seq2；`package/GpuPowerProbe.cpp:1267-1312,1316-1373`；`drivers/Adreno740/NativeAdrenoAccelerator.cpp:40-50`；`drivers/Adreno740/NativeAdrenoPublish.cpp:2126-2250`；`drivers/GopFramebuffer/NativeLegacyDisplay.cpp:4242-4257`；`gh-repos/UniXNU-uke-macOS/patches/exp-16k/uke-enable-16k-pg.patch`；`gh-repos/UniXNU-core/docs/devices/sheng.md:552,1056`；`.../docs/devices/sheng-mataht.md:605`；`.../profiles/os/macos-27.3-26C5035r/profile.toml:95-102`；`board.toml:1192`；`tools/verify_7035b.py` 输出；`artifacts/t2-9ab/9ab2d5af/trust.json`。
- 上游：`TongHuaQWQ/UniXNU-uke-macOS@d95ee12c4b` board.toml（12-19，lp-sip0=0）；`UniXNU/UniXNU@dff2765`（macos-gpu-bundles/gpubundle patch，11-12）；`TongHuaQWQ/UniXNU-uke-macOS` commit `82ad1ae6fd`（12-28，默认改 1，t6 已核）；`UniXNU/NativeMetal` PR #148 `pr/adreno-732-support`@7035cd1（r82n 实机验证）；PR #75/#91（9ab/82c 系）。
- 外部：[reims-vgpu design.md（macOS 27 实机 30 s abort / IOGPU trusted-bundle / Sandbox policy syscall）](https://github.com/steelbrain/reims-vgpu/blob/b61e06a023421cbef73e50c880bd8cff18d3d266/docs/graphics-kext/design.md)；[UniXNU/LLM-Docs MACOS_METAL_BUNDLE_CONTRACT.md](https://github.com/UniXNU/LLM-Docs/blob/eb74408215283c5413c8e44d841238140b181562/en/native-metal/MACOS_METAL_BUNDLE_CONTRACT.md)；[NootedGreen（gpu_bundle_find_trusted→/Library/Extensions patch）](https://github.com/becoolio/NootedGreen)；[nullmoth/nvidia-macos-driver#668（WebKit GPU process 从 /Library/GPUBundles mmap 被沙箱拒绝）](https://github.com/nullmoth/nvidia-macos-driver/issues/668)。
