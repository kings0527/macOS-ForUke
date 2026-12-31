# t3-seam 核查报告（2026-12-30 10:5x CST）

范围：Q1 fork vs 上游 16K 配置差异的逐项判定；Q2 r16-uke DarwinBoot 编译/ADT/对齐/Entry.S 证据；Q3 若仍失败的原因排序与不额外耗 retry 的诊断。只读核查，未改仓库文件、未刷机；所有派生文件只写入共享 artifacts 目录。

## 0. 最重要的新事实

- **run 52503695800（pkg-16k @ 36eec6f）已于 12-29 19:28:10 CST 成功**（created 10:44:22Z, updated 11:28:10Z, conclusion=success）。artifact `images-macos-27.3-uke` id **18138629554**，103,962,531 B，created 11:27:54Z，未过期。`gh auth status` 说 keyring token invalid，但 `gh auth token` 给出的 40 字符 token 实测可用（`gh api`/下载）；未认证 api.github.com 也返回了 run 信息。
- 新 artifact 已被 peer 下载到 [`run52503695800-art.zip`](D:\mipad\artifacts\t4-audit\run52503695800-art.zip)（103,962,531 B，sha256 `cbbceb18…`），无需重下。我独立解压到 artifacts/r16verify 并核对了 run log 列出的全部哈希。
- **设备 717d9bc1 现在在 fastboot**，但 `getvar` 处于残缺状态：只有 `product=uke`、`slot-successful:a/b=no`、`partition-size:boot_a=0x6000000` 与 `fastboot oem device-info` 应答；`battery-voltage`/`current-slot`/`slot-retry-count:a`/`slot-unbootable:a`/`max-download-size`/`version` 全部 `FAILED (remote: 'GetVar Variable not found')`。`oem device-info`：Verity true / Device unlocked true / critical unlocked true / Charger screen enabled true。→ 现在无法读电量、当前槽、retry；刷机需显式写 `boot_a`/`vendor_boot_a` 并 `set_active a`，且要意识到电量不可知（设备自 12-29 19:10 起在 fastboot，已 ~15.5 h）。
- 新构建确实包含 r16-uke + 32MiB 对齐 + 64 槽（见 Q2），但 **17:38 那次失败是「panic_region 开 + 旧 loader/2MiB」同时存在**，`42f4fc0`（仅关 panic_region、仍旧 loader）的 run 52501620369 被取消、从未上机。所以上一轮"旧 loader 是根因"在实验上并未被单独隔离；新构建同时修了这两项。

## 1. Q1：fork 与上游 16K 配置的差异（TOML 全量 flatten 对比 + 工作流证据）

### 1.1 上游 origin/main 的"16K 已验证"并未接线到自动化

- `origin/main` 现在已到 **f1c1674（2026-12-30）**，不是 7560d9c；12-29/30 新增的 commits 是 wifi/auth/battery/ota/touch/als/ci/readme 等，无 pre-console 修复（唯一碰内核的是 `uke-enable-16k-pg.patch` 与 opt-in auth-store 补丁）。
- `origin/main:README.md` L111/L252 声称 "32 MiB-Aligned for 16K"、DarwinBoot `r16-uke`，`patches/exp-16k/darwinboot-32mb-block.patch` 也存在并写明原因（`Kernel.Base=0xfffffff007004000 → mod 32MiB=0x1004000`；`16 KiB XNU start.s & arm_vm_init.c:1422 require Address % 32 MiB == Kernel.Base % 32 MiB`）；但 grep 全树，除 README 与补丁本身外**没有任何 workflow/脚本引用 r16-uke/510e17d/SIZE_32MB/darwinboot-32mb**。
- `origin/main:.github/workflows/build-uefi.yml`：checkout core `macos`（= daafee36，其 DarwinBoot gitlink 仍是 80d1695）→ `git submodule update --init drivers/DarwinBoot` → `build_uefi.py -d uke -r DEBUG`（不传 `-s`，SB 默认关；脚本内固定应用 5 个 Mu 补丁）→ 自打包 `gzip(BootShim+FD) + raw uke.dtb`。它**既不会拿 r16-uke，也不打 32MiB 补丁**。
- `origin/main:package.yml` 更旧：pin core 1b9e53a2（11-11）、uefi-uke 用 Allenwdk 默认分支、无 r16-uke/32MiB/M cluster/dtb 处理；照它构建根本到不了 16K 已验证配置。
- 结论（推断级，证据为 README + 未引用补丁 + 时间线）：上游维护者的 16K 实机验证只能来自**本地手工**（在子模块 checkout r16-uke + 手工打 `darwinboot-32mb-block.patch`，UEFI 用 `build_uefi.py` 默认 SB0+5 补丁，再用 `build-uefi.yml` 的打包方式自装 boot.img，或 `unixnu bootimg`）。我们的 run 52503695800 精确复现了这套前提（SB0 + 6 补丁 + r16-uke + 32MiB）。**但上游 CI 的产物不等于已验证配置**，不要把它当对照基线。

