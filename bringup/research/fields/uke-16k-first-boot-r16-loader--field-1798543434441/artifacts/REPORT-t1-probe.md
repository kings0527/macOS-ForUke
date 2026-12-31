# t1-probe 核查报告 — uke 16K 首启 r16-uke DarwinBoot（2026-12-30 10:5x CST）

## 0. 结论速览（可立即行动）

1. **run 52503695800 已成功**（2026-12-29T11:28:10Z = 19:28 CST，job 162432093324 全绿），新 artifact **18138629554** `images-macos-27.3-uke`（103,962,531 B，zip sha256 `cbbceb1899b01fcf31a8d0d0f0da350e5a7a4824e7bf2811d6c4b5f0f32744d7`）已下载并逐项核验（见 §1）。
2. **r16-uke DarwinBoot 确实编进了新 boot.img**：嵌套 FV 里 DarwinBoot FFS 0x8836→0xDC36、PE32 34,816→56,320 B，新二进制含 `darwinboot-memory-excluded` / `darwinboot-loader-inputs` / `darwinboot-memory-outside` / `outside-bs=0` / `payload-disk-outside=0` / "A green square in the bottom-right"；旧的是 34,816 B 且只有 `darwinboot-memory-size`（顶部绿带）。
3. **ADT 校验通过**（按 r16-uke `AdtNode`/`FindOutsideTable` 的每一条硬约束逐项核对，§2）。panic_region 已关（无 `pram` 节点、无 `embedded-panic-log-size`）；excluded 1024 B=64 槽、loader-inputs 64 B=2×32、outside 1024 B=64 槽、outside-kept 80 B=5 条，全零占位；CPU E×3/M×4/P×1。
4. **直接可刷镜像已备好**（不用再跑 prep-16k，避开下面的坑）：
   - `artifacts\flash-ready-52503695800\boot-props-avb-16k-r16.img` 100,663,296 B sha256 `b22ebef941bba2688d54f000d2b44aacf40dd60bf273399c545ee8e141299485`
   - `artifacts\flash-ready-52503695800\vendor_boot_16k-r16.img` 100,663,296 B sha256 `11286a03ce082305f7ae0d3689374224d4b7f3ee9cca1ec331ce2023334bbbaa`（ramdisk=payload sha `3625be35…`）
   - AVB footer 已验：algorithm NONE / rollback 1769904000 / os_version 14 / fingerprint / security_patch 2026-02-01，original image 1,163,264 B。
5. **⚠️ 操作陷阱**：`D:\mipad\tools\prep-16k.py` 在 `D:\mipad\artifacts\images-16k\images-macos-27.3-uke.zip` 已存在（103,955,868 B，是 **旧 run 52480758051 的 zip**）且 >100 MB 时**跳过下载**，直接解压旧包 → 会再次刷上旧 loader！要么先删/改名旧 zip，要么直接用我准备好的镜像。`D:\mipad\build\images-16k\` 现在也全是旧 run 的产物（含旧 diag vendor_boot）。
6. **设备现状**（10:52 CST）：fastboot `717d9bc1` 在线，`battery-voltage: 3755`（比 17:38 的 4291 掉了 536 mV，15 小时待在 fastboot）；本次 `getvar battery-soc-ok / current-slot / slot-retry-count:a` 在这台机器的 fastboot 下返回 unknown/not found（读不到，不代表状态坏了）。当前槽上：`boot_a` = 旧 run 52480758051 的 boot（**旧 loader 80d1695**），`vendor_boot_a` = 18:34 刷的旧 diag（timeout=-1、panic_region 开、16 槽）→ **必须 boot_a + vendor_boot_a 两个都刷新镜像**。
7. **retry 不会耗尽**：17:37 实测 `fastboot set_active a` 之后 `slot-retry-count:a` 回到 7。每次重启前在 fastboot 先 `set_active a`（或刷完后 set_active a）即可把重试计数重置，A/B 不会因为多试几次被判 unbootable。若 `getvar` 读不到 retry，也不用担心，set_active 仍有效。

## 1. run 52503695800 / 新 artifact 证据

`run.log`（408 KB，存 `artifacts\run-52503695800\run.log`）关键行：

- Step 3 checkout UniXNU @ daafee36（子模块先到 80d1695）。
- Step 13 `Use the r16-uke DarwinBoot loader`：`git fetch --depth 1 origin 510e17dcaa…` → `HEAD is now at 510e17d DarwinBoot(r16-uke): port .lzma kernel loader, count EfiBootServicesData in high window & update README`；`MemoryWindow.h`/`LoaderInputs.h` 存在；`grep BLOCK_SIZE` 输出 `27:#define BLOCK_SIZE         SIZE_2MB`。
- Step 14 `Align DarwinBoot window to 32 MiB`：正则替换 `(?m)^#define BLOCK_SIZE\s+SIZE_2MB\s*$`，日志 `DarwinBoot BLOCK_SIZE -> SIZE_32MB`。
- Step 20 `package`：6 个 Mu 补丁全部 `git apply --check` + `apply` 通过（Gic-Spurious/Auth-Service/Boot-Manager/Timer/Usb-Bus/Cpu-Exception-Persist）；`build -p Platforms/Xiaomi/ukePkg/uke.dsc -a AARCH64 -b DEBUG -t CLANGPDB … -D ENABLE_SECUREBOOT=0 …` 成功；`== firmware: …/SILICIUM_UEFI.fd`；`== payload`：`== payload: kernel.macho 141279232 -> kernel.macho.lzma 25127678 bytes`，payload.img 80 MiB；`== bootimg: boot.img (1163264 bytes)`。注意 boot.img 从 1,155,072 涨到 1,163,264（FD 变大所致）。
- 该 run 的 kernel args（payload 阶段）：`gpu-metal=2 native-ufs-mcq=0 bluetooth=0 -v -uketextconsole data-reset=1 data-fua=1 debug=0x14a …`（共 65 token / 973 B；**无 dpu-ubwc=2**，无 offline-legacy-cpu-present=1；`-v -uketextconsole` 在）。

