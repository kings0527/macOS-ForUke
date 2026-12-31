# t5-scout 报告：12-19 黄金配置复现（V2 9ab2d5af / 19 文件 addon）与 V2 二进制对照

范围：只读调查（GitHub API/artifacts、本地仓库与日志、二进制字节）；未改仓库文件、未刷机。
证据分级：**[已核验]** 本地字节/哈希/源码行；**[上游]** GitHub commit/API/文档；**[推断]** 明确标注。
共享产物：`artifacts/t5-9ab2d5af/`、`artifacts/t5-82c2454f/`、`artifacts/SHA256SUMS.txt`、`artifacts/t5-golden-9ab.py`、`artifacts/t5-checks.py`。

---

## 0. TL;DR（给 lead）

1. **12-19 黄金 V2 已找回并落盘**：`NativeMetal 9ab2d5af` = `UniXNU/NativeMetal` main@2026-12-16（PR #75 合并提交），不是 `TongHuaQWQ/NativeMetal`。构建产物来自 `TongHuaQWQ/UniXNU-uke-macOS` Actions **run 50053305573**（branch `nativemetal-ci-9ab2d5af`，2026-12-17 12:30 UTC，success）：`9ab2d5af + .github/patches/a732-on-9ab2d5af.patch`（A732 chip/patch）。
   - artifact `macos27-native-metal-9ab2d5af`（3,393,156 B）→ **今晚 20:35:34 CST 到期**（`expires_at 2026-12-31T12:35:34Z`）；run 50049386702 同 artifact 20:14 CST 到期。**已被本 tentacle 下载保存**：`artifacts/t5-9ab2d5af/`（NativeAdrenoMetalV2.bundle + trust.json）。
   - 实测二进制：15,678,112 B，sha256 `51f33d0e…bdf430f`，CDHash `147baa40391b3ca0b96ceac30a1a7ec67b92be52`，`gpu-build.json`: `native_metal_commit 9ab2d5afa41a32601cbdb9a6d870a22409c403e9`、`rust_toolchain 1.98.0`、`target arm64e-apple-macos15.0`、`mesa_commit 85fda3b3…`。
   - 同时保存 12-19 当天另一版：**run 50482589495 → `macos27-native-metal-82c2454f`**（`82c2454f` = UniXNU/NativeMetal 12-19 10:37 PR #78–#82 UBWC 4.0 + A732 patch；15,898,112 B，sha256 `46b55ed8…1624d`，CDHash `9864d72af4e811c71e9150e9112b611a3b17a348`；到期 2027-01-02）。在 `artifacts/t5-82c2454f/`。
2. **V2 二进制层面排除“marker 检查差异”**：9ab2d5af / 82c2454f / cb282cfd / 7035cd1 四个 V2 的 macOS 结构完全相同——都只含 `NativeAdrenoMetal.publish` 1 处（**都没有 `NativeAdrenoMetalV2.publish` 字符串**）、都有 `NATIVE_ADRENO_METAL_FORCE_PUBLISH`、`NativeAdrenoMetalDevice`、`IOGPUMetalDevice`×5、`IOGPU`×22；`Info.plist` 逐字节相同（`CFBundleIdentifier=org.unixnu.NativeAdrenoMetalV2`、`NSPrincipalClass=NativeAdrenoMetalDevice`、`LSMinimumSystemVersion=15.0`）；均为 arm64e（cputype `0x100000c`/subtype `0x80000002`）ad-hoc 签名（`CS_ADHOC` flags=0x2，ident `org.unixnu.NativeAdrenoMetalV2`）；依赖 dylib 列表一致。
   - 差异仅在：SDK `26.2.0`（9ab/82c，Rust 1.98.0）→ `26.5.0`（cb282cfd/7035cd1，Rust 1.100.1）；`__TEXT` 0xdc8000 → 0xe7c000；**7035cd1 `__DATA` vmsize 0x20000 → 0x94000（BSS 多 ~0x74000 = 464 KiB）**（HW-VSC/新全局静态数据，属正常可加载段，不是 ABI 不兼容）。
   - 当前 7035b addon 的 `GPUBundles/NativeAdrenoMetal.publish` 存在（"1\n"，mode 755）、`trustcache` 含 7035b CDHash `cfa6cee8…`、kernel 发布 `MetalPluginClassName=NativeAdrenoMetalDevice` → **marker/类名/CDHash 均不是当前阻塞**；E2（换 9ab2d5af）是 E1 无效时的对照实验，不是首选。
