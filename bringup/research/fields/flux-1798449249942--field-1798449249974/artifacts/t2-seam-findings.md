# t2-seam 结论：自编 boot_a 被 ABL 拒绝的真正原因 = AVB footer 缺 `com.android.build.boot.os_version` 等 prop（不是 OK_NOT_SIGNED / flags）

## 1. 根因（logfs8 直接证据）

- **AVB 未通过不是致命**：logfs8 成功启动块（6974 行 `avb_slot_verify.c:808: ERROR: recovery_a: ... OK_NOT_SIGNED`；9557 行同）同样有 `OK_NOT_SIGNED` + `vendor_boot_a: Hash of data does not match digest in descriptor`，但继续往下走并打印 `Ftr OsVer:0x38000 SPL:0x9A2` → `VB2: Authenticate complete! boot state is: orange` → 正常启动。解锁（orange）状态下 `allow_verification_error=true`，`avb_slot_verify.c:785/997/1057` 对 verification error 继续。
- **自编 boot_a 失败是 AVB 之后的 OS version 检查**：logfs8 失败块（6315–6317、10860–10862）：
  ```
  avb_slot_verify.c:808: ERROR: boot_a: Error verifying vbmeta image: OK_NOT_SIGNED
  ...
  Footer osP_version prop not found
  Boot image header OS version == 0
  Err: line:1759 LoadImageAndAuthVB2() status: Invalid Parameter
  No bootable slots found enter fastboot mode
  ```
  无 footer 时更早失败：`avb_footer.c:41 Footer magic is incorrect` → `avb_vbmeta_image.c:65 Magic is incorrect` → `invalid vbmeta header`（8887–8898）。
- **对照**：OrangeFox recovery 的 unsigned footer（algorithm NONE, props `com.android.build.boot.os_version:16`）能正常通过并被启动（当前 recovery_a = OrangeFox，运行中）。
- **stock boot.img footer 属性**（`avbtool info_image`）：`Algorithm: SHA256_RSA2048, Rollback Index: 1769904000`，Hash descriptor `boot`，Prop：`com.android.build.boot.os_version=14`、`com.android.build.boot.fingerprint=Xiaomi/uke/uke:14/UKQ1.240624.001/OS3.0.306.0.WOZCNXM:user/release-keys`、`com.android.build.boot.security_patch=2026-02-01`。原 `boot-final-avb.img` 只有 Hash descriptor、**没有任何 Prop**，rollback_index 0。

## 2. 修复命令（已验证）

```powershell
cd D:\mipad
# 1) 取 BootShim+UEFI 主体前 1,155,072 字节（boot-final-part.img / boot-DEBUG-sb1-part.img 均可）
$art = 'D:\mipad\.pi-board\fields\flux-1798449249942--field-1798449249974\artifacts'
python -c "d=open(r'build\images-final\boot-final-part.img','rb').read(1155072); open(r'$art\boot-base-1155072.bin','wb').write(d)"
# 2) add_hash_footer 带 stock 同款 prop（未签名，algorithm NONE；解锁设备允许）
python tools\avbtool.py add_hash_footer --image "$art\boot-base-1155072.bin" `
  --partition_size 100663296 --partition_name boot --algorithm NONE --rollback_index 1769904000 `
  --prop "com.android.build.boot.os_version:14" `
  --prop "com.android.build.boot.fingerprint:Xiaomi/uke/uke:14/UKQ1.240624.001/OS3.0.306.0.WOZCNXM:user/release-keys" `
  --prop "com.android.build.boot.security_patch:2026-02-01"
# 结果：artifacts\boot-props-avb.img  (sha256 5b7e3c276c8557ebd54607d0c8f9efb0bcd9a2153fbeccd99105db37f33b3c81, 100663296 B)
```
等价的一行 avbtool（对副本）：`--prop` 三项 + `--rollback_index 1769904000`；`--algorithm NONE` 不必给 key。

## 3. 上机验证（17:20，adb root from OrangeFox）