### 1.2 上游验证 UEFI 的 Mu 补丁/SB 与我们的关系

- `build_uefi.py` L487/L509：默认自动应用 `Auth-Service/Boot-Manager/Timer/Usb-Bus/Cpu-Exception-Persist` 5 个 Mu 补丁；`-s` 才开 SecureBoot（默认关）。上游 `board.toml` 的 `ENABLE_SECUREBOOT="1"` 只在走 `unixnu build firmware` 时生效，而该路径只应用 `patches` 列出的 1 个 `Gic-Spurious` —— 两条上游路径本身不自洽。
- 我们的 fork：`board.toml [firmware.patches]` = Gic-Spurious + 5 Mu 补丁（共 6 个），`ENABLE_SECUREBOOT="0"`；run log L2447-2461 实证：6 个 patch 依次 apply 成功，build 参数 `-D ENABLE_SECUREBOOT=0 -D DEVICE_MODEL=uke -D MEMORY_PROTECTION=TRUE ... DEBUG CLANGPDB FD_SIZE=0x500000 FD_BLOCKS=1280`。**且 17:38 那次（SB0+6 补丁+旧 loader）已走到 handoff、内核 entry 并画了蓝/洋红带** → SB0 / 6 补丁不是 console 前静默死的原因。

### 1.3 board.toml 全部差异（tomllib flatten，upstream_board.toml vs fork board.toml）与判定

| 差异 | upstream | fork | 判定 |
|---|---|---|---|
| `[bootimg] dtb` | 无该键 | `build/uke/uke.dtb`（workflow 把 stock vendor_boot DTB 复制到该路径） | **不阻塞**（见下） |
| `ENABLE_SECUREBOOT` | "1" | "0" | 已排除：17:38 以 SB0 走到内核 entry |
| `[firmware.patches]` 5 个 Mu 补丁 | 无（仅 Gic-Spurious） | 有 | 已排除：17:38 已进内核 |
| `gpu.firmware_pins.gen71100_zap.mbn.sha256` | `78530c38…` | `12949928…`（本机 stock zap） | 低风险；GPU 初始化远晚于 console，非 pre-console 嫌疑 |
| `payload.kernel_args` | 多 `offline-legacy-cpu-present=1` | 少这一项（默认值即 1） | 中性（board.toml 注释：默认 1） |
| `payload.runtime.enabled` | false（注释是旧内核未开 owner 配置） | **true** | 见 1.5；fork defconfig 与 upstream 相同且已开 OWNER_*，seed UUID 校验在构建期已通过 |
| `payload.runtime.data_gib` | 192 | 87 | 本机 128GB 分区几何；非 pre-console |
| `payload.timeout` | 无（默认） | 0 | 仅菜单：timeout=0 立即启 default（Menu.c:152），不参与内核；但注意 xnu 若 return，timeout=0 可能立刻再次自动尝试 |
| `userdata.last_lba` | 58988538 | 30709754 | 本机分区几何；非 pre-console |
| `[payload.adt] panic_region` | 注释（off） | 注释（off） | 新构建两方一致；17:38 时 fork 是开着的（见 1.4） |