3. **E1（P0）`gpu-bundle-system=0` 的 boot-arg 预算已算好**（当前 clean payload args = **1002 B**，TOML 总 1464 B；r16-uke DarwinBoot `CommandLine[1024]`；`unixnu` 脚本自检上限 1000 B）：
   - 推荐 **drop 模式**：删 ` data-reset=1` + ` data-fua=1`（Data 卷已建好；12-19 文档明确“日常启动去掉 data-reset=1 与 data-fua=1”），追加 ` gpu-bundle-system=0` → **998 B（≤1000，留 25 B 给 1024 缓冲）**，且明确保留 `bluetooth=0`。
   - 备选 swap（t6 方案）：`bluetooth=0` → `gpu-bundle-system=0` → **1010 B**（boot 时 TOML 是最终 args，删 token 不会回填 board.toml 的 bluetooth=1；缺省=off）。也可行，但 1010 > 1000 的 `unixnu` 自检线（手动改 TOML 不受其约束；DarwinBoot 1023 内）。
   - 仅 append → 1022 B（离 1023 只差 1 B，不推荐）。
   - 已写 `artifacts/t5-golden-9ab.py`：可在一条命令内生成 E1（`--variant 7035b`）或 E2（`--variant 9ab|82c`）的 payload+vendor_boot，并自检 addon 30 文件/ADT GpuAddon/CDHash/args 长度（**本 tentacle 未执行**）。
4. **时间线修正（重要）**：12-19 黄金成功发生在 `e0cfe102`（12-19 12:18，`bluetooth-on-macos` 分支；docs/BRINGUP 提交）之前：当时设备仓**还没有 16K 补丁**（`patches/exp-16k/uke-enable-16k-pg.patch` 首次出现于 `d95ee12c` 12-19 15:10，47 行、无 gpu-bundle 改动）；core 用 `TongHuaQWQ/UniXNU@macos`（`daafee3`，12-6），其 `macos-gpu-bundles.patch` 自 11-11 起就是 `/Library/GPUBundles` + `native_gpu_bundle_protect`（rootless+SF_RESTRICTED），且 `gpubundle-system-extensions-view.patch` 的 `system_view` 默认 0（只有显式 `gpu-bundle-system=1` 才 union）。→ 12-19 成功 = 4K 内核 + 插件留在 `/Library/GPUBundles`。
   - 回归：`TongHuaQWQ/UniXNU-uke-macOS` commit **`82ad1ae6fd`（12-28 04:58:03，wire native 16K ... into series）** 把 `uke-enable-16k-pg.patch` 里的 core hunk 改成 `uint32_t system_view = 1; PE_parse_boot_argn("gpu-bundle-system", &system_view, ...); if (stage==5 && system_view==1)`，头注释加 `Default gpu-bundle-system=1 so WebKit GPU process / replayd map Metal bundle`；`4bf06cc333`（12-28/29）与当前 `main` 保留。→ **clean 12-30 内核（core daafee3 + device 9d1b7b3a/zz324 a5d2a8e）默认走 union**（1255/1338 日志 `owner Data: GPU bundles over /System/Library/Extensions: 0, /Library/GPUBundles covered: 0` 即此分支的 print；`gpu-bundle-system` 字符串在 clean kernel 中计数 1）。
   - 上游它山之石（`UniXNU/UniXNU docs/devices/sheng*.md`，如 sheng.md L552/L1056）：`gpu-bundle-system=1` 让插件只经 union 出现在 `/System/Library/Extensions`、`/Library/GPUBundles` 被盖空 → **IOGPU trusted-bundle check 拒绝插件，WindowServer 在 `WSSystemCanCompositeWithMetal` abort（run64）**，sheng **保持 off**。t3-seam 进一步定位：uke 钉的 core `daafee3` 的 `gpubundle-system-extensions-view.patch` 是旧 49 行版本，缺 upstream 11-28 的 bindfs rootless devvp/mount_label 修复（`3bdecea9` 等），故 union 视图在 uke 上无法通过 `rootless_check_trusted_class`。
   - 备注：用户前提“12-30 改 core patch 为 `/Library/GPUBundles`+rootless”不准确——该行为 11-11 起既有；12-28 改的是设备仓 16K 补丁的默认值。

