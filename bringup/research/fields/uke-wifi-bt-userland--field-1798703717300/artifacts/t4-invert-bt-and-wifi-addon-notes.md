# t4-invert — Bluetooth 最小路径 + Wi-Fi addon 注入交叉验证

时间：2026-12-31 16:10 CST。只读调查 + 离线候选构建（未刷机、未改 7035g / 工具目录）。
候选在 `artifacts/candidate-7035i-bt/`、`artifacts/candidate-7035j-wifi-bt/`。

## 0. 结论（先看这里）

1. **7035g 现在的蓝牙是"完全没开"，不是缺文件**：7035g 的 `unixnu.toml` args 里 **没有 `bluetooth=0` 也没有 `bluetooth=1`**
   （997 B；`bluetooth=` 0 次）。`BluetoothProbe.cpp:656` 的 `uke_bluetooth_probe()` 在
   `PE_parse_boot_argn("bluetooth", …)` 缺失/为 0 时直接 return；内核不会给 WCN6750 上电、不会发布
   `bluetooth` IOService 节点，所以蓝牙设置里"看不到"是预期行为。**修复 = args 末尾追加 ` bluetooth=1`（12 B → 1009 B ≤ 1023）**。
2. **clean 12-30 内核二进制里已包含 12-28 BT 修复**（`drivers/QcaBluetooth`）：
   `qbt_boot_controller`、`qbt_geni_set_tx_cts` 符号存在；旧 API `qbt_boot_soc` 不存在。
   启动链也带上了：`sheng_bluetooth_probe` 符号 + `patches/xnu/zzzzzzzzzzzzzzzzzzzz-uke-bluetooth-start.patch`
   （`bsd_autoconf()` → `uke_usb_probe()` 后调用 `sheng_bluetooth_probe()`）；内核有 `uke_bluetooth_probe` 符号。
3. **当前 7035g addon 的蓝牙用户态/固件已齐全且与 26C5035r 对得上，不需要改 addon**（见 §2）：
   `BlueTool` / `bluetoothd` / `QcaBTType0.dylib` / `msbtfw12.mbn` / `msbtfw12.tlv` / `msnv12.bin` 全在 addon 里，
   4 个可执行文件 CDHash 都在 payload 的 trustcache 里；root 镜像里的 stock launchd job
   `/usr/sbin/BlueTool -R`、`/usr/sbin/bluetoothd` 会通过 addon 的 `sbin/`→`/usr/sbin` overlay 命中我们替换的二进制。
4. **`bluetooth=1` 安全性：证据支持可试，但不是 100% 证明，需按"可回退测试"处理**。支持证据：12-28 修复之后
   上游 `board.toml` 默认参数就是 `"bluetooth=1"`；README（12-29 提交 1834a08805）与 AGENTS.md（Run 52504140963,
   06be091）声称 BT 音频硬件已验证；README.zh-CN 同。反面/不确定：12-19 的 5/5 硬死机（`bt267d`，PR #1 的
   `docs/BRINGUP-MACOS27-UKE-20261219.md:66-68`）报在 `BluetoothProbe::resources()`（`[bluetooth dma]` 之前），
   而 12-28 提交只改了 `drivers/QcaBluetooth/{qbt.h,qbt_geni.*,qbt_linux.c,tests}`，**没有改**
   `BluetoothProbe.cpp` / `SmmuBypass` / `WcnPower`；上游"已验证"没有附日志。fork `package-clean.yml:293-300`
   仍写 `--kernel-arg bluetooth=0`（注释 "known 5/5 hard hang"），是 12-19 旧结论。故：**最小风险顺序 = 先 Wi-Fi
   (7035h)，成功并留存 7035h 为新高点后，再在 7035h 基础上加 ` bluetooth=1`（7035j）**；若 BT 挂，回刷 7035h（Wi-Fi 成果保留）。
   若暂不采用 7035h，则用 `7035i-bt`（=7035g+bluetooth=1，只测 BT），回退到 7035g。
