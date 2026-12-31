# t2-invert（Falsifier）核查报告 — 16K 首启 r16-uke 构建/配置/诊断

时间：2026-12-30 10:55 CST。只做只读核查 + artifacts 写入；未改仓库文件、未刷机。

## 0. 一句话结论

1. **run 52503695800 的产物已离线验证：r16-uke DarwinBoot 510e17d 真的编进了 boot.img，ADT 也真的变成 64 槽 excluded + 无 pram**（不是只改了 board.toml）。编译、ADT 契约、32MiB 对齐、Entry.S 依赖全部通过。
2. **但“旧 DarwinBoot 是 17:38 console 前静默死的根因”目前只是混淆假设，没有隔离证据**：17:38 同时开了 `panic_region`（ADT 里确有 `/pram reg=0x9FFE00000+0x200000` 和 `embedded-panic-log-size=0x200000`），而上游 board.toml 注释明确记录“node+size 存在时内核在 console 前死（b156 vs b158、b175）”。而且旧 loader 在 17:38 实际给出的窗口是 **0x8C1004000..0x9F1004000（4.75 GiB），整段位于 5 GiB 连续 conventional run 内、零空洞**（由 args pa 0x8C96C0000 反推并和 kernel.macho 段表精确对上），excluded/outside 表全零只会走 XNU 的 early-return，不会致命。新 run 同时改了 4 个变量（panic_region 关、r16 loader、64 槽、去掉 dpu-ubwc=2），若成功也不能单独归因给 DarwinBoot。
3. 新增 6 个上游 commit（origin/main 已到 f1c1674）里只有 4bf06cc 与内存相关：其 16K 补丁对 8 GiB SKU 与 fork 旧补丁等效（都是 163840 页 = 2.5 GiB），64 槽 fork 已手工对齐；其余 18024cd/3cbef27/CI 等均为 console 之后或纯 CI。
4. 当前设备在 fastboot（717d9bc1），**slot a retry=6、unbootable=no、successful=no、battery-voltage 3750 mV、soc-ok yes**；`fastboot set_active a` 会把 retry 重置为 7（17:37/18:34 两次实证），所以每次试新镜像前先 `set_active a` 即可，retry 不是一次性预算。注意直接 `getvar slot-retry-count:a` 会报 Not found，要用 `fastboot getvar all` 读。

---

## 1. 产物实证（旧 52480758051 vs 新 52503695800）