---

## 1. 12-19 黄金配置的精确复现要素（[上游]+[已核验]）

### 1.1 12-19 设备仓状态
- `TongHuaQWQ/UniXNU-uke-macOS` `bluetooth-on-macos` @ `e0cfe1020b`（2026-12-19 12:18:20，PR #1，`fix(uke): macOS 27.3 build fixes ... & bring-up notes`）；核心 `TongHuaQWQ/UniXNU@macos` = `daafee36c6`（12-6）。
- 该 ref 的 `patches/xnu/series` **无 exp-16k**；`board.toml` 无 `gpu-bundle-system`；`gpu-addon=1`、`gpu-metal=1`（CI/文档用 `gpu-metal=2`）；稳定参数 = `gpu-metal=2 native-ufs-mcq=0 -v -uketextconsole`。
- 16K 补丁 `d95ee12c4b`（12-19 15:10，47 行）首次加入，**不含** gpu-bundle 改动；`82ad1ae6fd`（12-28 04:58）才加入 `system_view=1` 默认。

### 1.2 V2 9ab2d5af artifact 的构建方式
- 分支 `nativemetal-ci-9ab2d5af`（head `c875c1843e`）；workflow `.github/workflows/build-macos27-native-metal.yml`（约 362 行）：
  - core `UniXNU/UniXNU@7b1237932be1c66c85b39ddb702e1473deb1cc3b`
  - `git clone UniXNU/NativeMetal` → checkout `9ab2d5afa41a32601cbdb9a6d870a22409c403e9` → `git apply device/.github/patches/a732-on-9ab2d5af.patch`（293 行；改 `air_to_nir` chip 0x43030b00、`pm4-a740`、`schema`/`rust`、`objc NativeAdrenoMetalV2.mm` 的 `name`/`productName` 返回 A732 文案等）
  - Xcode 26.6（实际 fallback 到最新）、Rust 1.98.0、Mesa `85fda3b3…`、`-target arm64e-apple-macos15.0`、`codesign --force --sign - --pagesize 4096 --identifier org.unixnu.NativeAdrenoMetalV2`
  - 产出 `NativeAdrenoMetalV2.bundle` + `trust.json`（含 cdhash/executable_sha256）。
- run `50053305573`（12-17 12:30 UTC）artifact `macos27-native-metal-9ab2d5af`；run `50049386702`（12-17 12:09 UTC）同 artifact；run `50482589495`（12-19 11:36 UTC）`macos27-native-metal-82c2454f`（branch `nativemetal-ci-82c2454f`，head `2c9ae327`，patch `a732-on-82c2454f.patch`）；run `50505742030`（12-19 15:35 UTC，`nativemetal-ci-82c2454f-pr81`）。
- 下载命令（若需重下，用 50049386702 也行，20:14 前）：
  ```
  gh run download 50053305573 -R TongHuaQWQ/UniXNU-uke-macOS -n macos27-native-metal-9ab2d5af -D artifacts/t5-9ab2d5af
  gh run download 50482589495 -R TongHuaQWQ/UniXNU-uke-macOS -n macos27-native-metal-82c2454f -D artifacts/t5-82c2454f
  ```
- 已验证 `artifacts/t5-9ab2d5af/.../NativeAdrenoMetalV2` 的 sha256/CDHash 与 `trust.json` 完全一致（见 `SHA256SUMS.txt`）。

