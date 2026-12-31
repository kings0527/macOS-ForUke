# t1-probe 结论：ABL/AVB 已接受带 stock props footer 的自编 boot_a；四个候选方案的判决与可执行命令

## 0. 直接结论（截至 17:29 CST）

- **真正的阻断点不是 OK_NOT_SIGNED，而是 boot AVB footer 缺 `com.android.build.boot.os_version` 等属性。**
  - `avb_slot_verify.c`（LineageOS 21 镜像源码 + `logs/avb_slot_verify_main.c`，日志行号 808/819 对应 `avb_error(full_partition_name, ": Error verifying vbmeta image: ", ...)`）：解锁（orange）时 `allow_verification_error=true`，`OK_NOT_SIGNED / HASH_MISMATCH / SIGNATURE_MISMATCH` 都是**可继续**的 `ERROR_VERIFICATION`；只有 `INVALID_VBMETA_HEADER`（无 footer）等 `INVALID_METADATA` 才致命。
  - 失败块 logfs8:6315-6318 / 10860-10863：`OK_NOT_SIGNED` 后 ABL 仍走到 footer 解析，报 `Footer osP_version prop not found` + `Boot image header OS version == 0` → `LoadImageAndAuthVB2() status: Invalid Parameter` → `No bootable slots found`。stock 成功块 logfs8:6984 打印 `Ftr OsVer:0x38000 SPL:0x9A2`（0x38000 = 14<<14，来自 footer `os_version=14`）。
- **t2-seam 已实机验证**：对 BootShim+UEFI 主体（1,155,072 B）`avbtool add_hash_footer --algorithm NONE --rollback_index 1769904000 --prop com.android.build.boot.os_version:14 --prop ...fingerprint... --prop ...security_patch...` 后刷 `boot_a`，17:20:15 起设备持续离线 > 8 分钟（所有旧失败均 ~6 s 回 fastboot）→ ABL 接受并进入 BootShim+UEFI。**从 PC 侧无法确认屏幕是否显示 UniXNU 菜单**（vendor_boot_a 当时仍是 stock，无 unixnu.toml；UEFI 会用内置菜单 timeout=10 default=exit，之后可能停在 BDS/黑屏）。
- **t1 正交产物**（备用，未刷）：`boot-sb1-aligned-props-avb.img`（sha256 `5856b7ff…1120`，100,663,296 B）＝ 16:45 新构建的 **DEBUG+SB=1+6 Mu 补丁** FD `bc1863da`（`build/uefi-diag-debug-sb1/boot-DEBUG-sb1-part.img` 前 1,552,384 B 原样）+ 同款 3 个 prop footer（algorithm NONE, rollback 1769904000），已程序化校验 digest 与 footer 一致。此前所有上机测试用的都是旧 **SB0** FD `8afc69f2`。t2 的 `boot-props-avb.img` 也是旧 SB0 FD；若当前画面黑屏/无菜单，下一发应换 SB1 产物 + `vendor_boot_charge.img`。

## 1. 设备状态与警告（17:29）

- 平板自 17:20:15 起不在 USB（无 fastboot/uke adb/PnP）。`adb devices` 里唯一的 `3B164Q009U000000 unauthorized` 的 PnP 是 `PME110`（VID_22D9&PID_2769），**不是平板**；脚本务必用 `-s 717d9bc1` 或校验 `ro.product.device=uke`，避免误操作。
- 现场分区：`boot_a`=t2 的 `boot-props-avb.img`（旧 SB0 + props footer）；`boot_b`=stock；`vendor_boot_a/_b`=stock；`recovery_a`=OrangeFox；`vbmeta_*`=stock flags=0（未动）；`misc`/`userdata` 未动（原厂 Android userdata）。
- 切勿运行旧 `tools/auto-watch.ps1` / `macos-flash.ps1`：它们仍会刷**无 footer** 的 `boot-final-part.img`（必失败）并刷 `vendor_boot_final.img`（data-reset=1）。当前没有这些脚本在跑。
- 不要 `fastboot oem lock` / `flash_all_lock`。

## 2. 对原始四个方案的判决与命令

### 1) `fastboot --disable-verity --disable-verification flash vbmeta_a <自建 flags=2 vbmeta>` —— 不必要、风险更大，**不推荐**