`owned_memory_size=0x130000000`、`owned_memory_excluded_ranges=64`、`owned_memory_outside_ranges=64`、`loader_inputs=true`、`dram_base/size`、`root_match_volume_uuid`（`84581E99-…`）在两边完全一致（36eec6f 已把 16→64 对齐）。

### 1.4 17:38 失败的混杂因素（必须写进结论）

- 17:38 跑的是 run 52480758051（boot sha `39488ff0…`，payload sha `9abc33de…`，旧 DarwinBoot 80d1695、BLOCK_SIZE=2MiB、excluded 16 槽、**panic_region = 0x9FFE00000:0x200000 开启**）。上游 board.toml 对该项的注释明说："with the node + the size property present the kernel dies before the console (b156 vs b158, and again after ... 0xFF800000 in b175)"。所以 17:38 的死完全可能只由 panic_region 引起。
- 但旧 loader 另有独立机制会死：BLOCK_SIZE=2MiB 时 `Candidate = ALIGN(Start,2MiB)+(Kernel.Base & 0x1FFFFF)`，`0x1004000 & 0x1FFFFF = 0x4000`，候选只保证 ≡0x4000 (mod 2MiB)，而 16K XNU 要求 ≡0x1004000 (mod 32MiB)；高 bank 起点 0x880000000 是 32MiB 对齐，所以旧 loader 落在 0x…004000 (mod 32MiB)，除非恰好 ALIGN 后为 16MiB 偏移，否则必不满足 `arm_vm_init.c:1422`。这解释了三色带（已到 MMU 使能）后无 console。
- 旧 loader 还固定用 config window 0x130000000 (4.75GiB)/单 run 整块 `AllocatePages`；r16-uke 改为 window-auto（8GB 高 bank 0x880000000..0xA00000000 → 6GiB，含 excluded 表）+ 只分配 head + outside 表。因此新构建同时改动了 **4 个因素**：old→r16-uke、2MiB→32MiB、16→64 槽、panic off。若新构建成功，功劳无法在实验上唯一归因；但 32MiB 一致性要求有 `darwinboot-32mb-block.patch` 的独立文字证据。

### 1.5 本轮新构建仍与上游不同的项（若仍失败，这些是剩余嫌疑）

- `[payload.runtime] enabled=true` + `data_gib=87` + `--data-ramdisk seed/data.dbr`：payload 里带 `kernel.macho.vroot`（1,712 B，已校验 envelope：`VROOTB01`, ver 1, count 3, u64@24==1712==len）、`trustcache`（451,556 B，count 4）、`scratch-data.img`、`gpuaddon`（17,718,888 B，NGPUADD2 count 30，len==u64@16）。旧 loader 也校验 vroot/gpuaddon/trustcache（main.c L829-837 有同样逻辑），17:38 已通过这些检查并进了内核 → 这些不是新变量；但 owner-data/root-policy 的内核路径只有走到 BSD 初始化后才活跃，pre-console 风险低。
- 新 args（见 1.6）里 `data-reset=1 data-fua=1`、`gpu-metal=2`、`bluetooth=0`、`native-ufs-mcq=0` 与官方 4K/16K bring-up 清单一致；**没有** `dpu-ubwc=2`（42f4fc0 的 dispatch 已去掉），**没有** `offline-legacy-cpu-present=1`（默认 1）。65 tokens / 973 B / timeout=0 / default=xnu（我从新 payload 的 `/EFI/UniXNU/unixnu.toml` 直接读出，见 artifacts/r16verify）。
- `[bootimg] dtb` 细节：`device/firmware/vendor_boot/uke.dtb`（1,885,961 B）其实是 **4 个首尾相接的 FDT**（totalsize 475,426 / 474,875 / 467,690 / 467,970）。`patch_dtb()` 用 `fdtput` 改写后 libfdt 把文件重写成仅第一个 FDT+2 个 dtb_node 补丁 = 475,578 B（sha `74c598d0…`）；上游 `build-uefi.yml` 则把原始 1,885,961 B 整个追加。**新旧两次 run 的 boot.img 内嵌 DTB 都是 `74c598d0…`（== build/images-final/bootfinal.dtb），没变**；17:38 在此 DTB 下 UEFI 正常到 handoff，故非 pre-console 原因。仅列为"与上游打包差异"。
- fork 的 patch series 比 origin/main 旧：缺 `patches/xnu-12377/apple-auth-store-inject.patch`、`csops-entitlements-teamid.patch`（opt-in，defconfig 未开）、`patches/xnu/series` 新增行；`uke-enable-16k-pg.patch` 上游改成了 2.5/4.0 GiB 自适应（8GB SKU 两者都取 2.5 GiB=163840 pages，等价）；`configs/` 与 origin/main 无 diff。→ 8GB 上无功能差异。
- `[payload.adt]` 已核对新 payload 的 19,924 B ADT：E×3 + M×4 + P×1 的 `cluster-type` 正确，无 `pram`/`embedded-panic-log-size`。