### 1.3 19 文件 addon 的构成（[推断，文件数算术吻合]）
- 12-19 doc：17 个 V1 addon 文件时代（`artifacts/addon/gpuaddon-macos27.bin`，12-25，count=18，V1-only，`gpu-build.json` 是 V1 的 `metal_source_sha256…`）去掉 4 个 macOS 辅助项（`bootshim/apfs_boot_util`、`bin/unixnu-absentd`、`.skipbuddy`、`test/share/manual-session`）→ 14；再加 V2 bundle 4 文件（Info.plist、MacOS/NativeAdrenoMetalV2、Resources/gpu-build.json、_CodeSignature/CodeResources）+ `GPUBundles/NativeAdrenoMetalV2.publish` 1 = **19**。
  - 即：V1 bundle 5 + V1 marker 1 + Shader Cache.app 5 + LaunchAgent 1 + LaunchDaemons 2 + V2 bundle 4 + V2 marker 1 = 19。与 12-19 doc “同时写入 `NativeAdrenoMetal.publish` 与 `NativeAdrenoMetalV2.publish`” 吻合。
- 现成黄金 19 文件 blob 未在本地/公开 release/Actions 保存（上游 releases v1.0.0/v1.1.0 无 assets；12-19 无 package workflow artifact）→ 用现有 30 文件 `old` addon 换入 9ab2d5af V2 即可等效（GPU 相关 19 文件完全一致；多出的 11 个是 BT/apfs shim/absentd/manual-session 等，不进 GPU 路径）。
- 本地 addon 谱系：
  - `artifacts/addon/gpuaddon-macos27.bin`：18 文件、V1 only（`NativeAdrenoMetal` + `libvulkan_freedreno.dylib` + Turnip），**不是** 12-19 golden。
  - `build/images-final/gpuaddon-extracted.bin`：25 文件、V1 only（+BT sbin/fw）。
  - `build/addon-merge-7035b/old.gpuaddon`：30 文件，V2 **cb282cfd**（`gpu-build.json: native_metal_commit cb282cfd…`，`rust_toolchain 1.100.1`；CDHash `bcb527c1b45a5f9a31745023f369f315403936d7`，二进制 16,197,056 B，sha256 `f88c8f46…`）；旧 trustcache 中该 hash 恰好 1 次。
  - `build/addon-merge-7035b/merged.gpuaddon`：30 文件，V2 **7035cd1** 重签后 CDHash `cfa6cee8131cd73177f6440c4d02823182e6243f`（16,470,624 B，sha256 `32e98ce6…`）；未重签版 `build/addon-merge-7035/merged.gpuaddon` CDHash `7154334a38019f7e422f31c5af1e600f26690c34`（16,374,976 B）。
- `tools/make_clean_addon_v2.py` 已验证可直接用于 9ab2d5af：它从 `OLD_PAYLOAD` 取 old addon+trustcache（含 cb282cfd hash `bcb527c1` 1 次），`--bundle-dir` 传入含 `NativeAdrenoMetalV2.bundle` 的目录即可（本报告的 `t5-9ab2d5af/` 正好符合），替换为 9ab CDHash `147baa40…` 并严格升序校验、插 ADT GpuAddon、重打 vendor_boot。
  - 单独命令：`python tools\make_clean_addon_v2.py --bundle-dir "D:\mipad\.pi-board\fields\uke-macos-gpu-loader--field-1798696567048\artifacts\t5-9ab2d5af" --tag 9ab-g0`（输出 `build/images-clean/payload-clean-addon-9ab-g0.img` + `vendor_boot-clean-addon-9ab-g0.img`，args 仍 1002 B 无 gpu-bundle-system）。
  - 再叠加 E1 的 `gpu-bundle-system=0` 与 args 裁剪：用 `artifacts/t5-golden-9ab.py --variant 9ab --arg-mode drop`（一步完成，含自检）。

---

## 2. V2 四版本二进制对照（[已核验]，直接字节解析）

