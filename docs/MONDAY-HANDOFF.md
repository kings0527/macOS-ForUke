# 最新状态（20:47 UTC / 04:47 CST 12-29）

- **19:46:48 已刷好 macOS 首启组合并重启**：`boot_a = boot-props-avb.img`（已验证的 UEFI+AVB props）、`vendor_boot_a = vendor_boot_auto.img`（payload timeout=0, default=xnu, data-reset=1）、`userdata = userdata-root.img`（17.6 GB，19:01 已刷 57/57 OKAY）。
- 设备自 19:46:49 起 **away 满 60 分钟**（无 fastboot/adb/USB 枚举），期间没有人为打扰。比 19:01 第一次尝试（706 s 后被用户手动重启）长得多——**可能 macOS 正在首启（慢），也可能 xnu 挂了**，需看屏幕确认。
- 用户回来先看屏幕：若是 macOS 桌面/登录界面 → 成功；若黑屏/卡死 → 长按电源 15–20 s 再进 fastboot 告知；届时按下面步骤抓 `last panic`（UniXNU 菜单 Info 行）和 Tools→Advanced Logger 二维码（OPPO 录屏，我解码）。
- 注意：`adb devices` 里的 `3B164Q009U000000` 是 OPPO 手机（PME110），不是平板。
- 19:01 第一次尝试的 706 s：19:01:43 reboot → 19:13:29 fastboot（用户手动重启）。期间 19:04 用户按过电源键（当时以为菜单/卡屏）。
# 小米平板 7（uke）macOS 27.3 刷机 — 当前状态与操作（2026-12-28 18:10 CST 更新）

## 一句话

- **构建全绿**（run 51867173403）；**UEFI 卡点已查明并修复**：自编 boot 必须带 AVB footer 且 footer 里要有 `com.android.build.boot.os_version` 等 3 个 stock 属性。补好 footer 的 `boot-props-avb.img` 已实机证明能让 UEFI 真正跑起来（17:20 刷入后设备不再 6 秒回 fastboot；用户录屏的 UniXNU 二维码日志解出 48/57 块，Uke*/UniXNU/DarwinBoot 全部加载）。
- **UEFI 的定时器是坏的**（日志 `UKE-BEAT timer probe: 0 callbacks in 2 s`）→ UniXNU 菜单的 timeout 永远不会触发，会一直停在菜单/二维码页等按键；而平板只有 3 个键（音量上/下/电源），电源键=SCAN_SUSPEND，二维码页只在 Enter/ESC 退出 → **只能用长按电源 15–20 秒强制关机**。
- 已做 **免按键自动启动的 payload**：`vendor_boot_auto.img`（`unixnu.toml`: `timeout = 0`, `default = "xnu"`, `data-reset=1`），进菜单立即启动 macOS，不需按键。
- 后台 `flash-macos-autoboot.ps1`（job pwsh-8627b0f29b304068）正等 fastboot，一出现且电量合格（`battery-soc-ok: yes` 且 ≥3700 mV）就自动：刷 `userdata-root.img`（17.6 GB）→ `boot_a = boot-props-avb.img` → `vendor_boot_a = vendor_boot_auto.img` → 重启进 macOS。日志 `D:\mipad\flash-macos-auto.log`。

## 现在请做（一步）

1. 长按平板电源键 **15–20 秒**强制关机（它现在停在 UniXNU 的 Advanced Logger 二维码页，按键退不出去）。
2. 关机后，**按住音量下键不放**，把数据线插到这台电脑 → 屏幕出现 **FASTBOOT** 小字松手。
3. 之后不用管：脚本会自动刷（约 7 分钟），然后自动重启进 macOS 首启（`data-reset=1` 初始化 Data，耐心等几分钟）。
   - 如果脚本已经过期（45 分钟窗口），手动重跑：
     `pwsh -NoProfile -ExecutionPolicy Bypass -File D:\mipad\tools\flash-macos-autoboot.ps1`
   - 电量不够时脚本会等（不会硬刷）；如它提示电量低，就用小米原装充电器充到 60%+ 后重进 fastboot。

## 关键文件（本机 D:\mipad）