- 机制（AOSP `fastboot.cpp` 1141-1165 / 1275-1290）：fastboot 30.0.5 的这两个开关**不是**给设备发命令，而是在本地把待刷 vbmeta 镜像 header 的 flags（大端 4 字节 @120..123）逐位 OR：`--disable-verity`→0x01，`--disable-verification`→0x02（在字节 123 上 OR），再整体 flash。它要求你提供一个 vbmeta 镜像。
- libavb 行为（`avb_slot_verify.c` 946-960、1557-1576）：顶层 vbmeta flags 含 0x02（VERIFICATION_DISABLED）时**跳过全部 descriptor**（不再校验 boot/recovery/vendor_boot/dtbo/init_boot，也不加载链式 vbmeta），直接加载 requested partitions 并设 `cmdline=""`。
- 为何不必要：`OK_NOT_SIGNED` 在解锁下本就非致命；真正的失败在 ABL 的 footer/OS-version 检查，改 vbmeta flags 管不到（boot 无 footer 时仍可能被 ABL 判 `invalid vbmeta header` 或 os_version 缺失）。且会丢掉 stock vbmeta 里的 dtbo/init_boot/system/vendor 等 hashtree root digest 与 chain 公钥，影响 Android dm-verity/OTA；自建 flags=2 vbmeta 无签名，一旦回锁/其它校验路径会失败。
- 如果仍想实验（仅解锁态，风险自担；不要拿它当首选）：
  ```powershell
  # 用 stock vbmeta_a 副本原地 OR flags=2（等价于 fastboot --disable-verification flash）
  fastboot --disable-verity --disable-verification flash vbmeta_a D:\uke-dump\stock\vbmeta_a.img
  # 或纯自建（无 chain、无 hashtree，仅测试"跳过校验"）：
  python tools\avbtool.py make_vbmeta_image --flags 2 --algorithm NONE --output vbmeta_none.img
  fastboot flash vbmeta_a vbmeta_none.img
  ```
  风险：可能让 Android 无法通过 dm-verity / 丢 root digest；恢复只需 `fastboot flash vbmeta_a D:\uke-dump\stock\vbmeta_a.img`（stock 文件在 `D:\uke-dump\stock\`，当前设备上的 `vbmeta_a` 与 ROM `images\vbmeta.img` 逐字节相同：sha256 `b188174887a5b80c…`）。**注意：flags=2 不能解决本次 boot 失败，不要刷。**

### 2) 从 stock vbmeta_a 改 flags（签名失效）—— 不可行/无收益，不要做

- 改 header flags 会破坏 RSA 签名 → `OK_NOT_SIGNED`（解锁下仍继续，所以 flags 实际会生效）；但它同样只跳过校验，不修复 boot footer 的 os_version 缺失，且丢 dtbo/init_boot/system/vendor 的 hashtree/chain 校验。
- 若真要设置，直接用 fastboot 的 `--disable-verification`（见上）即可，无需手工改；手工改完需要重算/重签而你无小米私钥。
- 恢复：`fastboot flash vbmeta_a D:\uke-dump\stock\vbmeta_a.img`。

### 3) `fastboot flashing unlock_critical` / `oem` 命令 —— 不是阻断点，不需要

- 设备已解锁：`ro.boot.verifiedbootstate=orange`、`ro.boot.vbmeta.device_state=unlocked`、logfs `Supported Unlocked Clear Avb`、`VB2: boot state: orange(1)`；AVB 已在 `allow_verification_error=true` 模式。
- 小米 ABL 通常不支持 `flashing unlock_critical`（会返回 unknown/FAILED），且它针对 critical 分区（bootloader 等），不改变 AVB 校验/OS-version 检查。不要碰 `flashing lock`。
- 若想确认解锁能力可读：`fastboot flashing get_unlock_ability`（只读）；`fastboot oem device-info`（只读，logfs 里有 `Handling Cmd: oem device-info` 记录，无副作用）。

### 4) 其它

- **`fastboot boot boot.img`**：没有实测记录（全部 logfs 无 `Handling Cmd: boot`）。小米 ABL 历来禁用/移除该命令（返回 unknown command）；即便可用，也走 `LoadImageAndAuthVB2`，同样受 footer os_version 检查，**不能绕过**。可试一次（只读，不写分区）：`fastboot boot artifacts\boot-props-avb.img`，失败无害。
- **改 misc/BCB**：无关。misc 只决定 bootloader 的引导模式（recovery/fastboot/正常），不改变 AVB 与 os_version 校验；刷错 misc 反而可能进 recovery。**不要动。**
- **正确做法（t2 已验证）**：给 boot 主体加 stock 同款 props 的 AVB footer。见下节。

## 3. 已验证/可立即执行的命令

```powershell
cd D:\mipad
$art = 'D:\mipad\.pi-board\fields\flux-1798449249942--field-1798449249974\artifacts'