| 版本 | 来源 | 二进制大小 | sha256(前16) | CDHash | SDK minos/sdk | Rust | __TEXT | __DATA vmsize | __LINKEDIT |
|---|---|---|---|---|---|---|---|---|---|
| 9ab2d5af | `t5-9ab2d5af/`（run 50053305573） | 15,678,112 | `51f33d0e59497a33` | `147baa40391b3ca0b96ceac30a1a7ec67b92be52` | 15.0 / 26.2.0 | 1.98.0 | 0xdc8000 | 0x20000 | 0xa8000 |
| 82c2454f | `t5-82c2454f/`（run 50482589495） | 15,898,112 | `46b55ed8fc09c55f` | `9864d72af4e811c71e9150e9112b611a3b17a348` | 15.0 / 26.2.0 | 1.98.0 | 0xdf8000 | 0x20000 | 0xac000 |
| cb282cfd | `old.gpuaddon` | 16,197,056 | `f88c8f46f79730a7` | `bcb527c1b45a5f9a31745023f369f315403936d7` | 15.0 / 26.5.0 | 1.100.1 | 0xe3c000 | 0x20000 | 0xb0000 |
| 7035cd1（7035b 重签） | `merged.gpuaddon` | 16,470,624 | `32e98ce6bcbc4566` | `cfa6cee8131cd73177f6440c4d02823182e6243f` | 15.0 / 26.5.0 | 1.100.1 | 0xe7c000 | **0x94000** | 0xb4000 |

公共事实（四者一致）：
- Mach-O `cputype 0x100000c` / `cpusubtype 0x80000002`（arm64e），`MH_BUNDLE`（filetype 8），LC_BUILD_VERSION platform=1（macOS），minos 15.0，LC_CODE_SIGNATURE flags=0x2（ad-hoc），identifier `org.unixnu.NativeAdrenoMetalV2`；DYLIB 顺序完全一致（libobjc、libz、Foundation、Metal、IOSurface、IOKit、**IOGPU**、libc++、libSystem、CoreFoundation）。
- 字符串命中：`NativeAdrenoMetal.publish`=1，`NATIVE_ADRENO_METAL_FORCE_PUBLISH`=1，`NativeAdrenoMetalDevice`=3，`IOGPUMetalDevice`=5，`IOGPU`=22；**四者都没有** `NativeAdrenoMetalV2.publish`、`registerAcceleratorService`、`MetalPluginClassName`、`deviceWithAcceleratorPort` 字符串（后两者由 IOGPU/Info.plist 侧承担；V2 二进制内不存在 V2.publish 检查）。
- 9ab/82c 的 `IOGPUMetalDevice` 上下文与 cb/7035 逐字符相同：…`NativeAdrenoMetal.publish.NATIVE_ADRENO_METAL_FORCE_PUBLISH.NMV2MetalDevice.MTLDeviceSPI.B24@0:8:16.IOGPUMetalDevice`… → marker 检查函数的 macOS 调用点未变（与 t1/t2 源码 diff 结论一致）。
- `Info.plist` 四者逐字节相同（628 B，sha256 `7c39c4d6…5dc8b`）：`CFBundleExecutable NativeAdrenoMetalV2`、`CFBundleIdentifier org.unixnu.NativeAdrenoMetalV2`、`NSPrincipalClass NativeAdrenoMetalDevice`、`LSMinimumSystemVersion 15.0`。
- 结论：**9ab2d5af→cb282cfd/7035cd1 之间没有 marker/类名/签名/ABI 的硬回归**；7035cd1 仅多 ~0.8 MB 代码 + 0x74000 BSS（A732 新特性）。若 E1（`gpu-bundle-system=0`）后仍 o0，再怀疑 7035cd1 运行时新代码（如 A732 VSC/GMEM/新 UBWC 路径）或 Rust 1.100 生成代码；E2 用 9ab2d5af+`gpu-bundle-system=0` 可一次性二分。
- 注：`NATIVE_ADRENO_METAL_FORCE_PUBLISH` 是进程环境变量（launchd 启动的 WindowServer 不会继承），marker 文件已在 addon 中（2 B "1\n"），env 兜底对 WindowServer 无意义，无需折腾。

---

## 3. E1 boot-arg 预算与安全编辑（[已核验]）