旧产物在 `D:\mipad\build\images-16k\macos-27.3-uke\uke-macos\`；新产物由 t3-seam 下载解压至
`artifacts\run-52503695800\extracted\macos-27.3-uke\uke-macos\`、`artifacts\r16verify\`、`artifacts\r16-artifact.adt`。

| 项 | 旧（17:38 刷入） | 新（52503695800） |
|---|---|---|
| manifest `revisions.driver:DarwinBoot` | `80d1695…`（main） | `510e17d…`（r16-uke） |
| boot.img | 1,155,072 B sha `e91fedd9…` | 1,163,264 B sha `01b9a2fb…`（+8,192 B） |
| payload.img | sha `9abc33de…` | sha `3625be35…` |
| kernel.macho | sha `55b9a6ef…` | sha `f2ae5c45…`（141,279,232 B 同大小，重建+重新封参数） |
| kernel_command_line_bytes | 984（66 tokens，含 `dpu-ubwc=2`） | 973（65 tokens，去掉 `dpu-ubwc=2`） |
| ADT 文件 | 19,300 B / 28 nodes | 19,924 B / 27 nodes |
| `/chosen/darwinboot-memory-excluded` | len **256**（16 槽）全零 | len **1024**（64 槽）全零 |
| `/chosen/darwinboot-loader-inputs` | len 64 全零 | len 64 全零 |
| `/chosen/darwinboot-memory-outside` | len 1024 全零（64 槽） | len 1024 全零（64 槽） |
| `/chosen/darwinboot-memory-outside-kept` | len 80（5 项保留） | len 80（同） |
| `/chosen/darwinboot-memory-size` | 0x130000000 | 0x130000000（同） |
| `/pram` 节点 + `embedded-panic-log-size` | **有**：reg 0x9FFE00000+0x200000；size 0x200000 | **都无**（panic_region 已关） |

### 1.1 boot.img 里确实是 r16-uke DarwinBoot（FD 级字符串证据）

boot.img（v4，1584 B header + 2512 B 对齐填充）的 kernel 区 = gzip(FD, 解压 5,243,072 B) + 475,578 B DTB。
- 外层 FD（5,243,072 B）里还有一层 LZMA GUID 段包着真正的 FV。解出嵌套 FV：新 4,390,920 B（sha `fec1138c…`），旧 4,370,440 B（+20,480 B）。
- 新嵌套 FV 含（旧 FV 全无）：
  - ASCII（DEBUG 大字屏）：`A green square in the bottom-right`、`memory   usable 0x%lx  excluded ranges %lu`、`disk     0x%lx + 0x%lx  type %d  state %x`、`initrd   0x%lx + 0x%lx  type %d  state %x`
  - UTF-16（Print 日志）：`window auto 0x%lx (config 0x%lx, high 0x%lx..0x%lx usable 0x%lx)`、`window head=0x%lx usable=0x%lx excluded ranges=%lu of %lu`、`free memory outside the window: %lu ranges of %lu, 0x%lx bytes`
- 旧嵌套 FV 只含 `A green bar across the top`；新 FV 不含该串。
- 两份 boot.img 里打包的 DTB 字节完全相同（475,578 B，sha256 `74c598d0…`），所以 DTB **不是** 旧/新之间的差异变量（[bootimg] dtb 只是让 ABL 亮屏的既有 bring-up 修复；不是本次改动点）。

可复跑：`python artifacts\t2\verify_artifact.py`（默认读 `artifacts\run-52503695800\images-macos-27.3-uke.zip`），当前输出 `RESULT: PASS`。

> 注：`artifacts\images-52503695800.zip` 是我早期用未认证 curl 试下载得到的 120 B 401 错误页；可下载的那份是 `artifacts\run-52503695800\images-macos-27.3-uke.zip`（103,962,531 B）。`gh` keyring token 已失效，匿名下载 artifact API 返回 401 `Requires authentication`；本机没有 GH_TOKEN。t3-seam 已拿到 zip（应该走了别的途径），无需再下。

---

## 2. 问题(2)：r16-uke 在 uefi-uke(4961aab7/PR7) + EDK2 下能否编译、ADT 检查能否通过

**答案：能，且已在本 run 实证；ADT 契约逐项核对通过。**

### 2.1 编译链路（实证 + 静态）
- run 52503695800 全 job success（19:28:10 CST；step 13/14/19/20 全 success；artifact id 18138629554，103,962,531 B）。
- run.log：step 13 `HEAD is now at 510e17d`，`test -f DarwinBootPkg/Driver/MemoryWindow.h` / `LoaderInputs.h` 通过；step 14 正则把 `#define BLOCK_SIZE         SIZE_2MB` 改成 `SIZE_32MB`（`DarwinBoot BLOCK_SIZE -> SIZE_32MB`）；step 19 M cluster patch OK；step 20 `== firmware: uefi-uke`，EDK2 命令为
  `build -p Platforms/Xiaomi/ukePkg/uke.dsc -a AARCH64 -b DEBUG -t CLANGPDB -n 3 -D FD_BASE=0xa7100000 -D FD_SIZE=0x500000 -D FD_BLOCKS=1280 -D ENABLE_SECUREBOOT=0 -D DEVICE_MODEL=uke -D MEMORY_PROTECTION=TRUE -D SHIP_MODE=FALSE -D BUILDID_STRING=uke-research`，48–50 s 出 `…/DEBUG_CLANGPDB/FV/SILICIUM_UEFI.fd`。