5. 离线候选（只改 `unixnu.toml` 的 args；addon/tc/seed/kernel/boot_a/root 镜像与 base 完全一致）：
   - **BT-only 最小测试**：`artifacts/candidate-7035g-bt/vendor_boot-clean-addon-7035g-bt.img`
     sha256 `13bc50416fc021919adc36e636ef1deedc1de1290777f5daa808f0c2f0f4fb36`（= 7035g + ` bluetooth=1`，args 1009 B；
     payload sha256 `c2826db788bbab7081d4e506f096fb7158845b0b3c26b524d8dfbe9f76ee25ce`）。
   - **Wi-Fi+BT 唯一推荐镜像（t2-probe 的 7035i，基于 16:10 重建后的 7035h，job 直指 `/private/var/ngpu/sbin/unixnu-wpa_supplicant`）**：
     `artifacts/candidate-7035h/vendor_boot-clean-addon-7035i.img`，sha256
     `d342141c9b4c085582c1d568f11c96b3167c2ea96a8855cc8fd5ee337ae944c9`；payload sha256 `ce2bd8b22cb2f9d9ac173feec83ee04190e13ca1d31851d60cf6c1a6f315b5e2`。
     其 base 7035h：payload `04047eb2c4e08aa898eef33a956878e1deed281c6a72da922569c02158ab51dd`、vendor_boot
     `b4e88a856e848175d74295b1d65acb15c6debbdc6056481d95f88f76a0e43bcc`；7035i 是 7035h 的 TOML args 追加 ` bluetooth=1`。
   - **我的等价交叉验证**：`artifacts/candidate-7035j-wifi-bt/vendor_boot-clean-addon-7035j-wifi-bt.img`，sha256
     `36b35bf5f4475db5f2d30962cf2fbed2081265205aad0e64dfcdc1a40f74ef20`（payload `dc4145fc77fd51584dd080897e73340bc9a2cd36c0e36010585dedf3c869404e`）。
     它基于同一份 16:10 的 7035h；与 t2 的 7035i **payload 内 addon/tc/TOML/所有部件逐字节相同**（TOML sha256 `0c1e6a5dbc63c630f5bba299489afc93add880c11635bce999641c942cb16102`），
     仅 FAT 元数据/分配不同导致整文件 sha 不同；可作交叉校验，不必单独刷。
   - 独立复核脚本 `t4-verify-bt-candidates.py` 输出见 §4；全部通过。

## 1. 蓝牙启动链与 boot-arg（证据）

- `package/BluetoothProbe.cpp:654-667`: `uke_bluetooth_probe()`：`if(!PE_parse_boot_argn("bluetooth",&enabled,...) || !enabled) return;`
  → 只在 `bluetooth=1` 时启动。`sheng_bluetooth_probe()` 转发它。
- `bsd_autoconf()` 调用链：`patches/xnu/zzzzzzzzzzzzzzzzzzzz-uke-bluetooth-start.patch` 在 `uke_usb_probe()` 后调用
  `sheng_bluetooth_probe()`；内核 binary 有 `sheng_bluetooth_probe`、`uke_bluetooth_probe`、`native_bluetooth_stats` 符号。
- worker（`BluetoothProbe.cpp:560-...`）：先等 `native_gpu_addon_stage >= 1`（GPU addon 写完），再最多等 15 s
  Wi-Fi stage≥13（clean 7035e 日志 40.829 s 已 `UKE WIFI: stage=14`），然后上电、`[bluetooth dma]`、
  `[bluetooth] power=…`；固件从 `/private/var/ngpu/firmware/qca` 读（`BluetoothFirmware.h`：
  `UKE_BT_FIRMWARE_PREFIX "firmware/qca"`，`UKE_BT_FIRMWARE_ROOT "/private/var/ngpu/firmware/qca"`）。
- 节点发布（`address()`）：`/chosen/mac-address-bluetooth0` + `/arm-io/bluetooth/local-mac-address`，并建
  `IOService`（`device_type=bluetooth`, `transport-encoding=1`, `transport-speed=3000000`, `local-mac-address`）挂到 platform；
  MAC 由 `unique-chip-id` FNV 生成（本地管理位）。