- 当前 clean payload `/EFI/UniXNU/unixnu.toml` = 1464 B，`entry[0].args` = **1002 B / 66 tokens**（含 `owner-dataprotect=1 gpu-addon=1`、`data-reset=1 data-fua=1`、`bluetooth=0`；**无** `gpu-bundle-system`）。
- 限制：`gh-repos/UniXNU-core/scripts/unixnu/payload.py:38-40` 注释与断言：DarwinBoot 把 cmdline 拷进 1024 B 缓冲、>1000 B 拒绝；`DarwinBoot_r16-uke.c:1093,1132-1138`：`CommandLine[1024]`，`Index >= 1023` 打印 `DARWINBOOT: boot args rejected at %lu` 并拒绝。→ **实际可接受上限 1022 字符 + NUL**；但保持 ≤1000 最稳。
- 三方案（`t5-checks.py` 实测长度）：
  | 方案 | 操作 | 结果长度 | ≤1000 | 备注 |
  |---|---|---|---|---|
  | **drop（推荐）** | 删 ` data-reset=1`、` data-fua=1`，追加 ` gpu-bundle-system=0` | **998 B** / 65 tok | ✅ | 保留 `bluetooth=0`；Data 卷已建好（12-19 doc：日常启动去掉两项）；留 2 B 余量到 1000、25 B 到 1024 |
  | swap（t6 方案） | 删 ` bluetooth=0`，追加 ` gpu-bundle-system=0` | 1010 B / 66 tok | ❌(自检线) / ✅(DarwinBoot 1023) | 安全前提：TOML args 是最终列表、不含 board 的 bluetooth=1；缺省 bluetooth off（BluetoothProbe.cpp:656） |
  | append | 仅追加 | 1022 B | ❌ | 仅差 1 B 到 1023，不推荐 |
- 注意：`data-reset=1` 当前导致每轮丢弃 Data overlay 重新 seed（所以每轮都 “30 files, 30 written” 并重跑首次初始化）；改 `gpu-bundle-system=0` 若保留 `data-reset=1` 也无碍，只是多写 17.86 MB + 初始化慢。drop 模式去掉它更接近日常启动。
- 不要 `gpu-bundle-system=1`：clean 内核已默认 1（union+cover）；显式 =1 与默认等价；社区 sheng 文档记录 union 下 IOGPU 拒绝插件、WindowServer abort，保持 off。
- 改后预期日志（验证指标）：
  - **不再出现** `owner Data: GPU bundles over /System/Library/Extensions:`（该 print 只在 `system_view==1` 分支）；`owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)` 仍应有（注意 16 KiB 快照可能吞掉，见 t6 报告；可用 `data-reset=0`/多轮或缩短启动日志观察）；
  - `owner Data: GPU shader cache ... shown at /Library/GPUBundles/NativeAdrenoMetal.cache: step 4, 0`（covered=false 分支）仍出现；
  - `UKE GPU3: M a5.0/0.ffffffff k0 s5/0 r1 o≥1/0/<closes> n<…>`；`UKE GPU4: K<非0>`（插件 marker 1 started/2 symbols/3 opened）；`UKE GPU7/8: R…/T…`（插件自报）；
  - `S` 行出现 `WindowP…`（type 0x4147 成功 open）而非只有 `WindowF0`；
  - WindowServer 启动 >2 分钟不再 `AMFI: Denying core dump ... WindowServer` / `EXC_CORPSE_NOTIFY`，屏幕由 textconsole handOff 到桌面（12-19 文档：`-v -uketextconsole` 必须保留，等 `NativeLegacyDisplay::handOffConsole()` 切图形）。
  - 若 `o>0` 但屏幕仍黑/崩：看 GPU7/8、handOffConsole 相关行；若出现 AMFI kill（CDHash 不在 trustcache）→ 查 trustcache（7035b 已有 `cfa6cee8`）或换 9ab（`147baa40`，E2 用 `make_clean_addon_v2.py` 自动换 hash）。

---

## 4. 直接回答 6 个问题（精炼；细节见 t6/t3/t4 报告）