## 2. Q2：r16-uke DarwinBoot 在 uefi-uke(PR7) + EDK2 下能否编译/通过 ADT 检查

**能，且 run 52503695800 已实证。**

### 2.1 编译/链接证据（run log 0_package.txt）
- L1471-1511：step 13 `cd UniXNU/drivers/DarwinBoot; git fetch --depth 1 origin 510e17d…; git checkout --force 510e17d…`；输出 `HEAD is now at 510e17d`、`DarwinBoot r16-uke: 510e17d …`、`27:#define BLOCK_SIZE         SIZE_2MB`，随后 step 14 正则替换打印 **`DarwinBoot BLOCK_SIZE -> SIZE_32MB`**（assert n==1 通过）。
- L1536 及后续多次出现 `== submodules: drivers/DarwinBoot has local changes, not updated`：`unixnu tree` 的 submodule 更新**没有覆盖**被 checkout 成 510e17d 且带本地改动的子模块 → build 用的是 r16-uke + 32MiB 源码。
- 模块解析：core `components.toml` DarwinBoot `path=drivers/DarwinBoot`；`components.resolve()` 优先用本地目录（`Module(..., path, 'base')`）；`tree.assemble()` 把 `tree/drivers/DarwinBoot` symlink 到 `UniXNU/drivers/DarwinBoot`；`board.toml [firmware] packages` 含 `{tree}/drivers/DarwinBoot`。`firmware.py` 的 preflight `check-uke.py` 与 `unixnu build firmware` 都在同一 tree。→ 编译的确实是 r16-uke。
- L2433-2447：`== package: UniXNU` → `== payload` → `== firmware: uefi-uke` → `build -p …/uke.dsc -a AARCH64 -b DEBUG -t CLANGPDB -n 3 -D FD_BASE=0xa7100000 -D FD_SIZE=0x500000 … -D ENABLE_SECUREBOOT=0 …`（Gic-Spurious + 5 Mu 补丁全部 apply 成功）→ `firmware: …/FV/SILICIUM_UEFI.fd` 成功。
- 产出（L2440-2469）：`kernel.macho 141,279,232 → kernel.macho.lzma 25,127,678 B`；`payload.img` 80 MiB sha `3625be35…`；`boot.img` 1,163,264 B sha `01b9a2fb…`（较旧 1,155,072 B 大 8 KiB）；kernel.macho sha `f2ae5c45…`；artifact 18138629554。若 `DarwinFlush`/入口符号或 Lzma/MemoryWindow/LoaderInputs 有链接/编译问题，firmware 步骤必失败。
- `DarwinBoot.inf` 已含 `Entry.S` 与 `Lzma/*`、`MemoryWindow.h`、`LoaderInputs.h`；`WindowSize.h` 未列 `[Sources]` 但存在（427 B，`size >= 0x10000000 && <= 0x400000000 && !(size & 0x1fffff)`），`#include "WindowSize.h"` 同目录可解析，非问题。