# A. 旧 SB0 版（t2 17:20 已刷入 boot_a 并验证 ABL 接受；产物 boot-props-avb.img）
# B. 新 SB1+DEBUG+6补丁版（t1 备用产物，FD=bc1863da，digest 已校验）：
#    $art\boot-sb1-aligned-props-avb.img   sha256 5856b7ffba6608371d63d4081af892b337901fe1763e290fdf5803df50011120

# 1) 进 fastboot：长按电源 15–20 s 强制重启，黑屏/重启瞬间按住音量下；或关机下音量下+插 PC
fastboot devices

# 2) 刷自编 boot（已带 stock props footer）+ 能自动关机的 UniXNU payload（不碰 userdata）
fastboot flash boot_a "$art\boot-sb1-aligned-props-avb.img"          # 或先试 t2 的 boot-props-avb.img
fastboot flash vendor_boot_a D:\mipad\build\images-final\vendor_boot_charge.img   # timeout=3, default=shutdown, data-reset=0
fastboot set_active a
fastboot reboot

# 3) 观察：若屏幕出现 UniXNU 菜单 3 s 后自动关机 → UEFI 正常；若黑屏无反应，试长按电源/音量键。
#    要正式首启 macOS（会重置 Data！）才用 vendor_boot_final.img（default=xnu, data-reset=1）
# 4) 一键恢复 Android（vendor_boot 已是 stock）：
fastboot flash boot_a D:\uke-rom\rom\uke_images_OS3.0.306.0.WOZCNXM_16.0\images\boot.img
fastboot reboot
```

重新生成同款镜像（要点：输入必须先裁到真实 boot 大小，不能直接对 96 MiB 填充文件加 footer）：

```powershell
# 取 boot 主体（SB1: 1,552,384 B；旧 SB0 final: 1,155,072 B）
python -c "d=open(r'D:\mipad\build\uefi-diag-debug-sb1\boot-DEBUG-sb1-part.img','rb').read(1552384); open(r'D:\mipad\boot-sb1-body.bin','wb').write(d)"
python tools\avbtool.py add_hash_footer --image D:\mipad\boot-sb1-body.bin `
  --partition_size 100663296 --partition_name boot --algorithm NONE --rollback_index 1769904000 `
  --prop "com.android.build.boot.os_version:14" `
  --prop "com.android.build.boot.fingerprint:Xiaomi/uke/uke:14/UKQ1.240624.001/OS3.0.306.0.WOZCNXM:user/release-keys" `
  --prop "com.android.build.boot.security_patch:2026-02-01"
python tools\avbtool.py verify_image --image D:\mipad\boot-sb1-body.bin   # 仅对带原始签名的镜像有效；NONE 用 info_image + 手算 sha256(salt||body)
```

判据（回 fastboot 后 `fastboot getvar slot-retry-count:a / slot-unbootable:a / slot-successful:a` 或 OrangeFox 里 dd logfs 解码）：成功块应有 `Ftr OsVer:0x38000 SPL:0x9A2` → `VB2: Authenticate complete! boot state is: orange`；失败块仍报 `Footer osP_version prop not found` → `LoadImageAndAuthVB2 Invalid Parameter`。

## 4. 风险

- unsigned footer（algorithm NONE）+ 锁定状态不可启动；回锁前必须刷回 stock `boot_a`。当前为 orange unlocked。
- 若设备其实停在 UniXNU 菜单/BDS/黑屏，屏幕常亮会耗电（17:20 时 3922 mV, soc-ok yes）；尽快让用户看屏幕确认，必要时长按电源 15–20 s 关机充电。
- 旧 `auto-watch.ps1`/`macos-flash.ps1` 会覆盖本方案的 boot_a（无 footer）→ 不要直接运行，先改为使用带 props footer 的 boot。
- vendor_boot_final 的 `data-reset=1` 会写 17 GB Data；电量充足再刷。

## 5. 证据索引

- `avb_slot_verify.c`（本目录，LineageOS 21 libavb）：777-803、946-960、1385-1650（allow_verification_error / VERIFICATION_DISABLED 逻辑）。
- `logs/avb_slot_verify_main.c`（设备厂商匹配版本）：~808 对应 `OK_NOT_SIGNED` 分支、~501 对应 hash mismatch。
- `logs/logfs8_text.txt`：失败 6315-6318、10860-10863；成功 6984-6990、9567-9572；无 footer 失败 8887-8898。
- `artifacts/t2-flash-test.log` + `t2-seam-findings.md`：17:20:11–17:20:15 实机刷入与离线。
- `build/uefi-diag-debug-sb1/` 与 `fd_check_sb1.bin.blob`：新 SB1 FD `bc1863dab0f430a1` 含 `Project Silicium Root Platform Key`(40)、`DxeImageVerificationLib`(50)；旧 FD `8afc69f2` 二者计数为 0。