1. **上游已知根因/修复/回归**：无针对 uke `o0` 的独立 issue；但 **12-28 `82ad1ae6fd` 把 16K 补丁默认值翻成 `gpu-bundle-system=1`** 是明确回归；core 侧 sheng 设备记录（`UniXNU/UniXNU docs/devices/sheng*.md`）明确记载 `gpu-bundle-system=1` → union → IOGPU trusted-bundle check 拒绝 → WindowServer abort，保持 off。上游 `UniXNU/UniXNU` 11-28 有 bindfs rootless devvp 修复（`3bdecea9` 等）及 PR #387（union 视图文件被 authenticated-open fallback 误判），uke 钉的 `daafee3` 缺这些；`Allenwdk/UniXNU-uke` PR #12 记录 `MetalPluginClassName` 不匹配 → 同类 abort（当前 uke 已发布正确类名，非此因）。12-19 成功对应 core `daafee3` + 12-19 设备仓（无 16K 默认 union）。→ 立即可验证：E1 `gpu-bundle-system=0`；持久修复：回退 `82ad1ae6` 默认值或把 11-28 bindfs/rootless 修复同步进 uke core。
2. **V2 9ab→cb282cfd→7035cd1**：二进制层无 marker/Info.plist/签名/ABI 回归；差别仅在 SDK/Rust/体积/BSS（见 §2）。9ab2d5af artifact 已取得（`t5-9ab2d5af/`，今晚 20:35 到期，已落盘）；82c2454f 也已落盘。回退对照命令见 §1.3 / `t5-golden-9ab.py`。
3. **IOGPU 加载与信任**：`+[IOGPUMetalDevice registerAcceleratorService:]` 在 `/Library/GPUBundles` 与 `/System/Library/Extensions` 依次找 `<MetalPluginName>.bundle`，`gpu_bundle_find_trusted` 做 `rootless_check_trusted_class(bundle,"KernelExtensionManagement")`（SIP 关，或 authenticated root volume，或 rootless 只允许 KEM 写）。uke 上内核把 addon `GPUBundles/` 写到 Data `/Library/GPUBundles` 并给文件+各级目录设 `com.apple.rootless=KernelExtensionManagement` + `SF_RESTRICTED`（`macos-gpu-bundles.patch`，`protected 36 (0)` 即成功）。默认 `gpu-bundle-system=1` 时 `/Library/GPUBundles` 被空目录盖住，只剩 `/System/Library/Extensions` 的 union 视图 → 该视图上 rootless/trust 检查在旧 core 上失败（sheng run64 佐证 + t3 的 bindfs devvp 缺失分析）。验证：内核日志 union 行消失 + `GPUBundles stage 5, status 0, protected 36 (0)` + 心跳 `o>0/K>0` + `S WindowP`；`kmutil` 在设备上被 AppleImage4 entitlement 拒（1255 日志），不可用；无 SSH 时读不到 Data 卷文件属性，只能靠日志/心跳间接验证。
4. **`o0`/`n`/崩溃**：`a`=`native_gpu_addon_stage`（不是 AGX/版本）；`o`=`d.opens`（仅 type 0x4147 插件 open 成功才 ++），`n`=`MetalPluginName` 属性读次数（每次 WS 启动 +1），`K`=插件进度 marker（0=插件代码从未运行）；`k0`=IOGraphicsFamily kext load 成功；`s5/0 r1`=publish 成功。WindowServer 崩溃是 **插件加载失败 → 无 Metal 设备 → `WSSystemCanCompositeWithMetal` abort**，不是 `NativeLegacyDisplay: display object not attached`（后者是启动链既有良性告警，12-19 正常桌面时也有，见 t6 报告）。最小诊断：E1 后看 `o>0/K>0/S WindowP/AMFI corpse`；要真崩溃文本需 macOS 内 `/Library/Logs/DiagnosticReports/WindowServer-*.ips`（当前无 SSH）× 或临时内核打印 proc_exit 状态。
5. **7035b 为何无 addon 日志却 a5.0**：**不是跳过，是 UkeLastLog 只快照 msgbuf 最新 16,352 B、每 2 s 一条**；7035b 的 addon 打印落在 38.03–38.46 s 盲区（seq1 止于 38.029475 `App cryptex`，seq2 始于 38.458448 `UKE BATTERY subscribe`，中间正逢 sheng-src/battery 高输出），被挤出 16 KiB 尾窗；`a5.0` 只能由 `native_owner_macos_gpu_addon()` 探测 `/Library/GPUBundles/NativeAdrenoMetal.bundle/Contents/Info.plist` 成功写入 → 安装确实执行。`a5.0` 的 `a`=addon 挂载 stage，`5`=mounted/own file visible；`0.ffffffff` 的第二字段是 `native_gpu_addon2_stage/status=0/-1`。证据与字节级证明见 t6 报告 §1（`ukelog-135158.bin` seq1/seq2 原始字节、`UkeLastLog.c:415-418/478-506`）。另外 12:55/13:38 的 addon 行是真实记录（12:55 安装发生在 39.35–40.01 的 burst 之后，恰好落入窗口）；11:35/12:00 的 `UKE GPU addon` 行则是脏窗口残留（当时 payload 无 addon blob，clean 启动未写新记录）。
6. **优先级实验**：
   - **E1（P0，唯一必须先做，2 分钟，零重编）**：`gpu-bundle-system=0`（drop 模式 998 B）。改点 = clean payload `unixnu.toml` args；验证 = union 行消失、`M o>0`、`K>0`、WS 不再崩、桌面 handoff。预期成功概率高（12-19 成功路径 + sheng 同款 + t3 根因链）。
   - **E2（P1，仅 E1 后 o 仍 0）**：换 9ab2d5af（或 82c2454f）golden V2 + 同样的 `gpu-bundle-system=0`；`t5-golden-9ab.py --variant 9ab`（或 `82c`）；验证同 E1。9ab 为 12-19 实机验证过的二进制，CDHash 147baa40… 由脚本自动换入 trustcache。
   - **E3（P2，持久修复）**：回退 `82ad1ae6` 的默认值（`system_view=0` + 显式 arg），或把 upstream 11-28 `3bdecea9`/`60f73051`/`dee11203` 的 bindfs rootless devvp/mount_label 修复同步进 uke core 后让 union 可被 trust；或给 `/Library/GPUBundles` 放行 WebKit/replayd sandbox profile（长期，解决 =0 后 WebKit GPU 进程拿不到 Metal 的 12-19 已知局限）。
   - **E4（诊断，仅 o>0 后仍崩）**：读 GPU7/8 宽行；macOS 内取 WindowServer `.ips`；临时内核 proc_exit 打印。
   - 不建议：`gpu-bundle-system=1`（已默认且有害）；无谓改 `NATIVE_ADRENO_METAL_FORCE_PUBLISH`（launchd 不继承）；盲目重签 7035cd1（已重签且 CDHash 在 trustcache）。