- `adb reboot bootloader` → 17:20:11 fastboot（battery-voltage 3922, soc-ok yes, slot a, boot_a 原为 stock a9423002…, vendor_boot_a 原为 stock f65084b1…）。
- `fastboot flash boot_a artifacts\boot-props-avb.img` OKAY（Sending 98304KB 2.106s, Writing 0.071s）→ `fastboot reboot` 17:20:14。
- 17:20:15 起设备从 USB 消失（FASTBOOT/ADB/PnP 均无），持续 >4 分钟未返回 fastboot。此前所有失败（OK_NOT_SIGNED 带无 prop footer、invalid vbmeta header）均在 ~6 s 内回到 fastboot 并打印 `LoadImageAndAuth failed`。
- 结论：**ABL/AVB 已接受自编 boot_a 并实际进入 BootShim+UEFI 执行**（OS version 校验通过）。脚本 `t2-flash-test.ps1` / 日志 `t2-flash-test.log` 同目录。

## 4. 当前设备分区状态（截至 17:24）

| 分区 | 内容 |
|---|---|
| boot_a | **boot-props-avb.img**（BootShim + 旧 SB0 FD `boot-final-part` + stock props footer） |
| boot_b | stock Android boot (a9423002…) |
| vendor_boot_a / _b | **stock** Android vendor_boot (f65084b1…) |
| recovery_a | OrangeFox (c6e89d…) |
| vbmeta_a/_b, vbmeta_system | stock（未动，flags=0） |
| misc | 未动 |
| userdata | 原厂 Android userdata（55%+ 电量时刷回） |

## 4b. 关键：UEFI 里 timer/超时可能永不触发（17:27 补）

- `UkeProgressDxe.c` 注释："timer events are not being delivered here"（100ms 周期 event 在 2s busy-wait 里 0 回调）；`UkeHandoffDxe.c`："Timer events are dead here"。
- 因此 UniXNU 菜单的 `timeout=10`（内置 default config，见 UEFI blob 0x7099ac: `timeout = 10`, `[ui] title = "UniXNU"`，4 项 exit/reset/shutdown/tools，无 xnu）**很可能永不超时**，设备会一直停在 UniXNU 菜单等按键 → 与“离线 >10 min 不回 fastboot”吻合，不是挂死。
- 按键映射（`UkeButtonsDxe.c`）：音量上=SCAN_UP、音量下=SCAN_DOWN、**电源键=SCAN_SUSPEND，Menu.c 当 Enter/确认**。选 "Power off" + 电源键可关机；选 "Return to firmware" 回 BDS。
- 若用户按电源键/操作后回固件 BDS 进入 ReadyToBoot，`UkeUsbLogDxe` 会开 20s USB MSD 窗口（`PcdUkeUsbLogHoldSeconds=20`，日志 `UKE-LOG: ready-to-boot hold=20`），主机可见磁盘 `UKE-LOG` 与 UFS LUN，可 dd 出完整 UEFI 日志；音量上可提前结束窗口。
- 17:30 出现的 `3B164Q009U000000 product:PME110` adb 设备**不是 uke**（另一台 OnePlus 手机），严禁刷写。

## 5. 为什么“设备离线”还不能直接等于“macOS 启动成功”

当前 vendor_boot_a 是 stock（无 `unixnu.toml` / 无 xnu payload）。UEFI 内的 UniXNU 在找不到配置时使用内置配置（blob offset 0x7099ac：`timeout = 10`, 条目 exit "Return to firmware" / reset / shutdown / tools，没有 xnu）。所以最可能屏幕显示 **UniXNU 菜单（标题 "UniXNU"，4 项：Return to firmware / Restart / Power off / Tools）**，10 s 后默认执行 `exit` 回到固件 BDS，之后可能停在 Boot Manager / 无显示但未回 fastboot。也可能是 UEFI 在旧 SB0 FD 下挂起（黑屏）。需用户看屏幕确认。
按键映射（UkeButtonsDxe.c）：音量上=SCAN_UP，音量下=SCAN_DOWN，**电源键=确认/Enter**。要关机：选 "Power off" 后按电源键；或长按电源 15–20 s。