- 为什么确认 `{tree}/drivers/DarwinBoot` 就是被编的那个：fork `board.toml` `[firmware].packages`（L564-577）含 `{tree}/drivers/DarwinBoot`；`firmware.py:51` 把 packages 拼成 `PACKAGES_PATH`；uefi-uke `uke.dsc:416` 直接引用 `DarwinBootPkg/Driver/DarwinBoot.inf`（本地 `D:\mipad\uefi-pr7` 与 4961aab 同源）。r16-uke 的 `DarwinBoot.inf` 已列 `MemoryWindow.h`、`LoaderInputs.h`、`BootArgs.h`、`BootVideo.h`、`DiagFont.h`、`Entry.S`、`Lzma/*`，这些文件在 510e17d 均存在（已取到 `artifacts\r16-uke\`）。
- 产物级反证：旧 FV 只有旧字符串，新 FV 只有新字符串，且 boot.img +8,192 B / 嵌套 FV +20,480 B，和 DarwinBoot.c 68,876 B（旧 41,116 B）+ Entry.S 1604 B（旧 1032 B）一致。
- `unixnu build firmware` 只做 `[firmware].patches` 的 6 个 Mu 补丁（Gic-Spurious、Auth-Service、Boot-Manager、Timer、Usb-Bus、Cpu-Exception-Persist），日志逐条 apply OK；SB=0。

### 2.2 ADT 契约逐项（r16 源码 vs core 生成代码 vs 新产物）

| 属性 | r16 DarwinBoot 要求（510e17d） | core `devicetree.py` 生成 | 新产物实测 | 结论 |
|---|---|---|---|---|
| `darwinboot-memory-excluded` | `/chosen` 下；`Length>=16`、16 的倍数、**整段全零**；capacity=Length/16（DarwinBoot.c:472-477, 513-517） | `bytes(16*slots)`，slots=64 → 1024 B 全零（devicetree.py:326-331） | len=1024 全零 | ✓ 64 槽 |
| `darwinboot-loader-inputs` | `/chosen` 下；`Length == 2*32 = 64` 且全零；否则**整棵 ADT 拒绝**（c:479-483；LoaderInputs.h:27-29） | `bytes(64)`（devicetree.py:335-336） | len=64 全零 | ✓ |
| `darwinboot-memory-outside` | 在整棵树里按 32 字节名字扫描；`Length>=16`、16 的倍数、全零；capacity=Length/16（c:782-797） | `bytes(16*64)` = 1024 B 全零（devicetree.py:339-343） | len=1024 全零 | ✓ 64 槽 |
| `darwinboot-memory-outside-kept` | DarwinBoot **不解析**（留给 XNU）；XNU `window-outside-memory-adoption.patch` 读它 | `bytes(16*len(reserved))` = 5*16 = 80 B（devicetree.py:346-354） | len=80 | ✓（XNU 消费） |
| `darwinboot-memory-size` | `/chosen` 下 8 B；`DarwinWindowSizeValid`: 256 MiB..16 GiB、2 MiB 对齐（WindowSize.h） | `struct.pack('<Q', owned_memory_size)` = 0x130000000 | 0x130000000 | ✓（仅 fallback；r16 有 excluded 表时走 window-auto） |
| ADT 总大小/解析 | 按节点递归；properties 记录 36 B（32 名 + 4 长度），末位 `ALIGN(…,4)`；要求 `Offset == TreeSize`；ADT 文件读取上限 16 MiB | 生成 Apple ADT 二进制 | 19,924 B / 27 nodes | ✓ 全树可解析，远小于 16 MiB |

- 旧 ADT 同样是 Apple ADT 二进制（不是 FDT）：root 在 payload.img 0x3e49c00；解析脚本已跑通（旧 19,300 B/28 nodes，新 19,924 B/27 nodes）。19,300 + 768（excluded 256→1024）− 144（删 `/pram` 104 + `embedded-panic-log-size` 40）= 19,924 ✓ 完全吻合。
- 32 MiB 对齐：r16 `BLOCK_SIZE=SIZE_32MB` 后，`AllocateSpan`/`DarwinWindowStart` 用 `Offset = Kernel.Base & (BLOCK_SIZE-1)`。从新 kernel.macho 解析：`__TEXT vmaddr=0xfffffff007004000`、最高段 `__UNIXNU_RO` 结束 `0xfffffff00f6bc000` → span **0x86bc000**，`Offset = 0x1004000`。旧 OCR `args pa 0x8C96C0000`（注意是 9 位 hex，任务描述里的 0x8C96C000 少了一个 0）反推：`Address = 0x8C96C0000 − 0x86bc000 = 0x8C1004000 = 0x8C0000000 + 0x1004000`，与旧 loader `AllocateWindow` 的 32 MiB 同余完全一致 → 证明 32 MiB 补丁旧 run 已生效，旧窗口 `[0x8C1004000, 0x9F1004000)`。
- Entry.S 依赖：r16 Entry.S 用 `[x0+0x38]`=row bytes、`[x0+0x40]`=width、`[x0+0x48]`=height；与 r16 BootArgs.h/BootVideo.h 偏移核对一致（Video[] 在 0x28：Video[2]=0x38、Video[3]=0x40、Video[4]=0x48；`STATIC_ASSERT(Video==0x28)`、`sizeof==0x480`）。`DarwinFlush` 在 DarwinBoot.c 声明且 Entry.S 定义；`DarwinEnter` 调用参数 x0=args pa、x1=entry pa、x2=Address、x3=HeadSize、x4=fb base、x5=fb bytes。新 Entry.S 在 (width−120, height−48) 画 24×24 BGRA 绿方块（3200×2136 → x=3080..3103、y=2088..2111，右下角），不再画顶部绿带；仅 flush `[Address, Address+HeadSize)`。

### 2.3 新 loader 在 8 GB 上预期行为（由源码 + QR run2 高 RAM 段推算，尚未实机观测）

QR run2（`D:\mipad\qrlog\run2\text.txt`）高 DRAM 的 conventional run（UkeBootMemoryDxe GCD）：
`0x880000000..0x8AFA00000`（762 MiB）、`0x8B0000000..0x8B9E00000`（158 MiB）、`0x8BA200000..0x8BBE00000`（28 MiB）、`0x8C0000000..0x9FFDF0000`（5 GiB−2.0625 MiB）；reserved：`0x9FFDF0000..0x9FFFFFFFF`。

- `DarwinDynamicHighWindowSize`: MinStart 0x880000000、MaxEnd 0x9FFDF0000 → 32 MiB 对齐后 span = `0x180000000`（6 GiB），HighUsable ≈ 6 GiB ≥ 1 GiB → **window-auto 应返回 0x180000000**。
- `AllocateSpan` 选 usable 最大的候选：`Address = 0x881004000`。按新 payload 实际文件尺寸算布局（`PackedRAMDisk` 存在 → KeepPacked）：kernel span 0x86bc000、Args 0x86bc000、Tree 0x86c0000、Ramdisk 0x86c5000（scratch-data.img 21,340,304 B，两端相同）、TrustCache 0x9b20000（451,556 B）、Addon 0x9b90000（17,718,888 B）、Policy 0xac78000（1,712 B）→ **Used = 0xac7c000（172.48 MiB）**；HeadSize = Used + max(6GiB/64, 32MiB)=Used+96 MiB = **0x10c7c000（268.48 MiB）**，head 区间 `0x881004000..0x891c80000` 完全落在 762 MiB run（止于 0x8AFA00000）内 → 成功。
- `DescribeWindow` 预期填出 **4 段 excluded**：`0x8AFA00000+0x600000`、`0x8B9E00000+0x400000`、`0x8BBE00000+0x4200000`、`0x9FFDF0000+0x1214000`；合计 0x5E14000 → `MemorySizeActual = 0x17A1EC000`（≈6.03 GiB）；加上 outside 采纳的约 1.2 GiB 低 bank，`hw.memsize` 应回到 ~7.19 GiB。
- 核验 `arm_vm_excluded_init` 的 panic 条件：`topOfKernelData = Address + Used = 0x88bc80000`；`topOfKernelData + 96 MiB = 0x891c80000`；`table[0].base = 0x8AFA00000` → 安全余量 **477.5 MiB**，不会触发 `excluded memory ... inside the kernel's boot allocations`。（即使 window-auto 回退到 4.75 GiB，配置窗口下 reserve=76 MiB，margin 仍 >400 MiB。）
- **新屏幕预期大字**：`args pa 0x8896c0000 window 0x180000000 bytes`、`memory usable 0x17a1ec000 excluded ranges 4`、`disk 0x… + 0x… type … state …`、`initrd …`、末行“Exiting boot services. A green square in the bottom-right corner …”，右下角 24×24 绿方块；内核 entry-probe 仍画 band 1 蓝、band 2 洋红（顶部 band 0 应为黑，不再是绿带）。
- 若屏幕仍显示 `window 0x130000000 bytes` 且没有 `memory usable … excluded ranges` 行 → window-auto 回退或没走 excluded 分支（这时仍会填 excluded/outside，但窗口是 4.75 GiB）；若仍是顶部绿带 → 刷进去的是旧 boot.img/旧槽位。