| 文件 | 说明 |
|---|---|
| `.pi-board\fields\flux-1798449249942--field-1798449249974\artifacts\boot-props-avb.img` | **可用 boot_a**：BootShim + RELEASE SB0 + 6 Mu 补丁 UEFI FD（`8afc69f2`）+ stock 3 props AVB footer（sha256 `5b7e3c27…`） |
| `build\images-final\vendor_boot_auto.img` | payload `timeout=0 default=xnu data-reset=1`（首次进 macOS 用） |
| `build\images-final\vendor_boot_final.img` | payload `timeout=3 default=xnu data-reset=1`（需按键，不建议） |
| `build\images-final\vendor_boot_charge.img` | payload `timeout=3 default=shutdown data-reset=0`（充电安全测试用） |
| `build\images-final\vendor_boot_daily.img` | payload `data-reset=0`（macOS 跑起来之后的日常版） |
| `build\userdata\userdata-root.img` | 17.6 GB SHNGROOT v2 macOS root/Data 镜像（sha256 `35b1c581…`） |
| `qrlog\partial_raw_text.txt` | 从 OPPO 录屏二维码解出的 UEFI 日志（48/57 块，35 KB） |
| `tools\flash-macos-autoboot.ps1` | 自动刷 macOS 脚本（带电量门限） |
| `tools\avbtool.py` | 已修 `/dev/urandom` → `os.urandom`（Windows 可用） |
| `D:\uke-rom\rom\uke_images_OS3.0.306.0.WOZCNXM_16.0\images\boot.img` / `vendor_boot.img` | 原厂 Android（回滚 Android 用；userdata 也已是原厂） |

## 复现 boot-props-avb.img（如文件丢失）

```powershell
# 1) 取 boot-final-part.img 前 1,155,072 字节（真实 boot 大小：4096 + align(1,143,549)）
python -c "d=open(r'D:\mipad\build\images-final\boot-final-part.img','rb').read(1155072); open(r'D:\mipad\build\images-final\boot-base-1155072.bin','wb').write(d)"
# 2) 加未签名 AVB footer + 3 个 stock prop
python D:\mipad\tools\avbtool.py add_hash_footer --image D:\mipad\build\images-final\boot-base-1155072.bin `
  --partition_size 100663296 --partition_name boot --algorithm NONE --rollback_index 1769904000 `
  --prop "com.android.build.boot.os_version:14" `
  --prop "com.android.build.boot.fingerprint:Xiaomi/uke/uke:14/UKQ1.240624.001/OS3.0.306.0.WOZCNXM:user/release-keys" `
  --prop "com.android.build.boot.security_patch:2026-02-01"
```
（`avbtool.py` 在 `D:\mipad\tools\`，已把 `open('/dev/urandom')` 改成 `os.urandom`，否则 Windows 上失败；输出文件即输入文件原地加 footer，注意先备份。）

## 为什么之前一直失败（根因链，已验证）

1. **缺 AVB footer** → ABL 报 `avb_footer.c:41 Footer magic is incorrect` / `invalid vbmeta header` → 6 秒回 fastboot。
2. **有 footer 但没 props** → 解锁 orange 下 `OK_NOT_SIGNED` 不致命，但接着报 `Footer osP_version prop not found` + `Boot image header OS version == 0` → `LoadImageAndAuthVB2() status: Invalid Parameter` → `No bootable slots found` → fastboot。
3. **补上 3 个 props + rollback_index 1769904000** → ABL 放行，BootShim+UEFI 执行（实机证实）。
4. UEFI 起来后，**旧 SB0 FD（无 SB1 DEBUG）** 与 **timer 失效** 导致菜单永不超时；用 `timeout=0` 的 payload 绕过。

## 其它已验证事实

- `adb devices` 里的 `3B164Q009U000000 product:PME110` 是 **OPPO/一加手机**，不是平板；脚本只认 `717d9bc1`。
- 平板串口/USB adb 在 UniXNU 阶段没有；唯一日志通道是面板二维码（Tools → Advanced Logger）或 UEFI 的 `UKE-LOG` USB MSD 窗口（20 秒）。
- 二维码 OneSend 帧格式（`AdvancedLogDxe.c`）：帧 752 B = 28 B 头（`OS` magic, ver, flags, session u32, seq u32, blockCount u32, blockLen u16, rsv u16, payloadLen u32, payloadChecksum u32）+ 720 B payload + 4 B CRC32（前缀 CRC，小端）。seq 与 block 的关系 `seq = block + block/4`。解码脚本：`D:\mipad\qrlog\decode_multiscale.py`（pyzbar 多尺度 0.35/0.5/0.75/1.0）→ 块存 `qrlog\blocks\NNN.bin` → `assemble_log.py` 拼文本。
- 不要把 `boot-final-part.img`（无 footer）直接刷 `boot_a`；不要 `oem lock`；用户 data 里没有任何 macOS 数据（从未启动过）。

