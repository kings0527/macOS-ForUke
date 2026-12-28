# 周末无人值守结果 / 周一操作说明（2026-12-26 08:57 CST）

## 当前状态（一句话）

- **构建已全绿**：最新 `images-macos-27.3-uke`（run 51867173403，artifact 17883225325）已下载并验证：boot.img **无 ramdisk**（1,155,072 B，kernel_size 1,143,549，ramdisk_size=0），payload.img 80 MiB，UEFI 已包含 6 个 Mu_Basecore 板级补丁并关闭 Secure Boot（ENABLE_SECUREBOOT=0）。
- **但首启尚未确认**：之前两次刷机（DEBUG+SB1 缺 Mu 补丁；RELEASE+SB0 也缺 Mu 补丁）都在约 5.6 秒回到 fastboot；之后补上 Mu 补丁重新构建出最终产物，但平板从 22:27Z（06:27 CST）起**从 USB 消失**（adb/fastboot/全部 USB 设备均无）。怀疑平板自动关机/休眠，没有物理按键可唤醒。
- **重要提醒（不要误以为“只差重启”）**：带 Mu 补丁的最终镜像（`boot-final-part.img` + `vendor_boot_final.img`）是在平板离线之后才构建的，**从未在实机上跑过**。所以目前只能确定到“构建全绿 + 补丁修好了已知缺陷”；“重启后就能进 macOS”是假设、不是已验证事实。平板重新上电后，auto-test 会先刷入最终镜像并重启；若仍 ~5–6 秒回 fastboot，说明 Mu 补丁假设不成立，需按下面“失败排查”继续（OrangeFox 已下载在 `D:\mipad\orangefox\`，可刷 `recovery_a` 读 logfs；也可试 `fastboot oem ramdump fat`）。
- 所以周一你看到的状态可能是：**平板黑屏/关机**（需要你按电源键），也可能是它自己已经跑起来（未验证）。请按下面步骤。

## 周一实况（12-28 09:38 CST）

- 用户长按电源键后：**屏幕显示开机 log，随即出现“没电”图标** → 平板电池已耗尽（离线 50+ 小时，且离线前刷的是 stock boot_a + OrangeFox recovery_a + 自定义 vendor_boot_a，可能一直停在 OrangeFox/充放电循环里把电耗光）。USB 上仍无枚举（空电充电时只显示电池图标）。
- **第一步：充电**。用原装充电器（或 PD 充电头 + 原装线）充 30–60 分钟到 ≥40–50% 再动；期间 `auto-watch` 看不到设备是正常的。不要靠电脑 USB 口慢充来等（功率太低）。
- 充好电后：拔掉充电器，把平板用**数据线**接回这台电脑；若没自动开机就长按电源键 10–15 秒开机。`auto-watch`（job pwsh-4bd181ce492d47a5，运行到 12-30 03:04 CST）会检测到 uke 的 fastboot/adb，自动刷最终 `boot-final-part.img` + `vendor_boot_final.img`（不碰 userdata）并重启验证；失败自动进 OrangeFox 抓 logfs。
- 注意：**首次启动 `data-reset=1` 会向 UFS 写 17 GB 的 Data 卷**，电量太低时可能中途断电，所以务必先充到 ≥40–50%。成功进桌面后再换 `vendor_boot_daily.img`（见下文第 5 条）。
- 平板离线时设备上的状态：`boot_a` = stock Android boot，`vendor_boot_a` = 自定义 payload（data-reset=1），`recovery_a` = OrangeFox；userdata 已刷好 macOS root（17.6 GiB 镜像已写入，除非被重置否则不用重刷）。

## 12-28 10:36 CST 更新：插超级快充后自动开机卡在 “powered by android”

- 分区现状（离线前留下）：`boot_a` = 原厂 Android boot，`vendor_boot_a` = macOS payload，`recovery_a` = OrangeFox → 插电自动开机时 Android 内核因 vendor_ramdisk 不是 Android 的而卡在 “powered by android”（不是 macOS），所以耗电、几乎不充电。
- 需要进 **fastboot**：电源键 + 音量下键按住约 10–15 s（或长按电源键 15 s 强制断电，再按住音量下同时插 USB/按电源）。看到 FASTBOOT 小字后连到电脑，auto-watch 会自动刷 `boot-final-part.img` + `vendor_boot_final.img` 并重启验证 macOS。
## 周一请先做

1. 看平板屏幕：如果已是 macOS 桌面（自动登录），任务完成，直接告诉我即可。
2. 如果是黑屏/无反应：**长按电源键约 10–15 秒**强制重启/开机（USB 已连着电脑）。如果进的是 Android/OrangeFox，也没关系，下一步会自动处理。
3. 保证这台 Windows 和 DSH 还在运行（后台 `auto-test` job `pwsh-288ef12883d840ee`，72 小时等待；它每 5 秒检查 adb/fastboot，一出现就会自动刷机并重启，日志 `D:\mipad\auto-test.log`）。
   - 如果 job 不在了，在 PowerShell 运行：
     `pwsh -NoProfile -ExecutionPolicy Bypass -File D:\mipad\tools\auto-test.ps1`
   - 它会：若 adb 在则 `adb reboot bootloader` → `fastboot flash boot_a D:\mipad\build\images-final\boot-final-part.img` → `fastboot flash vendor_boot_a D:\mipad\build\images-final\vendor_boot_final.img` → `fastboot set_active a` → `fastboot reboot` → 观察 150 秒。
4. 若不想自动、手动刷：
   ```powershell
   fastboot flash boot_a        D:\mipad\build\images-final\boot-final-part.img
   fastboot flash vendor_boot_a D:\mipad\build\images-final\vendor_boot_final.img
   fastboot set_active a
   fastboot reboot
   ```
   userdata 已经刷好（`userdata-root.img` 17.6 GB 在 `D:\mipad\build\userdata\`，无需重刷；只有想重置 Data 才需要）。
5. 首启（data-reset=1）需要几分钟；屏幕会有 `-v -uketextconsole` 文字，之后进入 macOS 桌面（seed 已做 skip-setup + 自动登录 `uke:uke1234`）。
   - **首启成功进入桌面后**，请把 vendor_boot 换成日常版（只把 `data-reset=1` 改成 `0`，不碰 userdata/boot）：
     ```powershell
     adb reboot bootloader      # 或在 macOS 里无法 adb 时，关机后按 电源+音量下 进 fastboot
     fastboot flash vendor_boot_a D:\mipad\build\images-final\vendor_boot_daily.img
     fastboot set_active a
     fastboot reboot
     ```
     当前 `vendor_boot_final.img` 是**首启一次性镜像**（带 `data-reset=1`），不要长期带着它重启；`vendor_boot_daily.img` 已去掉 `data-reset=1`（其余参数相同），Data 不会每次重置。

## 若刷入后仍然 ~6 秒回 fastboot（失败排查）

- 先保留现场：不要 wipe；记录 `fastboot getvar slot-retry-count:a` / `slot-unbootable:a`，日志 `D:\mipad\auto-test.log`。
- 之前已确认失败与 payload/vendor_boot 无关（stock vendor_boot 也是 6 s 回 fastboot）。
- 现在产物已包含正确 Mu 补丁（Gic-Spurious/Auth-Service/Boot-Manager/Timer/Usb-Bus/Cpu-Exception-Persist）和 PlatformPeiLibNull、SB0；若仍失败，下一步建议：
  1. 用 `D:\mipad\orangefox\orangefox-r12-uke-modded-v003.img` 刷 `recovery_a`（boot_a 只能装 96 MiB，OrangeFox 100 MiB；但 `fastboot flash recovery_a` 可以，100 MiB 分区），先刷 stock boot_a/vendor_boot_a 再 `fastboot reboot recovery` 进 OrangeFox root adb，dump `logfs` 看 stock UEFI 是否拒绝 boot_a/AVB；
  2. 尝试带 AVB footer 的 hybrid boot（`D:\mipad\build\uefi-diag\boot-RELEASE-hybrid-avb.img`）或 permissive vbmeta；
  3. 用 `fastboot oem ramdump fat`（存在此命令）抓 DRAM 里的 UEFI pram/UkePersist 日志（UKE_PERSIST_BASE=0xA7605000，crash 块 +0x400；UEFI Advanced Logger 在内存）。
- 详细时间线与证据都在 `docs/WORKLOG-2026-12-25.md`（仓库）和 `D:\mipad\PROGRESS.md`。

## 关键文件

- 最终产物：`D:\mipad\build\images-final\`（`boot-final-part.img`、`vendor_boot_final.img`、`macos-27.3-uke/` 原始 artifact 内容）。
- userdata：`D:\mipad\build\userdata\userdata-root.img`（已刷入平板，sha256 35b1c581…）。
- 原始 stock 备份/恢复：`D:\uke-dump\stock\`（boot_a.img、vendor_boot_a.img、vbmeta_a.img 等）；OrangeFox：`D:\mipad\orangefox\orangefox-r12-uke-modded-v003.img`（需刷到 recovery_a）。
- 绝对不要 `fastboot oem lock` / `flash_all_lock`。
- 代理 selector 可能在结束时恢复为 `♻️ Auto`；若需访问 GitHub 用 `127.0.0.1:7890`。