Artifact（`artifacts\run-52503695800\extracted\…`，与 manifest 哈希一致）：

| 文件 | 大小 | sha256 |
|---|---|---|
| boot.img | 1,163,264 | `01b9a2fbe478046b9e34a0b5a874cb4dab2c20e4635ef093b286fcf50ed7b39e` |
| payload.img | 83,886,080 | `3625be358f15601f6e09c2d67954ea4720b9359a74456b2f719ae7ff5ee6e52d` |
| kernel.macho | 141,279,232 | `f2ae5c4536f253efcd6ffc3a601a7b1aa880791361db5748b45f5f7a702f7ddb` |

- `boot.img`：kernel_size=1,154,294（gzip(FD) + **475,578 B DTB**，FDT 0x741ba，`d00dfeed000741ba…`；与旧 run 的 appended DTB 完全相同）；ramdisk=0；DTB 是库存 `qcom,cliffs` DTB（含 stock bootargs/splash，不是 XNU 的 ADT）。
- gzip(FD) 解压 = 5,243,072 B（0xc0 BootShim + FV 0x500000）。FV 内 file#1 为 LZMA GUID 段嵌套 FV：旧 4,370,440 B → 新 4,390,920 B（+0x5000）；内层 DarwinBoot FFS（GUID `1b64af87-8415-4b57-9b16-680d70913b9f`）：旧 0x8836 / PE32 34,816 B → 新 0xdc36 / PE32 **56,320 B**。
- PE32 字符串对比：新含 `darwinboot-memory-excluded`、`darwinboot-loader-inputs`、`darwinboot-memory-outside`、`outside-bs=0`、`payload-disk-outside=0`、`outside-splash-tail=0`、`outside-unused-pil=1`、`Exiting boot services. A green square in the bottom-right`；旧只有 `darwinboot-memory-size`、`Exiting boot services. A green bar across the top`。→ 新 boot.img 里确实是 r16-uke。
- `kernel.macho` 段：Base `0xfffffff007004000`，End `0xfffffff00f6c0000`，span `0x86bc000`；Base mod 32 MiB = `0x1004000`，mod 2 MiB = `0x4000`。
- **旧失败 boot（17:38）已经用了 32 MiB BLOCK_SIZE**：旧 run 52480758051 的 package.yml 里 32 MiB 补丁是旧字符串替换，`#define BLOCK_SIZE   SIZE_2MB\n` 在旧 loader 中匹配成功（旧 run 日志），且 `args pa 0x8C96C0000 = Address + 0x86bc000` → Address=`0x8C1004000`，mod 32 MiB=`0x1004000`，与内核 Base 同余。→ **32 MiB 对齐不是 17:38 死因**；r16-uke 带来的真正新变量是 window-auto 选窗 + 填 excluded/loader-inputs/outside 表。
- 同一 UEFI：旧 run 与新 run 都是 `williammeow0/uefi-uke @ 4961aab7`（旧 run 日志确认）；其 `MemoryMapLib.c` 含 8GB SKU 专用高 DRAM 分段与 boot stamps/pram 保留（见 §3）。