- 7035g 实际 args（从 payload 读出，`t4_payload_args.py`）：997 B，**无 `bluetooth=` token**（clean 原始 payload 是 978 B 带
  `bluetooth=0`；7035g 是删掉它后加了 `gpu-bundle-system=0 exec-log=1`）。所以是"追加 ` bluetooth=1`"→ 1009 B，
  而不是把 0 改成 1。`log=1` 已在 args 中，`[bluetooth …]` 的 printf 会进 UFS ring 日志。
- 参数预算：DarwinBoot `CommandLine[1024]`，`DarwinBoot_r16-uke.c:1093,1134` 拒绝写入 index≥1023 → **最多 1023 字符**；1009 字符 + NUL（index 1009）OK。
  注意 `log-bluetooth=2` 需要再加 ` log-bluetooth=2` 16 B → 1025 > 1023；若要开诊断：去掉 `-v `（3 B）后
  1009-3+16=1022（仍 ≤1023），或另删一个 ≥2 B 的 token。不建议和首次 BT 测试同时改。
  **注意 core `scripts/unixnu/payload.py:39` 仍强制 ≤1000 B**（`check_args`）；直接改 TOML 绕过了它，但不要再对改过的 TOML 跑
  `unixnu` payload 重建（会报 `limit is 1000`），除非再删 9 B 以上。
  `bt-rails=0` 不需要（默认投票开）；`log-bluetooth=2` 才会启动 `processWatch` 打印 `[bluetooth proc]` 行（`bt.log>=2`）。

## 2. 蓝牙 addon 文件核对（当前 7035g 的 34 项 addon，实测）

| addon 路径（落点） | 大小 | sha256 / cdhash | 核对 |
|---|---|---|---|
| `sbin/BlueTool` → `/private/var/ngpu/sbin`→`/usr/sbin/BlueTool` | 54,176 | sha `0bba23eb…c6c7d1f`；cdhash `96c854da201a57006dff1d73919bdca935947146` | trustcache **命中** ✓ |
| `sbin/bluetoothd` → `/usr/sbin/bluetoothd` | 12,548,320 | sha `a7723f27…3fbbde5`；cdhash `0a15e3a72da18bc7b2443a7e676e30a72a09d028` | trustcache **命中** ✓ |
| `lib/QcaBTType0.dylib` → `/usr/lib/QcaBTType0.dylib` | 69,072 | sha `d3dcddfb…f4f2e03c`；cdhash `67c03a58c7f9884be9d700eaf10e50ad3f479add` | trustcache **命中** ✓；root 镜像无此文件，靠 lib overlay |
| `firmware/qca/msbtfw12.mbn` | 105,956 | `8b7d7531…f22b6cae6` | = `firmware/bluetooth/manifest.json` ✓ |
| `firmware/qca/msbtfw12.tlv` | 93,744 | `4e18f591…93254e0` | = manifest ✓ |
| `firmware/qca/msnv12.bin` | 6,206 | `4a039a68…c8faaa609` | = manifest ✓ |
| `sbin/QcaBluetooth.runtime` | 365 | JSON：`native_input_sha256=82e244d5…`，files 哈希与上表一致 | 与 `native_macos27.ORIGINAL_SHA256=82e244d5…` 一致 ✓ |

- **关键匹配**：WSL 读 root 镜像 `/usr/sbin/bluetoothd`（37,723,136 B 通用二进制）→ arm64e slice sha256 =
  `82e244d5dcafbc150e820416ac7037debc9def106eae043ee51ed4e2c84e7721`，正好等于 addon marker 与 `native_macos27.ORIGINAL_SHA256`
  → 替换 daemon 是为我们这份 26C5035r root 打的（root 系统版本已核实 `macOS 27.3 / 26C5035r`）。
- **root 里已有 launchd job**：`/System/Library/LaunchDaemons/com.apple.BlueTool.plist`（`ProgramArguments=['/usr/sbin/BlueTool','-R']`）、
  `com.apple.bluetoothd.plist`（`['/usr/sbin/bluetoothd']`, RunAtLoad）。root 无 `/usr/lib/QcaBTType0.dylib`。