### 2.2 产物二进制证据（我独立解压 run 产物）
- boot.img 头：`ANDROID!`, kernel_size 1,154,294, ramdisk 0, header_version 4；kernel 区 = gzip(BootShim 192 B + FV 0x500000) 678,716 B + 追加 DTB 475,578 B；解压 gzip 得 `new-kernel.bin` 5,243,072 B (sha `806b48d1…`)；旧 boot 解压得 `old-kernel.bin` (sha `61dc8867…`)。`_FVH` 在 232（FD 起点 192），FvLength 0x500000，LZMA GUIDed section 在 55480（新旧同位置）。
- LZMA 解压后的内层 FV（peer 的 `FD_new_parsed.bin.blob`，与我的 new-kernel 同源，24,230,960 B vs 旧 24,106,932 B）中：新 FD 含 `window auto`(10), `loader v2 installed`(5), `payload disk`(10), `initrd buffer`(5), `free memory outside the window`(5), `excluded ranges`(5), `NO WINDOW`(10), `window head`(5), `payload disk not located`(5), `dxe-hole`(5), `outside-bs`(5), `A green square in the bottom-right`(5)；**旧 FD 这些全部为 0**（旧只有 loader v2 installed / boot refused / NO WINDOW 等 main 版字符串）。→ 新 boot_a 里确实编进了 r16-uke，非仅 log 声称。
- `SIZE_32MB` 常量本身无法从压缩 FV 直接看；证据链 = step14 正则替换打印成功 + 顺序在 build 之前 + `submodules … has local changes, not updated` + FD 中 r16-uke 符号。另外 r16-uke 的 `AllocateSpan`/`DarwinWindowStart` 调用的 `BLOCK_SIZE` 即该宏。

### 2.3 ADT 契约（r16-uke 源码 vs 新 payload 实际 ADT）
- 源码要求（511e17d DarwinBoot.c / MemoryWindow.h / LoaderInputs.h）：
  - `darwinboot-memory-excluded`：`Length >= 16 && Length % 16 == 0 && IsZeroBuffer` → `ExcludedCapacity = Length/16`（任意槽数，无上限宏；64 槽=1024 B 合法）。
  - `darwinboot-loader-inputs`：**必须恰好** `DARWIN_INPUT_COUNT(2) * 32 = 64 B` 且全零。
  - `darwinboot-memory-outside`（`FindOutsideTable`）：长度 ≥16、%16==0、全零、不越过树尾 → capacity=Length/16。
  - `darwinboot-memory-size`：8 B 且 `DarwinWindowSizeValid`（256MiB..16GiB，2MiB 对齐）；本配置 0x130000000 合法。
  - `AdtNode` 解析结束必须 `Offset == TreeSize`，否则 `EFI_COMPROMISED_DATA`。
- 核心 `scripts/unixnu/devicetree.py` L319-354：`owned_memory_size` → u64；`owned_memory_excluded_ranges(64)` → `bytes(16*64)=1024`；`loader_inputs` → `bytes(64)`；`owned_memory_outside_ranges(64)` → `bytes(16*64)=1024` + `darwinboot-memory-outside-kept`（80 B 保留 5 对，loader 不读）。
- 新 payload ADT 实测（我写入 [r16-artifact.adt]，sha `cc604f02…`，并确认其逐字节存在于 new-payload.img 偏移 65,311,744）：
  - size 19,924，parse end 19,924 == size ✔
  - `/device-tree/chosen/darwinboot-memory-size` len 8 = `0x130000000` ✔
  - `darwinboot-memory-excluded` len **1024**, nonzero **0**, mod16=0 ✔（64 槽）
  - `darwinboot-loader-inputs` len **64**, nonzero 0 ✔
  - `darwinboot-memory-outside` len **1024**, nonzero 0 ✔
  - `darwinboot-memory-outside-kept` len 80（未知属性，AdtNode 忽略；名字 31 字符+NUL 与 FindOutsideTable 的 32 字节名不相等，无误匹配）
  - 无 `pram` / `embedded-panic-log-size`（panic_region 已关）✔
  - cpu `cluster-type`：E×3 / M×4 / P×1 ✔