## 2. r16-uke 编译 / ADT 校验（问题 2）

- **编译**：CI 在 uefi-uke(4961aab7)+EDK2 CLANGPDB DEBUG 下成功编出 5 MiB `SILICIUM_UEFI.fd`，并在最终 boot.img 的嵌套 FV 中验证到 56,320 B 的 DarwinBoot PE32（§1）。`DarwinBoot.inf`（r16-uke）列出的 `MemoryWindow.h`/`LoaderInputs.h`/`PackedRamdisk.h`/`Entry.S`/`Lzma/*` 都在 510e17d 树中；`WindowSize.h` 是头文件不在 INF 源列表。r16-uke 分支 tip 就是 510e17d（2026-12-06，之后无新提交；main 仍 80d1695）。
- **ADT 逐条对照 r16-uke 解析代码**（`DarwinBoot.c` AdtNode/FindOutsideTable，510e17d）：
  - `darwinboot-memory-size`：8 B，值 `0x130000000`，`DarwinWindowSizeValid` = [256 MiB, 16 GiB] 且 2 MiB 对齐 → 通过。
  - `darwinboot-memory-excluded`：需 len≥16、16 对齐、且 `IsZeroBuffer` → 实际 **1024 B = 64 槽**、全零 → `ExcludedCapacity=64`，通过。
  - `darwinboot-loader-inputs`：需 len == `DARWIN_INPUT_COUNT(2) * DARWIN_INPUT_RECORD_SIZE(32)` = 64 B 且全零 → **64 B** 全零，通过。
  - `darwinboot-memory-outside`（FindOutsideTable 全文扫描）：len≥16、16 对齐、全零 → **1024 B = 64 槽** 全零，通过。
  - `darwinboot-memory-outside-kept`：80 B = 5 组（0xa7000000+0x10c0000、0xae000000+0xa000000、0xc8000000+0x2000000、0xd0000000+0x10000、0xe5400000+0x1040000）。
  - `/chosen/memory-map`：`PackedRAMDisk`/`TrustCache`/`GpuAddon`/`RootPolicies` 各 16 B 全零占位（AdtNode 要求 Path==2、len==16）→ 通过；loader 会写回真实区间。
  - 关键属性都在 `/chosen` 直接子节点（Path==1）；键名都 ≤31 字节且有 NUL；无重复键。
  - **panic_region 已关**：新 ADT 无根级 `pram`、无 `/chosen/embedded-panic-log-size`（旧 artifact 有 `pram reg=(0x9FFE00000,0x200000)` 与 size=0x200000）。
  - CPU：cpu0-2 `E`、cpu3-6 `M`、cpu7 `P`，有 `psci`；`gmu-memory reg=(0xc8000000,0x2000000)`。
- **r16-uke 行为**（510e17d 源码）：有 excluded 表时默认 `window-auto` 开启（除非 args 带 `window-auto=0`）；`DarwinDynamicHighWindowSize(Block=32MiB, Min=256MiB, Max=16GiB)` 取 ≥4 GiB 可释放内存的 MinStart..MaxEnd 向外对齐 32 MiB；`AllocateSpan` 用 `DarwinWindowStart` 按窗口内可用字节最多选点：`Candidate = align_up(run_start,32MiB) + (Kernel.Base & 0x1FFFFFF)`，只分配 Head（`ALIGN(Used + max(Window/64,32MiB), 4K)`），其余保持 Conv，由 `DarwinWindowExclusions` 写成 excluded 表；`ExitBootServices` 后再算一次 outside 表；`DarwinEnter(..., HeadSize, ...)` 只把 Head 当 owned size 传给 Entry.S 的 `DarwinEnter`（x3=owned size；入口参数 `ArgsAddress, entry, Address, HeadSize, video, size`）——即 16K 下只刷 Head 的 cache。这些代码与上游 README 的 r16-uke 描述一致。

## 3. 8GB SKU 上的 r16-uke 预测（用于对照首启照片，很关键）