- **overlay 机制**：内核字符串 `/private/var/ngpu/lib`→`/usr/lib`、`/private/var/ngpu/sbin`→`/usr/sbin`；
  `clean-boot-1255.log` 实测：`owner Data: GPU addon 30 files …`、`owner Data: addon /private/var/ngpu/lib over /usr/lib: 0`、
  `owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0`（同一内核 addon 安装路径；7035e-only 日志从 40 s 后才截到，故 7035g 那次没有这几行）。
  **t3-seam 已确认（16:14）**：`clean-boot-1255.log:458-460` 就是这套内核的 overlay 实证（30 files written + lib/sbin over 挂载成功）；
  7035e/7035g 没留下那行只是 UFS ring 从 ~40.6 s 才开始截取（overlay 在 ~40.0 s）。且 root 的 stock launchd cache（sha `9cbf4c2c…` = 我们 rootfs）
  中 `com.apple.bluetoothd` RunAtLoad=true / 无 Disabled、`com.apple.BlueTool` `['/usr/sbin/BlueTool','-R']`，无持久禁用
  → addon 写入后 `/usr/sbin/bluetoothd`、`/usr/sbin/BlueTool`、`/usr/lib/QcaBTType0.dylib` 会是 addon 版本。
  即使如此，最终 t2 的 7035h 仍把 supplicant job 直指 `/private/var/ngpu/sbin/unixnu-wpa_supplicant`（不依赖 overlay，更省事）；
  蓝牙仍走 overlay。若 BT 出现 `[bluetooth] power=1 … error=0` 但 UI 仍无蓝牙，再怀疑 Apple 原版 daemon/用户态而不是内核。
- **无需新增 addon 文件**；现有 4 个可执行文件都已在 trustcache（另外 `bin/unixnu-absentd` cdhash `0cef40d0…` 也在 tc，说明
  `/private/var/ngpu/bin` 下可执行文件按 tc 信任运行）。

## 3. 12-19 硬死机 vs 12-28 修复（证伪视角）

- 12-19 文档：`docs/BRINGUP-MACOS27-UKE-20261219.md:60,66-68`：`bt267d`，`bluetooth=1` 时无论 `bt-rails=0`/`usb=1`，
  在 `owner Data: GPU addon` 后、`[bluetooth dma]` 前（`BluetoothProbe::resources()`）5/5 硬卡。
- PR #1（2026-12-19）只修了 `stage-bluetooth-firmware.py` 的 prefix 正则等 + 记录该现象；**不是**修复。
- 12-28 06:26 `3a36fdf896`：只改 `drivers/QcaBluetooth/{include/qbt.h,include/qbt_geni.h,src/qbt_geni.c,src/qbt_geni_regs.h,src/qbt_linux.c,tests/geni.c,tests/runtime.c}`；
  加入 WCN6750 真实 115200 ROM 回复 fixture、`skip_rx_break`、`qbt_geni_set_tx_cts`、`qbt_boot_controller`。**没动** `BluetoothProbe.cpp` /
  `SmmuBypass` / `WcnPower`（这些最后一次改是 12-06/11-22）。所以严格说：**该 commit 没有直接改到 12-19 报告的挂死点**；
  12-19 卡死是否由后续 16K/SMMU/核心更新（12-28 `61b563a7` 16K SMMU slab、`500089c2` ArmSmmu4K 等）或 `bt267d` 自身的构建差异解决，源码上无法确认。
- 支持"现在可用"的证据：
  - `board.toml:839` 默认 kernel_args 含 `"bluetooth=1"`；`board.toml:344-345` 注释：`bluetooth=1` enables the worker thread at boot；
    `board.toml:833-838` 注释称 worker 等 gpu addon stage 后才上电、early boot 不受影响。
  - `README.md:32`（"Audio, Mic, Wi-Fi, AWDL & BT | ✅ Hardware-verified | … QcaBluetooth (3 Mbaud BT audio)"）与
    `README.zh-CN.md:33`（"真机实证"）；该行由 `1834a08805`（12-29 11:26 UTC）加入，晚于 12-28 修复。
  - `AGENTS.md`："**Real-hardware verified** (Run `52504140963`, `06be091`): … boots straight to macOS 27.3 desktop … Wi-Fi, Bluetooth … active"；
    Run 52504140963 = 12-29 10:47 UTC `build-uke-kernel-linux` @ `06be0917b1`，success。
  - `drivers/QcaBluetooth/README.md:10-14`（WCN7850/sheng 的 BT 已验证项：配对、重连、A2DP 等；uke 走同一 port + WCN6750 修复）。