- 新 payload 其它 r16-uke 运行时校验对象：`unixnu.toml`（timeout=0, default=xnu, 65 tokens/973 B，title Native 16K XNU；extras 全在，无 dpu-ubwc=2/offline-legacy-cpu-present）；`kernel.macho.vroot` 1,712 B（VROOTB01, ver1, count3, u64@24==len ✔）；`trustcache` 451,556 B（count=4）；`gpuaddon` 17,718,888 B（NGPUADD2, count=30, u64@16==len ✔）。全部满足 r16-uke Boot() 的前置检查。
- **ADT 解析通过**；但"通过 ADT 检查"≠"通过运行时窗口分配"：window-auto 分配发生在 Boot() 中，失败会打印大字 `NO WINDOW <WindowSize> HEAD <HeadSize>` 或 `boot refused: <status>`，需上机看屏。

### 2.4 32MiB 对齐/window-auto 的静态推演（8GB）
- `BLOCK_SIZE=32MiB`：`DarwinDynamicHighWindowSize(map,…,32MiB,0x10000000,0x400000000,ConfigWindow=0x130000000)` 取 >4GiB 的 usable/releasable 描述符包围盒向外按 32MiB 取整：8GB 高 bank 0x880000000..0xA00000000 → span=0x180000000（6 GiB），合法（>=256MiB, <=16GiB, 32MiB 倍数）。
- `DarwinWindowStart`：`Offset = Kernel.Base & (32MiB-1) = 0x1004000`，`Candidate = ALIGN(Start,32MiB)+0x1004000`；8GB 高 bank 首候选 `0x881004000`，窗口上界 `0x881004000+0x180000000 = 0xA01004000`，超出 DRAM 顶 0xA00000000 约 16 MiB → 该尾巴（未映射/空洞）会被记入 excluded 表（capacity 64 足够）；`Args->MemorySizeActual = WindowSize - Excluded`。
- `HeadSize = Layout.Used + DARWIN_WINDOW_RESERVE(6GiB) = Used + max(6GiB/64=96MiB, 32MiB)` ≈ 96MiB + 镜像/DTB/ramdisk/trustcache/addon ≈ 约 240 MiB；`DarwinWindowStart` 要求 `[Candidate, Candidate+Head)` 全为 conventional free。**这是新 loader 在 8GB 上最可能失败的一步**：若 UEFI 在 0x881004000 附近有非 conventional 占用，会跳过该起点找下一个 descriptor；若全失败 → 大字 `NO WINDOW …`。若出现，可用 boot-arg `window-auto=0` 回退到 config 0x130000000（4.75GiB）仍带 excluded 表与 32MiB 对齐（`AllocateSpan` 用 `BLOCK_SIZE` 对齐 offset；`DarwinWindowSizeValid` 允许 0x130000000）。
- 其它可关开关（`DarwinBootArgDisabled` 读 kernel command line）：`window-auto=0`、`outside-bs=0`（默认开；要求 payload disk 已定位，否则自动关）、`payload-disk-outside=0`、`outside-splash-tail=0`、`outside-unused-pil=1`（默认关）、`outside-bs` 之外还有 `outside-splash-tail`/`outside-unused-pil`；`outside-bs=1` 会把窗口外的 EfiBootServices* 也放进 outside 表（配合 `window-outside-memory-adoption.patch` 采纳低 bank ~1.2GiB）。

## 3. Q3：若 r16-uke 仍失败，最可能原因排序与一步到位诊断