依据 `williammeow0/uefi-uke@4961aab7` 的 `MemoryMapLib.c`（已核对 GitHub raw 与本地 uefi-pr7 内容一致，仅 CRLF 差异）：8GB SKU 高 DRAM Conv：
`frag1 0x880000000 + 0x2FA00000`（762 MiB）、`frag2 0x8B0000000 + 0x9E00000`（158 MiB）、`frag3 0x8BA200000 + 0x1C00000`（28 MiB）、`main 0x8C0000000 + 0x13FDF0000`（5 GiB − 2.0625 MiB）；保留 `Uke Boot Stamps 0x9FFDF0000+0x10000`、`Uke Pram Window 0x9FFE00000+0x200000`；低 4 GiB 另有 mpss_reclaim 204 MiB/trust_ui_vm 68 MiB/oem_vm 76 MiB/DXE Heap 等 Conv。

离线复算（`artifacts\predict_r16.py`；未计 UEFI 运行时分配）：

- `window auto = 0x180000000`（6.000 GiB；config 0x130000000，high 0x880000000..0x9ffdf0000，usable ≈ 6065.9 MiB）
- `PlaceImage Used = 0x9820000`（152.12 MiB），reserve = 96 MiB → **HeadSize = 0xF820000（248.12 MiB）**
- frag1 头 248 MiB 放得下 → **PhysicalBase = 0x881004000**（mod 32 MiB = 0x1004000，与内核 Base 同余）；窗口 `[0x881004000, 0xA01004000)`；**args pa = 0x8896C0000**；entry pa = 0x881004000 + (Kernel.Entry−Base)（旧 boot 的 entry pa 可从 OCR 反推）。
- 干净图上窗口内 excluded = **4 条**：
  `0x8afa00000 + 0x600000`（6 MiB）、`0x8b9e00000 + 0x400000`（4 MiB）、`0x8bbe00000 + 0x4200000`（66 MiB）、`0x9ffdf0000 + 0x1214000`（2.0625 MiB 保留尾 + 16.016 MiB 窗口超出 DRAM 顶）
  → `MemorySizeActual ≈ 0x17A1EC000`（5.908 GiB）；`topOfKernelData = 0x88A824000`，内核 panic 检查阈值 `top+KernelReserve` ≈ 0x890824000 < 首条 excluded `0x8afa00000` → **不会触发 `arm_vm_excluded_init` 的 panic**。
  （若 UEFI 运行时还有 BsData/RtData 分配落在窗口内，excluded 条数会略多于 4，仍远小于 64。）
- **照片对照 oracle**：新首启的 UEFI 大字屏上应出现（前一次 17:38 没有这些行）：
  - `DARWINBOOT: window auto 0x180000000 (config 0x130000000, high 0x880000000..0x9ffdf0000 usable 0x…)`
  - `DARWINBOOT: window head=0xf820000 usable=0x17a1ec000 excluded ranges=4 of 64` 及 4 行 `DARWINBOOT: excluded …`
  - `DARWINBOOT: free memory outside the window: N ranges of 64, …`
  - `ARM64 va=0xfffffff007004000 pa=0x881004000 args=0x8896c0000 entry=0x… owned=0x180000000`
  - `disk 0x… + 0x… type … state …`、`initrd …`
  - 且 **右下角 24×24 绿方块**（不再是顶部绿带）。
  - 若屏幕仍是顶部绿带 / 无 `window auto` 行 → 刷到了旧 boot.img。

上游的对照：Allenwdk/uefi-uke main 是 12 GB reference 图（高区 `0x8C0000000+0xC0000000` 与 `0x980000000+0x180000000`，合并 9 GiB；mpss/trust/oem 都是 Reserved；无 pram/boot-stamp 保留；DXE Heap 只在 0xBAB00000）→ r16-uke window-auto 会是 9 GiB。所以 **“我们的 8GB 图 + window-auto(6 GiB/0x881004000)”是本次真正新的组合**；不过 `memwired-booter-size-accounting.patch` 头注释记载过一个真实桌面启动：`memSizeActual 0x17b2fc000 against memSize 0x180000000`（6 GiB 窗口、排除约 77 MiB）——说明 6 GiB window-auto + excluded 机制在上游硬件上跑通过（到桌面），且排除量级与我们预测的 94 MiB 同型（6+4+66 MiB 三条大洞 + 尾部）。

## 4. 问题 1：fork vs 上游 origin/main 的其余差异清单（除 DarwinBoot 版本）