- 反证/风险：fork `zz324-full/.github/workflows/package-clean.yml:293-300` 仍强制 `--kernel-arg bluetooth=0`（"known 5/5 hard hang"），
  这是 12-19 的旧结论，未被更新；upstream 的"已验证"没附 `[bluetooth …]` 日志；我们 clean 7035g 没有 `bluetooth=1` 的实测日志。
  **结论：可以低成本实测，但必须带可回退 base；不把它说成已证明安全。** 若想进一步降风险：先只测 `7035i-bt`（7035g 原样 + 1 个 token），
  Wi-Fi 方案落定后再用 `7035i`（7035h+BT）合并。
- t3-seam 2026-12-31 复核：clean 7035g 内核 = 12-30 `087311a`，比 12-28 BT 修复 `3a36fdf896` **领先 70 commits、落后 0**；
  compare API 显示修复之后没有 `BluetoothProbe.cpp`/`QcaBluetooth` 再改动；内核同时含 `_qbt_geni_set_tx_cts`、`[bluetooth]`、`[bluetooth proc]`、
  `/private/var/ngpu/firmware/qca` 等（与我的符号/字符串检查一致）。这加强了"修复已编译进来"；但 12-19 挂死点本身未被该 commit 改到这一点仍成立。

## 4. 离线 BT 候选（已构建 + 独立复核）

`t4-build-bt-candidates.py` / 报告 `t4_bt_candidates_report.json`；复核 `t4-verify-bt-candidates.py`：
- `candidate-7035g-bt`（base=7035g，**BT-only**）：payload `candidate-7035g-bt/payload-clean-addon-7035g-bt.img`
  sha256 `c2826db788bbab7081d4e506f096fb7158845b0b3c26b524d8dfbe9f76ee25ce`；vendor_boot sha256
  `13bc50416fc021919adc36e636ef1deedc1de1290777f5daa808f0c2f0f4fb36`。
  复核：args=1009、addon 34 项、tc 11 项、supplicant 不在 tc（本候选不装 Wi-Fi userland）、payload 各部件与 7035g 完全一致、vb 尾部（dtb/table/bootconfig/vbmeta/footer）一致。
- `candidate-7035j-wifi-bt`（base=16:10 重建后的 7035h，**Wi-Fi+BT 交叉验证**）：payload
  `candidate-7035j-wifi-bt/payload-clean-addon-7035j-wifi-bt.img` sha256 `dc4145fc77fd51584dd080897e73340bc9a2cd36c0e36010585dedf3c869404e`；
  vendor_boot sha256 `36b35bf5f4475db5f2d30962cf2fbed2081265205aad0e64dfcdc1a40f74ef20`。
  复核：args=1009、addon 37 项、tc 12 项、supplicant 在 tc、payload 各部件与 7035h 完全一致、vb 尾部一致；
  其 payload 内容与 t2 的 `candidate-7035h/…-7035i.img` 逐部件相同（仅 FAT 元数据不同）。**对外只推荐 t2 的 7035i 一个 Wi-Fi+BT 镜像**，7035j 仅作交叉证据。
- 两者 TOML 相同（sha256 `0c1e6a5dbc63c630f5bba299489afc93add880c11635bce999641c942cb16102`），仅 args 末尾追加 ` bluetooth=1`；
  TOML 文件 1459→1471 B（FAT 内 remove+rewrite 扩容，读回一致；payload 其余文件逐字节相同）。