## 6. 后续可立即执行的命令（设备回 fastboot 后）

1) **让 UniXNU 菜单配可关机 payload（安全，不碰 userdata）**：
```powershell
fastboot flash boot_a boot-props-avb.img
fastboot flash vendor_boot_a build\images-final\vendor_boot_charge.img
fastboot reboot
```
`vendor_boot_charge.img` = payload 内 `timeout=3`, `default="shutdown"`, `data-reset=0`。若看到菜单 3 s 后关机 → UEFI 正常；想进 macOS 则下一步用 `vendor_boot_final.img`（default=xnu, data-reset=1）。
2) **若旧 SB0 FD 真的挂起（黑屏 4 分钟+）**：换 t1-probe 的 SB1+DEBUG+6 patches FD（`build/uefi-diag-debug-sb1/boot-DEBUG-sb1-part.img`，需同样带 stock props 加 footer，见 `artifacts/boot-sb1-props-avb.img` 待补 footer）。
3) **恢复 Android**：`fastboot flash boot_a D:\uke-rom\rom\uke_images_OS3.0.306.0.WOZCNXM_16.0\images\boot.img`（vendor_boot 已是 stock）→ `fastboot reboot`。
4) 进入 fastboot 方法：长按电源 15–20 s 强制重启，黑屏/重启瞬间按住 **音量下**（或关机状态下音量下+电源）。

## 7. 对原始 4 个方案的回答

1. `--disable-verity --disable-verification flash vbmeta_a <flags=2>`：**不必要且风险更大**。flags=2（VERIFICATION_DISABLED）会让 avb_slot_verify 直接跳过所有 descriptor 校验并设置 `allow_verification_error` 无关的 shortcut；但自编 vbmeta flags=2 的签名/公钥仍是 stock 不认的（OK_NOT_SIGNED），且会丢失 stock vbmeta 里的 hashtree root digest 与 props，影响 dm-verity/Android。而且本次故障不在 AVB 校验，而在 footer 的 `os_version` prop。**不要做**。若真要试，应 `fastboot --disable-verity --disable-verification flash vbmeta_a` 配 `avbtool make_vbmeta_image --flag 2`（不带 chain descriptors）。
2. 从 stock vbmeta 改 flags 但签名失效：**不可行**，改动 header 会让签名/Hash 失效（OK_NOT_SIGNED 或 HASH_MISMATCH），解锁下虽可继续但 flags 生效前已报 verification error；且会破坏 stock hashtree 描述符。无需。
3. `fastboot flashing unlock_critical` / `oem`：bootloader 已 orange unlocked（`getprop ro.boot.verifiedbootstate=orange`），logfs 显示 `Supported Unlocked Clear Avb`；AVB 已在 allow_verification_error 模式。**不是阻断点**；`unlock_critical` 在小米 ABL 通常返回 unknown/不支持，无需。
4. `fastboot boot boot.img`：小米 ABL 的 `fastboot boot` 一般不支持/被禁用（需实测；且同样走 LoadImageAndAuth，不绕过 os_version）。修改 misc/BCB：无关，misc 只影响 bootloader→recovery 引导命令，不改变 AVB/OS version 校验。**不需要**。

## 8. 风险

- 自编 boot_a 用 unsigned footer（algorithm NONE），仅解锁设备可用；切回锁定/上锁前须刷回 stock boot_a。
- current vendor_boot_a 仍是 stock；若当前停在 UniXNU 菜单/固件 BDS，屏幕常亮会耗电（17:20 时 3922 mV, soc-ok yes），建议尽快按键 Power off 或长按电源。
- `boot-props-avb.img` 的 `com.android.build.boot.os_version=14` 与旧 SB0 UEFI FD 无直接耦合；若换 SB1 FD 需重新对 `boot-DEBUG-sb1-part.img` 加同款 props footer（不要直接用无 footer 的 `boot-sb1-props-avb.img`）。