origin/main 已到 **f1c1674**（2026-12-30 01:36 CST），但 board.toml 与 7560d9c 快照逐字节相同（`upstream_board.toml` == `origin_main_board.toml`）。fork `board.toml` 相对它 54+/16−：

| 项 | 上游 | 我们 fork | 评估（对“console 前静默死”） |
|---|---|---|---|
| DarwinBoot | README 写 r16-uke，但 package.yml 用 core daafee36 子模块 pin 的 **80d1695**（旧 main） | 36eec6f 起显式 checkout **510e17d** + 32 MiB 补丁 | 已修；旧 boot 的确跑的是 80d1695（顶部绿带 + 34,816 B PE） |
| panic_region | 注释掉（0xFF800000:0x380000） | 注释掉（曾 0x9FFE00000:0x200000，42f4fc0 关） | **17:38 失败 boot 里唯一新开的危险项**；上游注释明确 “node+size present → dies before console（b156/b158/b175）”。现在与上游一致=关 |
| Mu patches | `["Gic-Spurious.patch"]`（1 个；Allenwdk main 仓库里其实有 5 个补丁但 board.toml 只让 unixnu 应用 1 个） | 6 个全列（含我们新增的 Cpu-Exception-Persist.patch，13 KB） | 纯固件层；12-26 实测 stock Mu 会复位不进菜单。17:38 与本次 UEFI 都带这 6 个且已到 hand-off + 内核入口 → 不是 post-handoff 嫌疑 |
| ENABLE_SECUREBOOT | "1" | "0" | 固件层；PR7 UEFI 开 SB1 会拒签未签名 DXE（12-26 实验 51852623022/51853685833 复位回 fastboot）。已证明能到 hand-off → 非嫌疑 |
| [bootimg] dtb | 无（用设备树编译出的 hardware.dtb） | `dtb = "build/uke/uke.dtb"`（库存 vendor_boot DTB，package.yml 从 device/firmware/vendor_boot/uke.dtb 拷入） | 该 DTB 只给 ABL/UEFI（splash/早期 UEFI），**不给 XNU**（XNU 拿的是 ADT）。新 boot.img 的 DTB=475,578 B stock cliffs DTB，与旧 run 完全相同；17:38 已带它到 hand-off → 非嫌疑 |
| [payload] runtime enabled | false（注释：等 owner-root 配置与 seed UUID 对齐后一次性打开） | true（12-25 起，配合 --data-ramdisk/--gpu-addon） | 只影响 userland/Data seed/GPU addon；payload 带 scratch-data.img 21.3 MB + V2 gpuaddon（17.7 MB）+ trustcache 451,556 B + vroot 1,712 B；不进入 console 前内核路径 |
| [payload] timeout | 缺省（core 默认 3 s） | `timeout = 0` | 我们的 UEFI 定时器不触发（UKE-BEAT 0 callbacks），>0 会永远停在菜单；17:38 已用 0 自动进 xnu → 正确且已验证 |
| kernel_args 基础 60/61 项 | 61 项（含 offline-legacy-cpu-present=1，-uketextconsole 被注释、gpu-metal=1、bluetooth=1） | 60 项（唯一差：去掉 offline-legacy-cpu-present=1，default=1） | 无实质差异 |
| 16K extras | README 2.5：`gpu-metal=2 dpu-ubwc=2 acm=3 sep=3 gunyah-probe=1 gunyah-cma-mb=2048` | `gpu-metal=2 native-ufs-mcq=0 bluetooth=0 -v -uketextconsole data-reset=1 data-fua=1`（65/973 B；**本次去掉了 dpu-ubwc=2**，旧跑有 66/984 B） | 我们多 `-v -uketextconsole`（诊断必需）；少 acm/sep/gunyah（安全/VMM/后续阶段，不影响 early console）；dpu-ubwc=2 只关显示 UBWC，且 17:38 带着它也没过 console → 非嫌疑 |
| owned_memory_size / excluded / outside / loader_inputs | 0x130000000 / 64 / 64 / true，outside_reserved 5 条 | 完全相同（仅注释不同） | 一致 |
| core `M` cluster 补丁 | 上游 README 的三簇 dts 同样要 M；其 package.yml 快照较旧（Nov-11 core） | package.yml 在构建期把 core `devicetree.py` 的 E/P 校验放宽为 E/M/P | 纯构建期；ADT 里已见 E/M/P 与 psci；与 16K scheduler patch 一致 → 非嫌疑 |
| UEFI 仓库/内存图 | Allenwdk/uefi-uke main：12 GB reference 图（高区 9 GiB 连续、pram 不保留、mpss/trust/oem Reserved） | williammeow0/uefi-uke @4961aab7（PR7）：8 GB SKU 图（3 个高区 fragment + 5 GiB 主区 − 2.0625 MiB、boot stamps/pram 保留、mpss/trust/oem Conv、DXE Heap 两段） | **唯一进入 r16 选窗逻辑的差异**：上游图 window-auto=9 GiB，我们=6 GiB（§3）；机制已在 12 GB/6 GiB 桌面启动上验证过（memwired 头注释），但 8 GB 图 + 6 GiB 窗口是首次上机 |
| userdata last_lba/data_gib、zap sha、gpu 固件 pin | 256 GB/192 GiB/旧 pin | 128 GB/87 GiB/本机实测 pin | 纯存储/数据，与首启 console 无关 |