- 刷写/回退（只动 vendor_boot_a，boot_a/root/Data 不动）：
  - 最终组合（推荐）：测 `artifacts\candidate-7035h\vendor_boot-clean-addon-7035i.img`（Wi-Fi+BT，sha `d342141c…`）；
    回退 `artifacts\candidate-7035h\vendor_boot-clean-addon-7035h.img`（只留 Wi-Fi，sha `b4e88a85…`）；再回退 `build\images-clean\vendor_boot-clean-addon-7035g.img`（7035g）。
  - 若想先单独验证 BT（不动 Wi-Fi 状态）：测 `artifacts\candidate-7035g-bt\vendor_boot-clean-addon-7035g-bt.img`（sha `13bc5041…`）；
    回退 `build\images-clean\vendor_boot-clean-addon-7035g.img`。
  - 建议顺序：先 7035h（Wi-Fi 验证）→ 7035i（Wi-Fi+BT）；若 BT 挂/无效，回刷 7035h 保留 Wi-Fi。若先测 BT 再测 Wi-Fi：7035g-bt → 7035h → 7035i。
- 完全回退到当前已知桌面：`fastboot flash vendor_boot_a D:\mipad\build\images-clean\vendor_boot-clean-addon-7035g.img` + `set_active a` + `reboot`。

## 5. 蓝牙验证判据

**读回日志（UFS ring，`log=1` 已开；7035g/候选都保留 `logs` 提取工具链）**：
- `[bluetooth dma] bypass slot=… bank=… pa=… bytes=32768` → resources/SMMU bypass 已过（若 12-19 卡死复发，这行不会出现）。
- `[bluetooth] SW_CTRL=…`、`[bluetooth] power=1 state=… error=0 baud=3000000 soc=… rom=… firmware=…` → 控制器启动+固件下载成功
  （代码实际字段是 `firmware=%s`，不是 `fw=`；`error=0` 为判据；失败会有 `error=…` 与 `[bluetooth uart] error=…` / `[bluetooth] drop …`）。
- `[bluetooth proc] bluetoothd=… starts=… BlueTool=…` → 仅当 `log-bluetooth>=2` 才打印（processWatch）；默认不加（args 1009+16=1025 超限，需先删 ≥2 B）。
- 注意：**没有 `UKE BT` 这种前缀**；内核打印串是 `[bluetooth …]`。`UKE HW … bt(...)` 还要 `uke-diag-log=1`（+15 B，超限），默认没有。不要用 `UKE BT` 检索。
  （t3-seam 另核实：Wi-Fi 的 `beacons` 计数器在 active `nw_mainline.c` 里已是死计数器；Wi-Fi 判据用 `scans>0`/`bss>0`/control connect 日志，不要等 `beacons>0`。）
- 屏幕：设置 → 蓝牙应显示"此 Mac 可被检测到"并可列出附近设备；能配对 AirPods/手机、切换音频输出；控制中心/菜单栏出现蓝牙。
- 如果只能先拿到 shell/SSH：`sysctl kern.qbt_boot kern.qbt_firmware`（`kern.qbt_boot` 控制器状态，`kern.qbt_firmware` 固件标签）；
  `sysctl kern.qbt_power_on`（读操作会触发启动并返回结果，0=成功）；`ioreg -p IODeviceTree -n bluetooth -l | grep -i local-mac-address`。
- 失败读回：仍走既有 ring 提取（`ukelog-latest.bin` → unique log），看 `[bluetooth dma]` 是否出现、`[bluetooth] power=` 的 error/baud/soc；
  若连 `uketextconsole` 都没输出且无日志 → 视为 12-19 型 early hang，直接回退 base。

## 6. Wi-Fi addon 注入：我独立验证过的部分（供 t2/t6 交叉）

- 7035g payload 的 trustcache：451,556 B，sha256 `aa7fe3dd2b4f10ac247f6a181dfb37893af1fc3182104b3a082e3160b6e94498`；
  4 segments（18568/144/87/11 entries）。addon 可执行文件都在 **segment 3**（11 entries，flags 全 `02000000`）；
  `unixnu-wpa_supplicant` cdhash `54313832c5dec7ecd33c58adaa7bfc96968abaae` **不在**旧 tc 中。