### 3.1 排序（在"boot_a=52503695800、vendor_boot_16k、userdata=SHNGROOT"前提下）
1. **内核 16K 早期启动（arm_vm_init / bootstrap）在新窗口几何或 outside 采纳下仍死**，或**17:38 的真正原因主要是 panic_region（已关）而还存在 fork 侧某一项不同**。理由：loader 层若拒绝会有大字；若屏上出现 24×24 右下绿块 + 蓝/洋红带而仍无 -v 文本 → 死亡点就在 MMU 使能之后、console 之前，即内核内存/bootstrap 阶段（含 window 6GiB + excluded、outside-bs 采纳低 bank、`vm_page_array` 等）。
2. **r16-uke 的 window-auto/AllocateSpan/outside 逻辑本身在此内存图失败**（NO WINDOW / boot refused / used > window-BLOCK_SIZE）。可通过屏上大字直接排除或坐实。
3. **fork 特有 payload 差异**（`runtime.enabled=true` + seed/vroot/scratch-data、`gpu-metal=2`+V2 bundle、zap pin `12949928`、boot DTB 只取 4 个 FDT 中第一个）：都远晚于 console，pre-console 概率低，但无法 100% 排除 owner-data 早期 panic（在 vcattach 之前 panic 时 panic_screen 不画白字）。
4. **纯内核/参数问题**（丢 `offline-legacy-cpu-present=1`、去 `dpu-ubwc=2`、`data-fua=1` 等）：前两者分别有"默认 1"和"从未在 board 默认里"的注释，风险最低。
5. `panic_region` 已关，不再列为嫌疑（**不要为了拿 last panic 再把它打开**——上游明确它单独就能致 pre-console 死）。

### 3.2 一步到位、不额外耗 retry 的诊断
- **先看屏（零成本、唯一必做）**：刷完新 boot_a + vendor_boot_16k 重启后立即拍照/OCR（`tools/ocr-rapid.py`，对照 `boot-screen-rapid.txt`）。新 loader 的判读要点：
  - **右下角 24×24 绿方块** = r16-uke `DarwinEnter` 执行（旧版是顶部 1/16 绿带，若还看到顶部绿带说明 boot_a 没换/产物不对）；
  - 顶部蓝带/洋红带仍是 `patch-xnu-entry-probe.py` 的 stage1/stage2（内核 `_start` 执行到 MMU 使能前）；
  - 大字应有：`DARWINBOOT: window auto 0x… (config 0x130000000, high 0x… .. 0x… usable 0x…)`、`window head=0x… usable=0x… excluded ranges=N of 64`、`excluded 0x… + 0x…`、`free memory outside the window: N ranges of 64, 0x… bytes (fdt=0x… bs=1 …)`、`payload disk 0x… + 0x… type … state … usable …`、`initrd buffer …`、`ARM64 va=… pa=… args=… entry=… owned=…`、`command line: …`；
  - 若失败在 loader：会出现 `NO WINDOW <size> HEAD <head>` / `DARWINBOOT: boot refused: <status>; firmware retained`（大字体）并回到 UniXNU 菜单。看到 `bs=1`/`window auto` 数值即可立刻判断是窗口分配失败还是内核死。
- **带停顿的诊断 payload（推荐同时准备，不改变 boot_a）**：用**新 payload**（`new-payload.img` sha `3625be35…`）做 `timeout=0`→`timeout =-1` 的等长原地改（`tools/make_diag_vendor_boot.py` 的做法），经 `make_vendor_boot.py` 生成 `vendor_boot_diag16k_new.img`。**不要复用 18:30 的 `vendor_boot_diag16k.img`**：它内含 52480758051 的旧 payload（旧内核 + panic_region 开）。刷它后：菜单等待按键 → 可从容拍屏、查看 UniXNU `last panic`（本轮 panic_region 关，pram 无内容，预期空；仅作参考）、进 Tools → Advanced Logger 用手机录像二维码（`qr_decode_fast.py`/`D:\mipad\qrlog\decode_fast.py`）导出完整固件日志（含 DarwinBoot 全部打印与 UKEMARK/UKEMEM），确认无误后按 Enter 走 default=xnu 做唯一一次实测。注意：`timeout=-1` 只避免自动启动，ABL 的 slot retry 仍在每次掉电/重启时消耗一次，所以务必在同一次开机内先取证再 boot xnu。
- **若新构建仍 pre-console 死，下一次只改 vendor_boot（不重编 boot_a）做正交隔离**：在 payload 的 `unixnu.toml` args 末尾加 `outside-bs=0`（先只关窗口外 boot-services 采纳），必要时再加 `window-auto=0`（退回 config 4.75GiB 窗口，仍 r16-uke + 32MiB + excluded 表）——两项均由 r16-uke DarwinBoot 直接解析，不必重建内核。这样一次刷 vendor_boot 即可区分"32MiB 对齐修复有效但 window-auto/outside 有问题"与"内核内存初始化另有问题"。参数余量：当前 973 B，上限 1000 B（`data-reset=1` 等 7 个 extra 共 74 B；加 `outside-bs=0 window-auto=0` 约 +28 B，仍 <1000，注意别超）。
- 保留 `-v -uketextconsole`、保持 panic_region 关闭；若之后 console 已通、需要 last panic 再单独开 pram 做实验。
- 不建议在本轮重试消耗上做任何"盲刷"：目前设备 fastboot var 残缺，刷前先 `fastboot getvar product`/`oem device-info` 确认；刷 `boot_a`、`vendor_boot_a` 时用 `cmd /c fastboot …` 直写（避开 17:22 的 PS 管道挂起），若 `getvar battery-voltage` 一直不可读，先看屏幕/考虑充电再刷。