**结论（问题 1）**：除已被换掉的 DarwinBoot 版本外，其余差异要么只作用于固件/UEFI（6 Mu 补丁、SB0、PR7 图）且已被 17:38 那一轮证明能走到 hand-off + 内核入口，要么只作用于 userland/显示（runtime、gpu addon、dpu-ubwc、acm/sep/gunyah 参数），要么只影响 ABL/UEFI 的 DTB（stock DTB，两轮相同）。**真正改变内核 early boot 输入的新变量只有两个**：(a) panic_region 开→关；(b) DarwinBoot 从 80d1695（不填表、4.75 GiB 窗@0x8C1004000）换成 r16-uke（填表、window-auto 6 GiB 窗@0x881004000、excluded 4 条、outside 开）。所以新 run 是对“panic_region 是主因”与“缺 r16 表是主因”的**合并验证**，不能区分两者；若要区分，只需下一节的一步诊断。

## 5. 问题 3：若 r16-uke 仍失败 — 原因排序 + 一步诊断

### 5.1 若新镜像（as-is）仍“三条带/无内核文本”静默死

先看照片里的 UEFI 行（这些是免费的、必出的证据）：

- **若出现 `window auto 0x180000000 …` + `window head=0xf820000 … excluded ranges=4 of 64` + 右下角绿方块**：r16-uke 已按预测选窗并填表；死因在**内核 early boot**（MMU 之后、console 之前，所以肉眼仍只有蓝/洋红带）。此时按可能性排序：
  1. **新启用的 excluded/loader-inputs/outside 路径在 8 GB SKU 图上出问题**（首次上机）：`arm_vm_excluded_init` 的 `topOfKernelData + reserve` panic 已离线排除（§3）；剩余可能是 excluded 页在 `pmap`/`vm_resident` 的 page-array 处理、或 `arm_vm_outside_init`（低 4 GiB 的 mpss 204 MiB + DXE heap 残段 + trust/oem 144 MiB → 跨度约 1.76 GiB ≤4 GiB，条件满足会被采纳）在 8 GB 图上触发的 panic/hang。所有这类 panic 在 vcattach 之前都**没有字**，与 MMU-on 立即死肉眼不可分。
  2. **与 DarwinBoot 无关的 16K 内核 early-boot 问题**：旧 boot 已证明 PhysicalBase 同余（32 MiB）成立、内核执行到洋红带（`msr sctlr_el1, x0` 前）；若把窗/表退回旧行为后仍死在同一位置，则问题在 16K 内核的 bootstrap/arm_vm_init 本身（该内核只在 12 GB reference 上验证过；我们 8 GB 图/参数或 M-cluster 调度补丁可能未覆盖）。
  3. panic_region 若仍是元凶则新镜像应直接进 console；若仍死 → 基本可排除 panic_region（它已关）。
- **若没有 `window auto` 行/仍是顶部绿带**：刷错镜像（旧 boot.img，见 §0 的 prep-16k 坑）；先重刷 `boot-props-avb-16k-r16.img` 验证右下角绿方块。
- **若出现 `NO WINDOW …` / `DARWINBOOT: boot refused` / `NO WINDOW <size> HEAD <size>`**：选窗/头分配失败（UEFI 运行时在 frag1 里留下了 248 MiB 的洞）→ 用 `window-auto=0` 强制走 4.75 GiB 主区（`0x8C1004000`，旧 boot 的成功选点）。

### 5.2 一步到位的诊断（不需要重新构建；已备好 diag vendor_boot）