- 追加实验脚本 `t4_tc_append.py`：把该 cdhash（flags 复刻 BlueTool 的 `02 00 00 00`）按升序插入 segment 3 → 12 entries；
  重建 bundle（仅段表偏移/长度变，其它 3 段逐字节不变）→ 451,580 B，sha256 `382de5f6d0f03164a5aedceb29f02f81c390106b25548b1500d2ba3e91e977fc`；
  用 DarwinBoot `ValidTrustCaches` 同款规则校验通过（`valid_like_loader=True`）。产物 `kernel.macho.trustcache.with-supplicant`；
  t2 的 7035h 已采用并再次严格校验（`candidate-report.json` trustcache 段）。
- 7035h 的 launchd job 走 **Data `/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`**（addon `Library/` → Data `/Library`），
  ProgramArguments 改为 `/usr/sbin/unixnu-wpa_supplicant -Dsheng -ien0 -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf -q`；
  二进制放 addon `sbin/unixnu-wpa_supplicant` → `/private/var/ngpu/sbin/...`，经 `/usr/sbin` union overlay 可见（与 BlueTool/bluetoothd 同一机制）。
  **Data `/Library/LaunchDaemons` 可启动并执行**有直接先例：7035g 的 auto-login 修复 daemons（`tools/autologin-fix/` README：
  安装到 Data `/Library/LaunchDaemons` 与 `/Library/Application Support/UniXNU/AutoLogin/`，已验证进桌面）——它们不在 root 的 xpc cache 里却执行了；
  所以"补 supplicant 不必重建 root / 不必替换 `/System/Library/xpc/launchd.plist`"这个路线与已有事实自洽。
  *更新（16:12，t2-probe 采用 t3-seam 建议后）*：最终 7035h 的 job 已改为直指 `/private/var/ngpu/sbin/unixnu-wpa_supplicant`
  （不依赖 `/usr/sbin` union；addon 文件与 tc 不变；7035h payload `04047eb2…`/vb `b4e88a85…`，7035i payload `ce2bd8b2…`/vb `d342141c…`）。
  t2 另查到 7035g 的 seed 里 0 个 `org.unixnu.autologin`/`AutoLogin`/`unlock.sh`/`dismiss-installer` 字符串、4 个文件只在 addon 的 `Library/` 里
  → 7035g 进桌面这件事本身就是"addon 写 Data `/Library/LaunchDaemons` 并在 boot 时执行"的真机证据（不是仅推测）。
- root 镜像侧（WSL 核实）：`/usr/libexec/unixnu-wpa_supplicant` 不存在；`/usr/sbin/sshd` 存在但
  `/System/Library/LaunchDaemons/ssh.plist` 是 `Disabled=true`，root 镜像无 `/etc/ssh`（firmlink 到 Data），
  无 `/private/var/ngpu`、无 `*unixnu*` 文件。**SSH 不是开箱即用**：Wi-Fi/DHCP 通了以后还需要 root 侧启用 sshd
  （`launchctl load -w /System/Library/LaunchDaemons/ssh.plist` 或 addon 里放一个 RunAtLoad 的 root LaunchDaemon）并配置授权
  （authorized_keys/密码）；这可以另做一个 addon LaunchDaemon，不依赖重建 root。

## 7. 产物索引

- `candidate-7035g-bt/`：7035g + ` bluetooth=1`（BT-only 最小测试；payload + vendor_boot）
- `candidate-7035j-wifi-bt/`：7035h（16:10 版）+ ` bluetooth=1`（Wi-Fi+BT 交叉验证；与 t2 的 7035i 内容逐部件相同；只推荐 t2 的 7035i）
- `t4_bt_candidates_report.json`、`t4-build-bt-candidates.py`、`t4-verify-bt-candidates.py`
- `kernel.macho.trustcache.with-supplicant`、`t4_tc_append.py`、`t4_trustcache_append_report.json`、`t4_tc_check.py`
- `t4_addon_inspect.py`（7035g addon 逐项 hash）、`t4_bt_root_check.py`（root 26C5035r bluetoothd arm64e slice / job 核对）、
  `t4_payload_args.py`、`t4_wifi_kernel_check.py`、`t4_bt_evidence.py`
