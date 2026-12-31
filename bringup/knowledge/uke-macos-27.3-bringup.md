# 小米平板 7 (uke) macOS 27.3 刷机关键结论（2026-12-28 验证）

## 1. 自编 boot.img 必须带 AVB footer + stock props
- 解锁 orange 下 `OK_NOT_SIGNED` 非致命（ABL 继续）；无 footer → `Footer magic is incorrect` / `invalid vbmeta header` → `No bootable slots found enter fastboot mode`。
- 有 unsigned footer 但缺 props → `Footer osP_version prop not found` + `Boot image header OS version == 0` → `LoadImageAndAuthVB2() status: Invalid Parameter` → fastboot（约 6 s 回落）。日志证据在 logfs 分区（OrangeFox root adb: `dd if=/dev/block/by-name/logfs bs=1M`）。
- 修复命令（Windows 需先把 avbtool.py 的 `/dev/urandom` 改为 `os.urandom`）：
  `avbtool add_hash_footer --image <真实boot大小主体> --partition_size 100663296 --partition_name boot --algorithm NONE --rollback_index 1769904000 --prop "com.android.build.boot.os_version:14" --prop "com.android.build.boot.fingerprint:Xiaomi/uke/uke:14/UKQ1.240624.001/OS3.0.306.0.WOZCNXM:user/release-keys" --prop "com.android.build.boot.security_patch:2026-02-01"`
- 输入必须先裁到真实 boot 大小（= 4096 + align(kernel_size, 4096)，如 1,155,072 B 或 SB1 的 1,552,384 B），否则超分区上限。产物：`boot-props-avb.img`（sha256 5b7e3c27…）。刷后设备不再 6 s 回 fastboot。
- 不需要 `--disable-verification`/flags=2 vbmeta、不需要 unlock_critical（已 orange）。

## 2. 自编 UEFI（PR7 + 6 Mu 补丁）能运行，但定时器死
- 实测（QR 日志）：UkeProgress/UkeButtons/UkeHandoff/UkeUsbLog/UniXNU/DarwinBoot 全加载；`UKE-BEAT timer probe: 0 callbacks in 2 s` → 计时事件不触发，UniXNU 菜单 `timeout` 永不结束。
- 解决：把 payload 的 `unixnu.toml` 改为 `timeout = 0`（Menu.c 中 RemainingMs==0 直接返回 default）`default = "xnu"`，生成 `vendor_boot_auto.img`（等长字节替换：`timeout = 3`→`timeout = 0`，用 pyfatfs 读回校验）。需要改其它字段时用 `D:\mipad\tools\make_vendor_boot.py stock vendor_boot_a.img payload out` 重打包。

## 3. 平板自身按键与退出
- UkeButtonsDxe: 音量上=SCAN_UP、音量下=SCAN_DOWN、电源=SCAN_SUSPEND。UniXNU 菜单把 SCAN_SUSPEND 当 Enter；但 AdvancedLogDxe（Tools→Advanced Logger 二维码页）只在 UnicodeChar CR/LF 或 SCAN_ESC 退出 → 平板三键退不出 QR 页，只能长按电源 15–20 s 强制关机；关机后按住音量下插 USB 进 fastboot。

## 4. 面板 QR（Advanced Logger）日志解码
- OneSend 帧 752 B：`OS` magic(2)+ver(1)+flags(1)+session u32+seq u32+blockCount u32+blockLen u16+rsv u16+payloadLen u32+payloadChecksum u32（28 B 头）+720 B payload+4 B CRC32（crc32(header+payload)，小端）。`seq = block + block/4`。
- 整包是 LMS1 信封：`LMS1`+u32 版本+u16 nameLen+u16 mimeLen+u32 logLen+u32 crc+u32 logLen+u32 crc+name+mime+"text/plain"+日志文本。
- pyzbar 拿到的 bytes 常被 encoder UTF-8 编码成 2 字节 → 需 `data.decode('utf-8').encode('latin-1')` 还原；相机录屏 2160×3840 需多尺度（0.35/0.5/0.75/1.0）扫描，每 2 帧一次。脚本：`D:\mipad\qrlog\decode_multiscale.py`、`assemble_log.py`。

## 5. 分区/工具现状（18:10 CST 12-28）
- `boot_a` 现为 `boot-props-avb.img`（或之后 flash-macos-autoboot 写入的版本）；vendor_boot_a 需刷 `vendor_boot_auto.img`；userdata 原厂（待刷 `D:\mipad\build\userdata\userdata-root.img` 17.6 GB）。
- `adb devices` 中的 `3B164Q009U000000 product:PME110` 是 OPPO 手机，勿刷。平板串号 `717d9bc1`。
- `fastboot oem poweroff` 返回 OKAY 但无效；`oem help` unknown command。`fastboot flashing` 类命令不要用于 lock。

---

来源: flux-1798449249942#2; D:\mipad\MONDAY-HANDOFF.md; D:\mipad\qrlog\partial_raw_text.txt; docs/WORKLOG-2026-12-25.md