**B 方案（单次重启即可二分“新窗/表/outside 路径” vs “内核本身”）**：保持新 `boot_a`（r16-uke loader）不变，只把 `vendor_boot_a` 换成 `artifacts\diag-r16\vendor_boot-r16-winauto0-memout0.img`（sha256 `5e6a0363fda64017a630a0a7dda7a9867c8ddc9ed28bb397a6d39924e3d80def`；payload toml args = 正式 973 B 去掉 `offline-mobile-graphics-client=1`（显示侧 userland 参数，与 early boot 无关）再加 `window-auto=0 memory-outside=0` → 66 token/971 B；已读回验证；不带任何开关的 base 重打包与正式 vendor_boot 逐字节相同 `11286a03…`，证明原地 FAT 编辑只改了 toml）。

该配置的语义（kill-switch 均按 r16-uke / 内核源码核对）：
- r16-uke loader 仍工作、仍填 `darwinboot-loader-inputs`（64 B 记录）与 `darwinboot-memory-outside` 表（loader 侧照填）；
- `window-auto=0`（`DarwinBoot.c:1257`，`DarwinBootArgDisabled` 做空白分隔 token 精确匹配）→ 窗口 = config `0x130000000`（4.75 GiB）；`AllocateSpan` 选 **0x8C1004000**（与 17:38 失败的旧 loader 同一物理基址、同余），窗口完全落在 `0x8C0000000..0x9FFDF0000` 主 Conv 区 → **excluded 条数 = 0**（`arm_vm_excluded_init` 见 count==0 直接 return = 旧行为）；
- `memory-outside=0`（内核 `arm_vm_outside_init()` 开头 `PE_parse_boot_argn("memory-outside", &wanted, …)`；wanted=0 直接 return）→ **内核不采纳 outside 表**（注意：`outside-bs=0` 只是把 outside 表收窄成 Conv-only/64 KiB 对齐，**并不关闭** outside 采纳；真正关闭要用 `memory-outside=0`）；
- panic_region 关（与正式镜像相同）。

判读：
- **B 能进 console** → 死因在 newly-enabled 的 window-auto/excluded/outside 路径（不是 panic_region、不是内核本身、不是 loader 编译问题）。下一步分两叉：
  - 刷 `vendor_boot-r16-memout0.img`（只加 `memory-outside=0`，sha `fbf14720…`；window-auto 6 GiB + excluded 4 + 不采纳 outside）：**能进 console** → 元凶是 outside 采纳（`window-outside-memory-adoption` 在 8 GB 图的低 4 GiB 各段组合）；**仍死** → 元凶是 window-auto/excluded（6 GiB 跨 fragment 窗 @0x881004000 或 excluded 4 条）。
  - 若上一步指向 window-auto/excluded：刷 `vendor_boot-r16-winauto0.img`（只关 window-auto，sha `7df43162…`；4.75 GiB/excluded 0、outside 仍开）应能进 console，用于确认。
- **B 仍静默死**（照片应显示 `args … window 0x130000000 bytes`、没有 `window auto` 行、`excluded ranges=0` 或无 excluded 行）→ 17:38 的死与 r16 表/选窗/outside 均无关、panic_region 也已排除：问题在 16K 内核 early boot 本身（或 r16 相对旧 loader 的 head 行为差异：只占 Head 而非整窗、`DarwinEnter` 只 flush Head、`Args->MemorySizeActual` 由 DescribeWindow 赋值等）。下一步应加内核侧探针（entry-probe 在 `msr sctlr_el1` 之后、`arm_vm_init`/`arm_vm_excluded_init`/`arm_vm_outside_init`/`pe_init` 各加色带或屏幕字符；内核构建 ~40 min），或先对比 12 GB reference 的成功参数/内存图；在此之前不要盲试其它 r16 参数。
- 每次重启前在 fastboot 执行 `fastboot set_active a` 重置 retry=7（防止 A 槽被判 unbootable）；每次只改 `vendor_boot_a`（boot_a 保持新 r16-uke），刷完 `fastboot reboot`，15–30 s 内拍照 + 看 PnP（adb/Apple 设备是否出现）。