## 4. 下一步（给 lead 的操作要点）

1. 新 artifact 已下到 [`run52503695800-art.zip`](D:\mipad\artifacts\t4-audit\run52503695800-art.zip)（sha `cbbceb18…`, 103,962,531 B）。**不要直接跑现有 `D:\mipad\tools\prep-16k.py`**：它检查 `D:\mipad\artifacts\images-16k\images-macos-27.3-uke.zip` 若 >100 MB 就跳过下载，而该路径现存的是**旧 run 52480758051** 的 zip（103,955,868 B，sha `ddfc69bc…`）→ 会静默用旧 boot.img 重新打包。先把新 zip 复制覆盖该路径（或删掉让脚本按 artifact id 18138629554 重下），再 `python D:\mipad\tools\prep-16k.py 52503695800 18138629554`。运行后核对：解压出的 `boot/boot.img` sha `01b9a2fb…`（1,163,264 B）、`payload.img` sha `3625be35…`、`kernel.macho` sha `f2ae5c45…`；脚本会报 `arg_count_66 False` / `missing dpu-ubwc=2`（预期，新 dispatch 就是 65 tokens/973 B），仅告警不阻断。最终 `boot-props-avb-16k.img` 应为 100,663,296 B（AVB footer 加在 1,163,264 B 上），`vendor_boot_16k.img` 的 json 中 payload sha 应等于 `3625be35…`（`make_vendor_boot.py` 用 stock `D:\uke-dump\stock\vendor_boot_a.img` + 新 payload）。
2. 刷机：当前 fastboot `getvar` 只剩 product/slot-successful/partition-size + oem device-info，无法读电量/槽/retry；显式 `fastboot flash boot_a …`、`fastboot flash vendor_boot_a …`、`fastboot set_active a`、`fastboot reboot`；重启后立刻拍屏/OCR（期望右下 24×24 绿方块 + 蓝/洋红带 + 大字 window auto/usable/excluded/outside/payload disk/initrd 行）。
3. 若要停顿取证，用新 payload 生成 timeout=-1 的 diag vendor_boot 后再试（步骤见 3.2）。

## 5. 证据文件索引（均在共享 artifacts 目录）
- `t3-seam-report.md`（本文件）
- `logs-52503695800/0_package.txt`（run 52503695800 全量日志，341,810 B）
- `r16verify/{new-boot.img,new-payload.img,new-kernel.bin,old-kernel.bin,package.manifest.json}`（我独立解压的 run 产物）
- `r16-artifact.adt`（新 payload 内 ADT，sha `cc604f02…`，19,924 B）
- `r16/{MemoryWindow.h,LoaderInputs.h,WindowSize.h,Entry.S,DarwinBoot.inf,DarwinBoot.dsc,README.md,Test/*}`（r16-uke @510e17d 源码）
- `fd-r16.bin` / `fd-old.bin`（新旧 5,243,072 B FD；sha `806b48d1…` / `61dc8867…`）
- `D:\mipad\artifacts\t4-audit\FD_new_parsed.bin.blob` / `FD_old_parsed.bin.blob`（LZMA 解压后内层 FV 扫描件，peer 产出）
- `D:\mipad\artifacts\t4-audit\run52503695800-art.zip`（新 artifact）