---

## 3. 问题(1)：fork 与上游 origin/main 的配置差异逐项判定

先纠正前提：**origin/main（本地 ref 7560d9c，t3-seam 报远端已 f1c1674）本身并不包含硬件验证过的 16K 配方** —— 它的 `package.yml` 仍 pin core `1b9e53a2`（11-11）、uefi-uke 用 `Allenwdk/uefi-uke` 默认分支、没有 r16-uke/32MiB 步骤；board.toml 仍 `ENABLE_SECUREBOOT=1`、只列 Gic 1 个 Mu 补丁、`[payload] runtime enabled=false`、无 `timeout=0`、无 `[bootimg] dtb`。上游 16K 的权威描述只在 README §1/§2.4（`exp16k-r81b`，12-26）与 AGENTS.md §3.5（8G/12G 内存契约：dram_base/size=0x80000000、owned_memory_size=0x130000000、excluded 64、outside 64、loader_inputs=true、DarwinBoot window auto、uefi-uke `uke` 分支）。所以“逐项对比上游 origin/main”时，很多 fork 差异其实是 fork 在本机把上游**未提交的 bring-up 修复**做进去了，且已在硬件上逐项验证过。

| 差异项 | 上游 origin/main | fork（36eec6f/current） | 判定（与 console 前静默死的关系） |
|---|---|---|---|
| Mu 补丁 6 vs 1 | 1 个（Gic-Spurious） | 6 个（+Auth-Service/Boot-Manager/Timer/Usb-Bus/Cpu-Exception-Persist） | 上游本地用 `build_uefi.py`（自动打 5 个），`unixnu firmware.py` 只打 board 列出的，所以 6 个是等价接线。fork UEFI 已跑到菜单+ExitBootServices+UKEMARK/UKE-WDOG，非本次死因；保留。 |
| SB0 vs SB1 | `ENABLE_SECUREBOOT="1"` | `"0"` | 已有实机反证：SB1 在 6 s 回 fastboot（runs 51852623022/51853685833）；fork 是实机验证过的 DEBUG+SB0。非死因；保留 0。 |
| [bootimg] 库存 DTB | 无 `[bootimg] dtb`（README 的 bootimg 命令也没 `--dtb`，按当前 core 会报缺 dtb，说明上游 main 的文档/流程并非验证快照） | `[bootimg] dtb = "build/uke/uke.dtb"`（stock DTB，splash region） | 新/旧 boot.img 内打包的 DTB 字节完全相同（475,578 B sha 74c598d0…），ABL 能亮屏、UEFI 能跑 → 非本次差异；保留。 |
| [payload] runtime enabled | `false` | `true`（+data_gib 87、last_lba 128GB 机） | 只影响 userdata/rootfs 构建与本机 128GB 几何；不参与 console 前内核路径。 |
| kernel_args | 同一份长列表；有 `offline-legacy-cpu-present=1` | 注释掉该行（默认 1，等价）；extras = `gpu-metal=2 native-ufs-mcq=0 bluetooth=0 -v -uketextconsole data-reset=1 data-fua=1`（65 项/973 B） | 新 run 相对 17:38 只少 `dpu-ubwc=2`（984→973 B）；`-v -uketextconsole` 两轮都在，所以无 -v 文本不是参数缺失。`dpu-ubwc=2` 是 17:38 新加项（bring-up 文档参数里没有），已去掉——它是与 panic_region 并列的第二嫌疑。 |
| timeout=0 | 未设（默认 3/或菜单等键） | 0 | 本机 UEFI timer 不触发，必须 0 才能无人值守进 xnu；17:38 已实证能自动进内核（有蓝/洋红带）。非死因。 |
| loader_inputs / outside_ranges | `loader_inputs = true`、`outside=64`、reserved 5 项、excluded 64（4bf06cc 12-29 改成 64） | 同（36eec6f 把 16→64） | 17:38 旧 ADT 里 excluded 只有 16 槽且旧 loader 全不填；新 ADT 1024 B/64 槽、loader-inputs 64、outside 1024 全部合规。r16 填表后 XNU 的 `window-memory-excluded-ranges`、`window-outside-memory-adoption`、`payload-boot-memory-report` 才有输入。 |
| core devicetree M cluster patch | 上游 core/device 未含该 one-line（本地 core devicetree.py 只认 E/P） | workflow step 19 把 `if kind not in (['E'],['P'])` 改为允许 `['M']` | SM7675 1P+4M+3E 3-cluster DTS 必需，只影响 CPU 节点；run 成功。非死因。 |
| core/unixnu 版本 | README: `git clone -b macos TongHuaQWQ/UniXNU`（当前 head `daafee36`）；package.yml 却 pin 1b9e53a2 | `daafee36`（与 README/macos head 一致） | 一致；fork 的 `daafee36` 是 core macos 头（core_macos_head.json）。 |
| uefi-uke | README: `TongHuaQWQ/uefi-uke -b uke`；package.yml 用 Allenwdk | `williammeow0/uefi-uke @4961aab7`（PR7） | compare API：`merge_base=7cceb18`（TongHuaQWQ/uefi-uke `uke` 头，含 7.20 GiB MemoryMapLib reclaim/Uke* DXE/pram 持久化），`4961aab = 7cceb18 + 1 commit`（PlatformPeiLibNull/SecParti 门控，OS3 XBL 必需）→ 等价上游 `uke` + 1 个本机必需修复。 |
| 上游独有 18 个 commit | 4bf06cc（8G/12G universal：excluded 64 + adaptive compressor）、18024cd（NativeMetal pin + Mesa ir3_spill）、3cbef27（DPU9 MPO overlay）、其余 CI/ALS/BT | fork 未合 | 4bf06cc：64 槽已手工对齐；`uke-enable-16k-pg.patch` 在 8 GiB 上旧=固定 163840 页(2.5 GiB)、新=≤8 GiB 时 163840 页 → **8 GB SKU 行为等价**。18024cd/3cbef27 是 GPU/显示用户态，console 之后。 |
| panic_region | 注释掉（off） | 17:38 为 `0x9FFE00000:0x200000`（on）；36eec6f 已关 | **这是 17:38 与上游验证配置最直接、文档有 A/B 的差异，见 §4。** |
| dpu-ubwc=2 | 无 | 17:38 extras 加了；新 run 已去掉 | 17:38 相对 bring-up 参数的新增项；已回退。 |