诊断镜像清单（`artifacts\diag-r16\`，均 100,663,296 B，ramdisk=对应 payload；`vendor_boot-r16-base.img` 与正式 `flash-ready\vendor_boot_16k-r16.img` 同一 sha）：
| vendor_boot | args 变化（相对正式） | args 字节 | sha256 |
|---|---|---|---|
| `vendor_boot-r16-base.img` | 无（= 正式新 vendor_boot） | 973 | `11286a03ce082305f7ae0d3689374224d4b7f3ee9cca1ec331ce2023334bbbaa` |
| `vendor_boot-r16-winauto0-memout0.img`（**B 首选**） | −`offline-mobile-graphics-client=1`，+`window-auto=0 memory-outside=0` | 971 | `5e6a0363fda64017a630a0a7dda7a9867c8ddc9ed28bb397a6d39924e3d80def` |
| `vendor_boot-r16-memout0.img` | +`memory-outside=0` | 990 | `fbf14720bb4262f9495b598218a64a655a21cb1a3f9ebde02aaab78c5592bd46` |
| `vendor_boot-r16-winauto0.img` | +`window-auto=0` | 987 | `7df4316245a82e4f3ff06a9a347b02292b7831ff4553add30998e4919031f54d` |
| `vendor_boot-r16-winauto0-outbs0.img` | +`window-auto=0 outside-bs=0` | 1000 | `80dc2f275c0f7fe8a09764da860284265e897c906a12bf6bfe2bf0358a5790aa` |
| `vendor_boot-r16-outbs0.img` | +`outside-bs=0` | 986 | `9ee2357cfeeeb9b48b0c729c99ca4f71aa3e2318b29aa845faeb434018452ef8` |
| `vendor_boot-r16-outbs0-pd0.img` | +`outside-bs=0 payload-disk-outside=0` | 1009 | `db417982cbed35694da00ae3de815c9e3b33c3abc91754d18e2c6a839fa97ee5` |
| `vendor_boot-r16-winauto0-outbs0-memout0.img` | −`offline-mobile-graphics-client=1`，+`window-auto=0 outside-bs=0 memory-outside=0` | 984 | `a680216a6b9db016a10890f87dcfd29a4b1cd5f19d5542530ba603db3fb11d4c` |

注：core 构建期限制 args ≤1000 B（`payload.py:39`，仅构建时校验）；运行期菜单把 toml 的 args 原样作为 UTF-16 传下去，DarwinBoot `CommandLine[1024]` 上限 1023 字符（`DarwinBoot.c:1093,1134`），所以 1000/1009 B 的诊断 args 运行期可接受。`window-auto=0`/`outside-bs=0`/`payload-disk-outside=0` 由 `DarwinBootArgDisabled()` 按空白分隔 token 精确匹配；`memory-outside=0` 由内核 `PE_parse_boot_argn` 解析。

## 6. 证据文件索引（本目录 `artifacts\`）

- `run-52503695800\run.log` — run 全量日志；`run-52503695800\extracted\` — 新 artifact 解包（boot/payload/kernel/manifest）。
- `flash-ready-52503695800\` — 新镜像成品（boot-props-avb + vendor_boot + json）。
- `diag-r16\` — 诊断 payload/vendor_boot 变体（§5）。
- `r16-artifact.adt` / `old-artifact.adt` + `adt_parse.py` / `adtprops.py` — 新旧 ADT 解码对照。
- `fd-r16.bin` / `fd-old.bin`、`DarwinBoot_fd-r16.efi` / `DarwinBoot_fd-old.efi`、`nested_fv.py` / `extract_db_pe.py` / `fv_scan2.py` — UEFI FD 嵌套 FV 解压与 DarwinBoot PE 对比。
- `darwinboot-r16\` — r16-uke 510e17d 的 `DarwinBoot.c`（68,876 B，sha256 `71A1968F…`，与 GitHub blob 一致）、`MemoryWindow.h`、`LoaderInputs.h`、`BootArgs.h`、`Entry.S`、`WindowSize.h`、`DarwinBoot.inf`。
- `predict_r16.py` — 8 GB 图上的 window-auto/Head/候选点/excluded 离线复算；`macho_segs.py` — kernel.macho 段/Base。
- `MemoryMapLib-4961aab7.c`（= 实际编译的 UEFI 图）、`MemoryMapLib-Allenwdk-main.c`（上游图）；`flash-ready` 里 `prep_new_artifact.py` — 从新 artifact 出镜像的脚本（不改 `D:\mipad\build` 和 `D:\mipad\artifacts`）。
- `D:\mipad` 下未改任何源码/构建产物；只写了本 artifacts 目录。