---

## 5. 产物与到期
- `artifacts/t5-9ab2d5af/`：9ab2d5af V2 bundle + trust.json（15,678,112 B，CDHash `147baa40…`，sha256 `51f33d0e…`）。
- `artifacts/t5-82c2454f/`：82c2454f V2 bundle + trust.json（15,898,112 B，CDHash `9864d72a…`，sha256 `46b55ed8…`）。
- `artifacts/SHA256SUMS.txt`、`artifacts/t5-checks.py`（trustcache/args 长度只读核验）、`artifacts/t5-golden-9ab.py`（E1/E2 生成脚本，未执行）。
- 上游 artifact 到期：`macos27-native-metal-9ab2d5af`（50053305573）2026-12-31 20:35 CST；`50049386702` 20:14 CST；`82c2454f` 2027-01-02。本地副本已保存，不受到期影响。
- 关键上游链接：
  - 9ab build run: https://github.com/TongHuaQWQ/UniXNU-uke-macOS/actions/runs/50053305573
  - 82c build run: https://github.com/TongHuaQWQ/UniXNU-uke-macOS/actions/runs/50482589495
  - 回归 commit: https://github.com/TongHuaQWQ/UniXNU-uke-macOS/commit/82ad1ae6fd0e80d343cfa208631693e43596c00e
  - 12-19 设备仓: https://github.com/TongHuaQWQ/UniXNU-uke-macOS/tree/e0cfe102
  - 12-19 PR: https://github.com/TongHuaQWQ/UniXNU-uke-macOS/pull/1
  - sheng 实机记录（core `docs/devices/sheng.md` L552/L1056）与 `UniXNU/UniXNU` PR #387、`Allenwdk/UniXNU-uke` PR #12（t3/t6 已引）。