结论：除“17:38 新增的 panic_region=on 与 dpu-ubwc=2”以及“旧 DarwinBoot 未填表”之外，**没有发现其它仍可能导致 console 前静默死的 fork-vs-上游配置差异**；而 fork 保留的 SB0/6 Mu patch/timeout=0/DTB 均已被本机更早的 UEFI/内核 entry 实测证明可用。

---

## 4. Falsifier：为什么不能说“旧 DarwinBoot 就是根因”

17:38 首次 16K 启动与 run 52503695800 相比有 4 个变量（非 1 个）：
1. `panic_region=0x9FFE00000:0x200000` 从 on → off（ADT 实证：旧有 `/pram` + `embedded-panic-log-size=0x200000`，新都没有）；
2. DarwinBoot 80d1695 → 510e17d；
3. excluded 表 16 → 64 槽（1024 B）；
4. extras 去掉 `dpu-ubwc=2`（66/984 → 65/973 B），kernel.macho 重新封参。

支持“panic_region 才是 17:38 直接死因”的证据：
- 两端 board.toml 的原注释（上游沿用）：“with the node + the size property present the kernel dies before the console (b156 vs b158, and again after the address was moved to upstream uke's 0xFF800000 in b175)”。这是上游自己的硬件 A/B；b156(开)/b158(关) 与我们的 17:38 现象同型：有绿/蓝/洋红带（过 entry+MMU 使能），无内核 -v 文本、无白屏 panic。
- 旧 loader 的窗口经 OCR `args pa 0x8C96C0000` + kernel.macho 段表严格反推：`Address=0x8C1004000`、`[0x8C1004000, 0x9F1004000)` = 4.75 GiB，**恰好 100% 落在 QR run2 的连续 conventional run `0x8C0000000..0x9FFDF0000`（5 GiB−2.06 MiB）内部**；旧 `AllocateWindow` 的 `RunEnd` 只沿 EfiConventionalMemory 延伸，所以窗口内不可能有空洞。→ excluded 表为空对旧窗口**无害**。
- 旧 loader 的 outside 表全零：XNU `arm_vm_outside_init`（window-outside-memory-adoption.patch:388-408）在 `arm_vm_outside_count==0` 时直接 return；`darwinboot-loader-inputs` 只被 `payload-boot-memory-report.patch` 的 `kern.boot_payload_memory` sysctl 诊断读取。→ 空表不会让内核死，只是 hw.memsize 停在 4.75 GiB、无 outside 采纳（少了约 2.4 GiB）。
- 旧 loader 唯一真实缺口是：window 4.75 GiB（非 6 GiB）、不填 excluded/outside/loader-inputs、不释放 outside payload disk/boot services/splash tail/unused PIL；这些影响内存容量与后续稳定性（board.toml L1108 注释：r16 只保留 head，需 loader-inputs/outside-bs 避免 XNU 分配覆盖 pram/mark/payload 窗口，“freeze minutes into a boot (bt128)”；旧 loader 保留整个窗口所以 bt126 不需要它——也就是说旧 loader 恰恰不会出这个“启动几分钟后冻死”的问题）。它们**不直接解释 entry 后立即静默**。
- 反过来说：旧 4K 栈（12-28/29，旧 loader + panic off）也停在菜单帧/无 console（WORKLOG L373-381），说明 fork 在更早的 4K 阶段就有“到不了 console”的问题；但那轮是旧 4K 栈（无 exp-16k series、V2 GPU 包不匹配、缺 data-fua 等），不能直接当证据。综合看，**至少存在两个独立嫌疑：panic_region（16K 新增）与某个跨 4K/16K 的公共因素（旧 loader 或 fork 内核/板级配置）**；新 run 同时消掉 panic_region、旧 loader、dpu-ubwc=2，是合理的“一次性全修”动作，但成功后不能把功劳单独记给 DarwinBoot。

因此建议表述：**“切换到 r16-uke + 关 panic_region + 去 dpu-ubwc=2 后重试” 是正确的修复组合；但根因尚未隔离。若新镜像仍静默，优先回头查内核/板级配置而不是再怪 panic_region。**

---

## 5. 问题(3)：若 r16-uke 仍失败——最可能原因排序与一步到位取证

### 5.1 原因排序（若新 run 仍 console 前静默）
1. **内核/内存初始化本身仍不兼容本机 8 GB 布局**（不是 loader）：`arm_vm_init` 的 16K 页表/linear page array/excluded 分段映射或 outside 采纳路径；或 fork 内核构建/参数与上游 r81b 有细微差别（例如 `use_contiguous_hint=0`、`kt_fixed_zones=120`、`debug=0x14a` 等 65 项中某项；上游验证过的 args 组合并未完整留档）。次选：`-no_slto_panic`、`offline-legacy-*` 系列在 16K 下的交互。
2. **r16 loader 已正确跑完，但新路径引入副作用**：`LocateInputs`/`DarwinReleaseOutsidePayload`/`outside-bs`/`outside-splash-tail` 在 PR7 UEFI 的固件 FDT/HOB 上定位失败或释放过度（屏幕会显示 `disk … type … state …`、`initrd …`；QR 日志会有 `payload disk not located`、`dxe-hole`、`outside …` 行）。可先用 `outside-bs=0 payload-disk-outside=0 outside-splash-tail=0` 关掉这些优化来排除（需重建 vendor_boot/args）。
3. **仍跑的是旧镜像/旧槽/旧 vendor_boot**（刷错、AVB 拒、prep 脚本预期不匹配）：用 §6 的屏幕特征一眼可辨。
4. **panic_region 并非唯一 pram 路径问题**：虽然新 ADT 无 `/pram`，但 UEFI 的 `UkePramLog`/`UkeHandoffDxe` 仍可能在 handoff 时写 0x9FFE00000 区域（UKEMARK 写的是 0x9FFDFF000/0x9FFE30000，是 UEFI 标记，不是 XNU pram 节点）；不过旧 run 的 UKEMARK 已证明这两处写成功，且 panic_region 关后此路径应无 XNU 访问。
5. **电源/电池**：当前 fastboot 3750 mV，虽 soc-ok yes、刷写没问题，但首启 data-reset=1 要建 Data overlay，低电可能触发 ABL 低电保护/重启；若条件允许先充到 >4000 mV 再试更稳妥（注意 UEFI/fastboot 不充电，别让它停在菜单/系统里耗电）。

### 5.2 不耗 retry 的证据策略（按顺序，最多 1 次内核启动尝试）

**Phase 0（离线，已可做）**：`python artifacts\t2\verify_artifact.py` → PASS（boot.img sha/size、FD 含 r16 字符串、ADT 64 槽/无 pram、manifest DarwinBoot=510e17d、cmdline=973）。刷之前确认要刷的 `boot-props-avb-16k.img` 就是从这份 `new-boot.img` 生成的（比对它的前 1,163,264 B 或重算 AVB 前的 sha）。
- 注意 `tools\prep-16k.py` 仍按旧契约检查 66 项/984 B/含 `dpu-ubwc=2`：对 52503695800 会打印 `missing extras: ['dpu-ubwc=2']`、`arg_count_66: False`、`arg_bytes_984: False` 的 WARNING，但**不会 assert 失败**；`timeout_zero` 仍 True。zip 需放在 `D:\mipad\artifacts\images-16k\images-macos-27.3-uke.zip`（或在脚本里改路径；当前 103 MB zip 在 `artifacts\run-52503695800\` 与 t4-audit 复制件）。`prep-16k.py <run_id> <artifact_id>` 的下载分支需要有效 gh token，直接 `python tools\prep-16k.py 52503695800 18138629554` 若 zip 已就位会跳过下载（它检查 zip size >100MB）。
- `prep-16k.py` 解压到 `build\images-16k\macos-27.3-uke\uke-macos\`，然后生成 `build\images-16k\boot-props-avb-16k.img` 与 `vendor_boot_16k.img`（vendor_boot 由 `make_vendor_boot.py` + stock vendor_boot_a 生成）。`make_diag_vendor_boot.py` 随后可把新 payload 的 `timeout = 0` 等长改成 `timeout =-1` 生成 `vendor_boot_diag16k.img`（基于新 payload/新 ADT；旧 18:30 的 diag 是旧 payload）。

**Phase 1（刷前复位 retry）**：设备 717d9bc1 在 fastboot：
```
fastboot getvar all            # 看 current-slot:a / slot-retry-count:a / battery-voltage / battery-soc-ok
fastboot set_active a          # 已实证把 retry 重置为 7；随后再 getvar all 确认
fastboot flash boot_a    D:\mipad\build\images-16k\boot-props-avb-16k.img
fastboot flash vendor_boot_a D:\mipad\build\images-16k\vendor_boot_16k.img
fastboot set_active a          # 刷完再置一次（保险，重置 retry=7）
fastboot getvar all            # 确认 current-slot:a, retry 7, unbootable no
fastboot reboot
```
（直接用 `cmd /c ... >> log` 避免 PowerShell 管道缓冲；17:22 的挂起是 USB 侧问题，与命令无关。两个镜像各 96 MiB 分区；发送约 2.2 s + 写 0.08 s。`fastboot set_active a` 会打印 `Setting current slot to 'a' OKAY`。）

**Phase 2（唯一一次内核启动，拍照/录像 60–90 s）**：只拍屏幕即可拿全部关键证据（r16 大字把 loader 内部数值都打出来了）：
- 看右下角 24×24 绿方块 vs 顶部绿带：判定实际运行的是 r16 Entry.S 还是旧 Entry.S（同时看大字末两行是 “A green square in the bottom-right corner…” 还是旧 “A green bar across the top…”）。
- 读大字：`args pa … window … bytes`（预期 `0x8896C0000` / `0x180000000`；若 `0x130000000` 则 window-auto 回退）；`memory usable … excluded ranges N`（预期 `0x17A1EC000` / `4`；若没有这行 → 没走 excluded 分支）；`disk 0x… + 0x… type … state …` 与 `initrd …`（看 payload disk/initrd 是否 located/verified/inside/usable）；`entry words …`、`CurrentEL 1 SCTLR_EL1 …` 应与旧轮一致。
- 看内核 band：band 1 蓝、band 2 洋红仍在（entry-probe 两阶段到达 MMU 使能）；band 0 顶带应不再是绿，而是黑（旧绿带消失）。若出现 `-v` 内核文本 → 成功路径。
- 若仍静默：屏幕本身就是证据；记住这次启动后 retry 变 6。

**Phase 3（若仍静默：不启动内核拿完整 loader 日志）**：
- 硬复位进 fastboot（音量下+电源 10–15 s）→ `set_active a`（回 7）→ 只刷 `vendor_boot_a = vendor_boot_diag16k.img`（新 payload timeout=-1；boot_a 保持新 boot.img）→ `set_active a` → reboot。
- UniXNU 菜单会停住等待按键（不启动 XNU）。进 **Tools → Advanced Logger**，用手机录/导出 QR（或按 `qrlog` 现有脚本解码），得到完整 UEFI/DarwinBoot `Print` 日志：
  `DARWINBOOT: window auto 0x… (config 0x130000000, high 0x… usable 0x…)`、`window head=0x… usable=0x… excluded ranges=N of 64`、每段 `excluded 0x… + 0x…`、`free memory outside the window: N ranges of 64, 0x… bytes (fdt=… bs=… splash-tail=… pil=…)`、`outside …`、`dxe-hole …`、`payload disk … type … state …`、`initrd buffer …`，以及任何 `payload disk not located; disabling outside-bs`。
- 这一轮只进菜单不出内核；即使被计 1 次 retry，下次 fastboot 再 `set_active a` 即回 7。菜单帧本身顶部若有 `last panic:` 仅在 panic_region 开时才有；新 ADT 已关，不要期待它。

**Phase 4（loader 数值正常但内核仍静默 → 换到内核侧二分）**：
- 用现成 `scripts\patch-xnu-entry-probe.py` 的 stage 3/4：`--reset-delay N`（MMU 打开后 N 秒 PSCI reset）或 `--reset-after SYMBOL`（在 `arm_init` 某 call 后 reset）。一次 CI package（macos-latest，近期 ~40–45 min）产出一个诊断内核；阶段 3 可先回答“MMU 打开后 CPU 是否还在跑”：若约 N 秒后平板自动重启 → 过了 MMU 开启且没卡在 SCTLR；不重启 → 卡在 MMU 使能后立即。随后阶段 4 在 `arm_vm_init` 早期符号（如 `arm_vm_physmap_slide` 返回后、page table 建立后、`arm_vm_init` 返回后、`vcattach` 前）逐级二分。
- 同时核对 `arm_vm_excluded_init` panic 字符串是否可能因 `topOfKernelData + 96 MiB` 落进 excluded（新数值下不会，但若 window-auto 选了别的 Address/布局需重算：`first_excluded >= Address+Used+max(WindowSize/64,32MiB)`）；以及 outside 采纳（`memory-outside=0` 可关，需重封参）。
- 备选：`-v -uketextconsole` 已有；`CONFIG_XNU_BOOT_PROGRESS` 在 defconfig 未开，`boot-progress=1` 无效（沿用旧结论）。panic_screen 需要 vinfo 就绪，pre-console panic 未必能画白字，别把“无白屏”当作“没 panic”。

### 5.3 其它操作注意
- 电池 3750 mV（15 h fastboot 掉了约 540 mV）；`battery-soc-ok:yes`，刷写与短时启动应可行，但首启 data-reset 较重；若出现低电回落，先按旧流程（硬复位→fastboot 或原厂充电）处理。不要在 UEFI 菜单/内核停住状态久放耗电。
- 不要 `oem lock`；不要动 userdata；`set_active a` 已足够；若 a 槽真到 unbootable，仍可用 key combo 进 fastboot 重刷/`set_active a`（社区 issue #2 的经验）。
- `prep-16k.py` 的 `extras`/66/984 断言只是打印 WARNING，不阻断；但如果想严格对新契约，可改期望为 65 项/973 B、extras 去掉 `dpu-ubwc=2`。

---

## 6. 本次新增的可复用 artifacts（t2）
- `artifacts\t2\REPORT.md`（本文件）
- `artifacts\t2\verify_artifact.py`：离线验证 zip（boot.img/FD 字符串/ADT 表/manifest）；当前对新产物 `RESULT: PASS`。
- `artifacts\t2\darwinboot_80d1695_to_510e17d.diff`：旧 main loader → r16-uke 510e17d 的完整 diff（631 insertions / 33 deletions；新增 AllocateSpan/DescribeWindow/FindOutsideTable/LocateInputs/PlaceImage/VerifyPackedSector 等）。
- 证据源（t3-seam 已解出，我独立复核）：`artifacts\run-52503695800\images-macos-27.3-uke.zip`、`artifacts\r16-artifact.adt`、`artifacts\nested-fd-r16.fv`/`nested-fd-old.fv`、`artifacts\r16-uke\*`。
