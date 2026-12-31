# t3-seam (Seam Walker) — Wi-Fi/蓝牙用户态证据与最小修复路径

日期：2026-12-31（CST）· 领域：uke-wifi-bt-userland--field-1798703717300
基线：7035g（clean 12-30 内核 087311a + r16 UEFI + 34-file addon + 87 GiB auto-login seed，桌面可用）
范围：只读调查 + 离线验证；**未刷机、未修改任何 7035g 基线文件**。所有新产物只写在本 field `artifacts/`。

---

## 0. 结论（给 lead 的一页版）

1. **Wi-Fi 扫不到 = 缺 supplicant 用户态，已从内核代码路径闭环证明，不是驱动/固件故障。**
   - 内核 `org.unixnu.wifi.control` kctl 在 40.828 s 已注册（`UKE WIFI AHB: control endpoint 0`），但 7035e 全日志 **没有任何** `UKE WIFI AHB: control connect entry` / `UKE WIFI CTL:` 行 → 从来没有 root 客户端 attach 过 `owner`。
   - `nw_cfg80211_event_send()`（`nw_cfg80211_control.c:28-34`）在 `owner==0` 时直接返回 `NW_CONTROL_NOT_READY`，`owner` 只在 `controlConnect()`（`WifiAth11k.cpp:469-485`）→ `nw_wifi_control_attach()` 时设置。
   - `nw_wifi_scan_frequencies()`（`nw_mainline.c:382-410`）只把请求排进 `ui.operation=SCAN_REQUEST`；worker 里的 `nw_mainline_run()`（`nw_mainline.c:699-741`）发不出 `NW_CONTROL_SCAN_REQUEST` 事件 → 扫描从未进入 cfg80211/ath12k 固件。
   - `nw_wifi_stats.scans++` 只在 `event(NW_CONTROL_SCAN_DONE)`（`nw_mainline.c:245-253`）发生 → logs 的 `scans=0 frames=0 beacons=0 bss=0` 是必然结果。`scan queued ... state 1 freqs 3`（`WifiNet.cpp:613`，64.149 s）只说明内核侧把请求收进了队列，不代表任何一次固件扫描发生。
   - 因此**不需要换内核、不需要重建 root、不需要刷 userdata/boot_a**。

2. **最小修复 = 在 7035g 的 addon 里多带 3 个文件 + trustcache 加 1 个 CDHash**（不重建 root，不改 launchd cache，不碰数据种子）：
   - `sbin/unixnu-wpa_supplicant`（792,960 B，artifact `wifi-userland` run 46415350456 / artifact 15376153898，macOS27 目标，CDHash `54313832c5dec7ecd33c58adaa7bfc96968abaae`）→ 实际落盘 `/private/var/ngpu/sbin/unixnu-wpa_supplicant`
   - `etc/wifi/wpa_supplicant.conf`（`ap_scan=1`）→ `/private/var/ngpu/etc/wifi/wpa_supplicant.conf`
   - `Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` → Data `/Library/LaunchDaemons/...`，`ProgramArguments[0]` 改为**直接路径** `/private/var/ngpu/sbin/unixnu-wpa_supplicant`（其余 `-Dsheng -ien0 -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf -q`、`UserName root`、`RunAtLoad`、`KeepAlive`、`ThrottleInterval 3` 保持）
   - trustcache：现有 seg3（offset 451268，11 条，全 flag 2，严格升序，正好是 10 个 addon 可执行 + V2 cfa6…）按升序插入 `54313832…` → 12 条 / 段长 312；文件 451556→451580 B；4 段 offset 表不变；结构校验通过（等价于 t4 产出的 `kernel.macho.trustcache.with-supplicant`，sha256 `382de5f6…`）。
   - 已有 **已验证候选**：`artifacts/candidate-7035h/`（Wi-Fi only，args 不变 997 B）与 `…/payload-clean-addon-7035i.img`（= 7035h + ` bluetooth=1`，args 1009 B）。最终 hashes 见 §4。**先刷 7035h，桌面/Wi-Fi 验证后再刷 7035i。**

3. **验证判据必须修正：`beacons=` 在成功时也永远是 0。** 活跃路径 `nw_mainline.c` 从不自增 `nw_wifi_stats.beacons`（只有已退役的 `nw_sta.c:496` 会）。用：`control connect entry` / `UKE WIFI CTL` → `scans>0` → `bss>0` → `wifi-net: scan result N: …` → UI 列表 → `frames>0`/DHCP。`UKE WIFI DIAG: open error 2` 也会一直存在（它读 `/var/log/unixnu-wifi-diag.txt`，两个预编译 supplicant 都不写这个文件），不是失败指标。

4. **蓝牙 = 只差 ` bluetooth=1`（12 B → 1009 B ≤ 1023），12-30 内核已含 12-28 的 WCN6750/GENI 修复，BT 用户态文件与 `/usr/sbin`、`/usr/lib` overlay 已在 7035g 就绪（`clean-boot-1255.log:458-460` 实测 overlay status 0）。** 但 12-30 内核/root 上**从未实测过 bluetooth=1**，12-19 的硬死机记录只能靠"修复已入内核"与"独立一轮、可回退"来控制风险。建议 7035h 成功后单独刷 7035i；若卡死，回刷 7035h（只换 vendor_boot，不丢 Wi-Fi 成果）。

5. **不需要 root 重建 / 不需要重建 launchd cache。** 官方 `build-wifi-userland` 的 cache 补丁（`/System/Library/xpc/launchd.plist` + `.sig`，`ea563933…`）确实与我们的 root 镜像同源（stock sha256 `9cbf4c2c…` 一致），但那是给"root 镜像内含 `/usr/libexec/unixnu-wpa_supplicant` + `/System/Library/LaunchDaemons/...`"的官方路线用的；我们的 addon + Data `/Library/LaunchDaemons` 路线完全绕开它。`/Library/LaunchDaemons` 的 addon 作业在 7035g 已由 auto-login 修复 daemons 证明能执行（lead/t4 证据）；本报告只补充参数/权限/日志判据。

6. **SSH**：root 镜像有 `/usr/sbin/sshd`、`/usr/libexec/sshd-{auth,session,keygen-wrapper}`，launchd cache 有 `com.openssh.sshd` 但 `Disabled: true`、`Program=/usr/libexec/sshd-keygen-wrapper`（inetd socket `ssh`）；rootfs 无 `/etc/ssh`（`/etc -> private/etc`，`/private` 在 rootfs 为空、走 Data firmlink）。属于独立加分项，不是 Wi-Fi 修复的必要条件，见 §7。

---

## 1. 内核扫描路径：为什么 `scans=0` 只能是"没人 attach control owner"

### 1.1 代码链路（本地 12-30 源，与 payload 中内核字符串一致）

| 环节 | 位置 | 行为 |
|---|---|---|
| 注册 kctl | `package/WifiAth11k.cpp:621-632`（`uke_wifi_ath11k_start` 在 `:768` 无条件 `controlStart()`） | `ctl_register("org.unixnu.wifi.control", CTL_FLAG_PRIVILEGED|CTL_FLAG_REG_EXTENDED)`；`ctl_sendsize=256K`, `ctl_recvsize=512K`；transport 绑定到 `nw_wifi_control_transport_set` |
| 客户端 attach 才设 owner | `WifiAth11k.cpp:469-485` `controlConnect()` → `nw_wifi_control_attach(&owner->session)` | 打印 `UKE WIFI AHB: control connect entry unit %u` → `control connect unit %u session %llu`；日志里从未出现 → 没有任何客户端连过 |
| 事件发布必须 owner | `drivers/Ath12kWifi/src/nw_cfg80211_control.c:28-34` | `if (view.header.session != owner …) return NW_CONTROL_STALE; return owner ? nw_wifi_control_publish(...) : NW_CONTROL_NOT_READY;` |
| 扫描队列入口 | `drivers/Ath12kWifi/src/nw_mainline.c:382-410` `nw_wifi_scan_frequencies()` | 只设置 `ui.operation=NW_CONTROL_SCAN_REQUEST`、`scan_waiting=true`、`scan_deadline=now+12000`，返回 0（所以 `WifiNet` 打印 `scan queued` 并置 `gScanning=1`） |
| worker 发事件 | `nw_mainline.c:684-741` `nw_mainline_run()` | `pending.operation==SCAN_REQUEST` → 组 `NW_CONTROL_SCAN_REQUEST` 事件 → `nw_cfg80211_event_send(&b)`（owner==0 → NOT_READY）→ `clear_ui=false`（因为 result 非 0）→ `ui` 留在原地反复重试；12 s 后 deadline：`scan_waiting=false, scan_ack_pending=true` → `if (scan_ack && nw_events.scan_done) nw_events.scan_done()`（**只是通知 WifiNet 解锁，不算一次扫描**，`scans` 不自增） |
| `scans` 唯一自增点 | `nw_mainline.c:245-253` `event(NW_CONTROL_SCAN_DONE)` | 只有 cfg80211 扫描真正完成 → 内核发 `NW_CONTROL_SCAN_DONE` 事件 → `observer.event(...)` 才 `scans++` + `scan_snapshot()`（置 `bss_seen = bss_count`，`:188`） |
| 无 owner 时 connect 也不行 | `nw_cfg80211_control.c:409-423` `nw_cfg80211_begin_attempt()` | `if (!owner || !primary) return -ENOTCONN;` → `nw_wifi_connect()` 无法绕过 supplicant |

### 1.2 日志判据（`logs/clean-boot-7035e-only.log`，7035e-only 与 7035c/e 同内核）

- 40.828696 `UKE WIFI AHB: control endpoint 0` → kctl 注册成功。
- 全日志 `grep 'UKE WIFI CTL|control connect'` = 0 行（`UKE WIFI CTL` 字符串在运行内核里确实存在：`kernel-7035g.macho` 有 8 处 `UKE WIFI CTL`、3 处 `control connect`）。
- 64.149169 `wifi-net: scan queued source scan-request state 1 freqs 3`（`WifiNet.cpp:613`），随后 64.149194 `uc-req 162: type 10 set len 5528 val 0 -> 0`（airportd 的普通扫描请求，返回 0 = 已排队）。
- 60.64 / 80.65 / 100.46 … 每 20 s：`UKE WIFI STATS: stage=14 scans=0 frames=0 beacons=0 bss=0 err=0 primary=present`。
  - `stage=14` 是 `WifiProbe.cpp:914` 的稳态常量；`primary=present` 说明 cfg80211 已注册、`err=0`。
  - `UKE WIFI WHERE: kind=0 fn=0 depth=0`（idle）。
- `UKE WIFI DIAG: open error 2`（`WifiProbe.cpp:1084` 读 `/var/log/unixnu-wifi-diag.txt` 的 ENOENT）。
- 佐证：`clean-boot-1255.log` 是更早一次带 30-file addon 的启动：`:458 owner Data: GPU addon 30 files, 30 written, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)`；`:459 owner Data: addon /private/var/ngpu/lib over /usr/lib: 0`；`:460 owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0`；同样 `scans=0`。→ addon 映射与 sbin/lib overlay 在这颗内核上**工作正常**；7035e-only 缺这几行只是日志抓取窗口问题，不是 mount 失败。

### 1.3 有没有 boot-arg 能绕过 supplicant / 其它模式直接扫？

**没有。** 逐个核对：

- `uke-wifi=3`（当前）：完整 AHB station（cfg80211/mac80211 + WifiNet + Apple80211）——唯一有扫描/连接能力的模式。
- `uke-wifi=2`：`WifiProbe.cpp:904-936`——`mode==3` 才走 `uke_wifi_ath11k_start()` 与 station loop；2 走 GLINK/QRTR 心跳循环（旧文档称 "control transport"），**不启动 ath11k、无 en0/Apple80211**。
- `uke-wifi=1`：只做 survey（`mode<2` 直接 return），无 radio/网络。
- `uke-wifi=0`：关闭。
- `sheng-wifi-aj=1`：`WifiNet.cpp:1109-1136` 的 unattended autoJoin，需要 `join.txt` 文件；uke 上 `sheng_wifi_file()`（`WifiAth11k.cpp:700-705`）固定返回 `-ENOENT`（日志 `no file service for join.txt`），线程立刻退出；即便有文件，它也是走 `nw_wifi_scan()`/`nw_wifi_connect()` → 同一个 `owner` 门禁（connect 会 `-ENOTCONN`）。
- `ethernet=1`：只是让 `WifiNet` attach 到 `ShengEthernet/ShengWifiInterface`（en0 的 IONetworkingFamily 实体），本身不提供扫描；**必须保留**（也支撑 WindowServer/时钟）。
- 无 `wifi-aj` / `wifi-ssid` / `wifi-psk` 之类参数；`PE_parse_boot_argn` 的 Wi-Fi 参数只有 `uke-wifi`、`uke-wifi-fw`、`sheng-wifi-aj`、`wifi-hw-csum`、`log-wifi`。
- 结论：**minimal 修复必须让一个 root 进程（supplicant）打开 `org.unixnu.wifi.control`**；没有纯 boot-arg 旁路。

### 1.4 为什么 airportd 64 s 的请求没有被"卡住"

无 owner 时 12 s 后 `scan_ack` 路径回调 `nw_events.scan_done`（`WifiNet.cpp:313-317`: `gScanning=0; post kEvScanDone`），所以 airportd 能收到"scan done（空结果）"而不是无限挂起；用户看到 Wi-Fi 开关正常、列表空。supplicant attach 后，airportd 下一次扫描（或用户开/关 Wi-Fi、打开 Wi-Fi 菜单触发 beacon-cache/all-band 扫描）才会真正下发固件。

---

## 2. supplicant 用户态：产物、兼容性、为什么选 macOS27 那份

### 2.1 产物来源（t1/t2 已做 GitHub 考古；我复核了二进制与哈希）

- 官方 muke/macOS-ForUke 分支 `wifi-userland-ci` / workflow `build-wifi-userland.yml`（不在 TongHuaQWQ main；文件在 `artifacts/t1-scout/wifi-userland-ci--build-wifi-userland.yml`），调用 `Allenwdk/UniXNU-uke@55909f42` 的 `build-wifi-userspace.py wifi macos27 --expect-cdhash 54313832…` + `build-wifi-launchd-cache-macos.py`，上传 artifact **`wifi-userland`**。
- 可用 run：**46415350456 → artifact 15376153898**（已下载在 `artifacts/wifi-upstream/userland/` 与 `artifacts/t1-scout/wifi-userland/`）。
- 产物内容：
  - `bin/unixnu-wpa_supplicant` 792,960 B，sha256 `25bb6aa37d497f8c3bae2d88454800b406d3167d1b7a7418193724e4b864166e`，CDHash `54313832c5dec7ecd33c58adaa7bfc96968abaae`，identifier `org.unixnu.wifi.supplicant`，entitlements `com.apple.private.security.no-container`。
  - `etc/wifi/wpa_supplicant.conf` 67 B：`# Networks arrive from the native Wi-Fi control channel.\nap_scan=1\n`。
  - `daemons/org.unixnu.wifi.supplicant.plist` 891 B（见 §2.3）。
  - `stock/launchd.plist` 2,663,127 B sha `9cbf4c2c…`（= 我们 root 镜像的 `/System/Library/xpc/launchd.plist`，t2 核对）；`xpc/launchd.plist` 1,593,481 B（= 加了 `/System/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` 并 Apple plutil 序列化 + 重签的 cache，CDHash `ea563933…`）——**addon 路线不用它**。
- 我独立解析 Mach-O：`magic 0xfeedfacf`，`LC_BUILD_VERSION platform=1 (macOS), minos=27.0, sdk=26.5`，`LC_CODE_SIGNATURE` 存在，**唯一动态依赖 `/usr/lib/libSystem.B.dylib`**（走 dyld shared cache），无第三方 dylib/资源路径硬编码。二进制字符串含 `org.unixnu.wifi.control`、`-D%s -iwlan0 -c/etc/wpa_supplicant.conf`、`sheng: native control open failed`，**不含** `unixnu-wifi-diag`/`/var/log/unixnu-wifi-diag.txt` → §0.3 的 DIAG 判据解释成立。
- 另一个候选（11-29 的 `uke-wifi-supplicant` / run 46283301179，CDHash `357a2f7e…`）是 `ios27` 目标 + 旧 `nw_supplicant_frontend.c`/`supplicant.config`，**不要用于 macOS 27.3 root**；t4 也独立得出同一结论。

### 2.2 与 12-30 内核的 wire 兼容性（t2 问的 hash drift）

本地 `drivers/Ath12kWifi`（12-30 内核构建源）vs macOS27 artifact 的 `supplicant-report.json`：

| 文件 | 本地 sha256 | artifact |
|---|---|---|
| `userspace/driver_sheng.c` | f9d9e52d… | 同 |
| `userspace/l2_packet_sheng.c` | f233302e… | 同 |
| `userspace/nw_control_client.c/.h` | 9443823c… / c6625abe… | 同 |
| `userspace/nw_darwin_control.h` | 4511a525… | 同 |
| `userspace/nw_supplicant_frontend.c/.h` | a63b31d6… / ec1935ed… | 同 |
| `userspace/nw_wireless_event.c` | edcfbca1… | 同 |
| `userspace/supplicant.config` | eeeda650… | 同 |
| `src/nw_control_wire.c` | 5296e45b… | 同（线协议编解码器完全一致） |
| `include/nw_control.h` | **a76f9ecb…（5818 B）** | c895836c…（5610 B） |

`nw_control.h` 的差异只有两处纯追加（upstream 28de7b91 的 c895 版 → 本地 a76f 版）：

```
enum nw_control_attribute {
  ...
  NW_CONTROL_ATTR_NO_ACK, NW_CONTROL_ATTR_WAIT, NW_CONTROL_ATTR_NO_CCK,
+ NW_CONTROL_ATTR_AUTH_DATA, NW_CONTROL_ATTR_WPA_VERSIONS,
  NW_CONTROL_ATTR_COUNT
};
+ static_assert(NW_CONTROL_ATTR_COUNT <= 64, ...)
```

- 新 attr 仅被内核读取；旧 supplicant 不发它们。
- `nw_cfg80211_control.c:194-197`：缺 `WPA_VERSIONS` 时 `wpa_versions = pairwise ? NL80211_WPA_VERSION_2 : 0`（WPA2-PSK 正好）；`AUTH_DATA` 只在 `NL80211_AUTHTYPE_SAE` 分支要求（`:173-174`）。
- 结论：**对 open / WPA2-PSK 完全兼容**；旧二进制不会因新枚举值错位（枚举值均在末尾追加，旧值不变；位图 `attributes` 仍 64 位内）。选 macOS27 artifact（其其它 userspace 文件与本地逐字节一致）是正确的；r4 ios27 另有 frontend/config 差异，不选。

### 2.3 安装布局与权限（为什么是 Data `/Library/LaunchDaemons`）

**内核 addon 写入规则（uke profile 专用，来自 `gh-repos/UniXNU-core/profiles/os/macos-27.3-uke/patches/xnu-12377/macos-gpu-bundles.patch:93-100`，并在 7035g 内核字符串/日志验证）**：
- `GPUBundles/…` → Data `/Library/GPUBundles/…`（带 `native_gpu_bundle_protect`）
- `Library/…` → Data `/Library/…`（`vfs_context_kernel()`；`clean-boot-1255.log:458` 证明 30 文件 0 failed）
- 其余 → `/private/var/ngpu/…`（自动创建父目录）
- `macos-addon-sbin.patch`：`/private/var/ngpu/sbin` → `/usr/sbin`、`/private/var/ngpu/lib` → `/usr/lib` 只读 union；`clean-boot-1255.log:459-460` **实测 status 0**。

因此最小注入无需 root 镜像：
| addon 条目 | 落盘 | 说明 |
|---|---|---|
| `sbin/unixnu-wpa_supplicant` (0755) | `/private/var/ngpu/sbin/unixnu-wpa_supplicant`（并 union 可见为 `/usr/sbin/unixnu-wpa_supplicant`） | 直接路径给 launchd；不依赖 union |
| `etc/wifi/wpa_supplicant.conf` (0644) | `/private/var/ngpu/etc/wifi/wpa_supplicant.conf` | `ap_scan=1` |
| `Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` (0644) | `/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` | launchd 从 Data `/Library/LaunchDaemons` 读取系统级 job（7035g addon auto-login daemons 已证明） |

修改后的 job（候选 7035h 实际内容，901 B）：
```xml
Label            org.unixnu.wifi.supplicant
UserName         root
RunAtLoad        true
KeepAlive        true
ThrottleInterval 3
ProcessType      Interactive
Umask            63
ProgramArguments [/private/var/ngpu/sbin/unixnu-wpa_supplicant, -Dsheng, -ien0,
                  -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf, -q]
StandardOutPath  /var/log/unixnu-wifi.log
StandardErrorPath /var/log/unixnu-wifi.log
```
- 权限/信任：kctl `CTL_FLAG_PRIVILEGED` → root 必需（`UserName root`）；Data `/Library/LaunchDaemons` job 默认不在 sandbox 内；`no-lc=1` 已在 7035g args 里（launch constraint 关闭），artifact 本身也带 `no-container` entitlement；AMFI 只需 CDHash 在 trustcache（二进制已在 seg3，flag 2）。
- 时序：`/Library/LaunchDaemons` job 在 loginwindow 启动后才会被 launchd 拉起（t4 REPORT §3 引 `build-boot-runtime.py`）。7035g 是 auto-login 桌面（~135 s 起 loginwindow），supplicant 大约此后数秒 attach；airportd 64 s 的第一次扫描早已超时空返回。**因此刷完首次进桌面后：等 10–20 s，开/关一次 Wi-Fi 或打开 Wi-Fi 菜单（触发 all-band / beacon-cache 扫描）再看列表**。若用户不操作，airportd 也可能自己再扫，但不保证。
- 为什么不用官方 cache 路线：`/usr/libexec/unixnu-wpa_supplicant` 与 `/System/Library/LaunchDaemons/...` 都在 sealed rootfs + 签名 cache 里；替换它们必须重建 `userdata-root.img`（并通过 vroot/policy 校验链）。addon 路线等价且零 root 改动。
- `wpa_supplicant` 由 `-q` + `CONFIG_DEBUG_SYSLOG=y` 编译，日志主要进 syslog；`/var/log/unixnu-wifi.log` 可能为空。**不要把它当成功/失败判据**，看内核 `UKE WIFI CTL` 行。

### 2.4 trustcache 细节（可独立复算）

- 7035g `kernel.macho.trustcache`：451,556 B；4 段：seg0 18568 条（off 20）、seg1 144（off 445676）、seg2 87（off 449156）、seg3 **11 条**（off 451268，len 288）。
- seg3 11 条 = 10 个 addon 可执行文件（`NativeAdrenoMetal` V1 7a98f27e、`libvulkan_freedreno` 50814c0d、ShaderCache* dc4946d8/1e4acf56/996aef7c、`apfs_boot_util` 60f17d89、`BlueTool` 96c854da、`bluetoothd` 0a15e3a7、`QcaBTType0.dylib` 67c03a58、`unixnu-absentd` 0cef40d0） + `NativeAdrenoMetalV2` cfa6cee8；全 flag 2，严格升序。
- 插入 `54313832c5dec7ecd33c58adaa7bfc96968abaae`：排序位置 50814c0d… < **54313832…** < 60f17d89…；12 条；段长 24+12×24=312；文件 451,580 B；offset 表不变（4 项：20/445676/449156/451268）；`end-start==24+entries*24`、`st&3==0`、无重复、升序 → 通过 DarwinBoot `ValidTrustCaches` 规则（也与 t4 `t4_tc_check.py` 一致）。
- 新 tc sha256 `382de5f6d0f03164a5aedceb29f02f81c390106b25548b1500d2ba3e91e977fc`；**只加这一个 hash，其余 3 段逐字节不变**。
- seg3 的信任已被实机证明有效：7035b 日志 `evaluation result …, exec, allowed, cache, … /var/ngpu/bin/unixnu-absentd`（0cef40d0 在 seg3）；GPU V2 cfa6… 也在 seg3 且工作。

---

## 3. 最终候选与独立验证（当前 artifacts 状态）

`artifacts/candidate-7035h/`（t2-probe 构建，16:10 按我的 review 改为直接路径后重建；我已复验）：

| 产物 | sha256 | 说明 |
|---|---|---|
| `payload-clean-addon-7035h.img` | `04047eb2c4e08aa898eef33a956878e1deed281c6a72da922569c02158ab51dd` | 7035g + 3 addon 文件 + 新 tc；args 997 B 不变 |
| `vendor_boot-clean-addon-7035h.img` | `b4e88a856e848175d74295b1d65acb15c6debbdc6056481d95f88f76a0e43bcc` | **Wi-Fi 第一轮要刷的镜像**（只刷 vendor_boot_a，stock vendor_boot_a 重打包） |
| `payload-clean-addon-7035i.img` | `ce2bd8b22cb2f9d9ac173feec83ee04190e13ca1d31851d60cf6c1a6f315b5e2` | = 7035h + ` bluetooth=1`（args 1009 B）；与 7035h 只差 unixnu.toml +12 B |
| `vendor_boot-clean-addon-7035i.img` | `d342141c9b4c085582c1d568f11c96b3167c2ea96a8855cc8fd5ee337ae944c9` | **Wi-Fi+BT 第二轮**（先 7035h 成功后再刷） |

我独立运行 `artifacts/t3-validate-7035h.py` 的结果（不依赖 t2 报告）：
- 与 7035g 相比 payload 内 8 个文件只有 `gpuaddon`（17,862,840→18,188,888）与 `trustcache`（451,556→451,580）不同；`kernel.macho.lzma`、`.vroot`、`.adt`、`.crypto-hmac.json`、`scratch-data.img`、`unixnu.toml` **逐字节相同**。
- addon 37 条，base 34 条逐字节不变；新增 3 条如上；`org.unixnu.wifi.supplicant.plist` 901 B sha `d1464d23…`，`ProgramArguments[0]=/private/var/ngpu/sbin/unixnu-wpa_supplicant`；二进制 sha `25bb6aa3…`；conf 67 B sha `c1893610…`。
- tc `valid_tc=ok`，seg3 12 条，54313832 恰好 1 次，等于 t4 的 `kernel.macho.trustcache.with-supplicant`（sha `382de5f6…`）。
- 7035i 相对 7035h 仅 `unixnu.toml` 不同（+12 B，args == 7035h + ` bluetooth=1`，1009 B）；addon/tc/kernel/seed 逐字节相同。
- 7035h 闪写脚本 `flash-candidate-7035h.ps1` 内置新 hash 守卫（`b4e88a85…`），只写 `vendor_boot_a` + `set_active a` + `reboot`；`rollback-7035g.ps1` 回 7035g（sha `1872606e…`）。
- t4 已把"只测 BT"的候选改名为 `candidate-7035g-bt`（= 7035g + bluetooth=1；vb `13bc5041…`、payload `c2826db7…`，args 1009 B，addon/tc 不变），用于隔离验证蓝牙是否自身卡死；t4 也从 16:10 的新 7035h 重建了 7035j（vb `36b35bf5…`、payload `dc4145fc…`），其 payload 内文件与 TOML 与 t2 的 7035i **逐字节等价**（仅 FAT 元数据不同），只作交叉核对。**lead 只需认一套：Wi-Fi = 7035h（vb `b4e88a85…`）；Wi-Fi+BT = t2 的 7035i（vb `d342141c…`）；BT-only 隔离 = t4 的 7035g-bt（vb `13bc5041…`）；回退 = 7035g（vb `1872606e…`）/7035h。** t6 另有一套等价变体（7035h-spine vb `f84323a9…`、7035i-spine vb `0e0246e3…`，`-q -s`、无 /var/log 重定向），不必同时使用。
- 注意：候选 7035i 的 `bluetooth=1` 只是 args；若想先看 WiFi 诊断再加 `log-wifi=1`（+11 B → 1008 B，仍 ≤1023），建议单独做 7035k，不要和 BT 首次试验混在一起（1008+12=1020 也 ≤1023，但变量越多越难判读）。

---

## 4. 蓝牙最小路径（证据 + 风险 + 判据）

### 4.1 为什么 7035g "看不到蓝牙" 是预期行为
- 7035g args **既没有 `bluetooth=0` 也没有 `bluetooth=1`**；`uke_bluetooth_probe()`（`package/BluetoothProbe.cpp:654-667`）只在 `PE_parse_boot_argn("bluetooth")` 为真时启动 worker。没有内核 probe → 没有 `/arm-io/bluetooth` controller → 设置里灰/无设备。**不是缺驱动/缺文件**；12-19 文档的 `bluetooth=0` 是后来被移除的（7035g 直接删了）。

### 4.2 12-28 修复已编进 12-30 内核
- 上游 commit `3a36fdf8961be32ec55985da2605cbc796566355`（2026-12-28 06:26:15，"fix(bt): sync QcaBluetooth WCN6750, skip_rx_break, and qbt_geni_set_tx_cts for BluetoothProbe"）改的是 `drivers/QcaBluetooth/{include/qbt.h,include/qbt_geni.h,src/qbt_geni.c,src/qbt_geni_regs.h,src/qbt_linux.c,tests/*}`（我从 GitHub 取回 patch 在 `artifacts/t3-ref/btfix-3a36fdf896.patch`）：
  - `qbt_geni_start`: `G_RX_RFR_OPEN|(skip_rx_break?G_RX_SKIP_BREAK:0)`（原来写死 `(1u<<27)|(1u<<7)`）
  - `qbt_geni_drained`: `!(TX_FIFO_STATUS & G_TX_FIFO_WC)`
  - `qbt_geni_set_tx_cts()` 新增 + `set_flow` 复用
  - `qbt_boot_soc` → `qbt_boot_controller(QBT_CONTROLLER_WCN6750/7850)`；WCN6750 判定等
- 本地 12-30 `drivers/QcaBluetooth` 逐条包含：`skip_rx_break`（`qbt_geni.h:48`）、`qbt_geni_set_tx_cts`（`qbt_geni.c:177`）、`qbt_boot_controller`（`qbt_linux.c:91`）；`BluetoothProbe.cpp:465` `bt.geni.skip_rx_break=true`、`:474/:487` `qbt_geni_set_tx_cts`、`:485` `qbt_boot_controller(bt.core, QBT_CONTROLLER_WCN6750, 3000000, bt.address)`。
- 12-30 发布的 087311a 是 3a36fdf896 的后代：GitHub compare `3a36fdf896...087311a` → `ahead_by=70, behind_by=0`；这 70 个 commit 中**没有**改动 `package/BluetoothProbe.cpp` 或 `drivers/QcaBluetooth`（只有 `WifiNet.cpp`/`scripts/build-ath11k-wifi.py` 等 Wi-Fi 文件）；`drivers/QcaBluetooth` 是 local feed override（`feeds.toml`）。
- 实际构建产物证据：7035g payload 解出的 `kernel.macho`（t6 存 `artifacts/kernel-7035g.macho`，sha256 `949946a4…`）含 `_qbt_geni_set_tx_cts`（符号表 2 处：0x7de76a9/0x8246d04）、`[bluetooth]`、`[bluetooth proc]`、`/private/var/ngpu/firmware/qca`、`BlueTool`、`bluetoothd`、`msbtfw12`；7035c/e/g 三个 payload 的 `kernel.macho.lzma` 压缩流 sha256 全为 `fb0b29ecad95d268…`（同一内核）。
- 结论：**12-19 的硬死机（`[bluetooth dma]` 前、`BluetoothProbe::resources()`，5/5）对应的旧驱动/未修复 GENI 路径已不在 12-30 内核里**；当前内核是可试的。但"修复存在"≠"本机必过"——没有 12-30 的 `bluetooth=1` 实机日志（我 grep 全部 logs 无 `[bluetooth]`/`bluetooth=1`），所以按"未知风险、可回退"处理。

### 4.3 用户态已在 7035g addon 就绪（不需要新增文件）
- addon：`sbin/BlueTool` 54,176 B cdhash 96c854da…；`sbin/bluetoothd` 12,548,320 B cdhash 0a15e3a7…；`lib/QcaBTType0.dylib` 69,072 B cdhash 67c03a58…；`sbin/QcaBluetooth.runtime`；`firmware/qca/{msbtfw12.mbn,msbtfw12.tlv,msnv12.bin}`。全部 CDHash 在 tc seg3（我已复算），`sbin/`、`lib/` overlay 由 `clean-boot-1255.log:459-460` 证明 **status 0**。
- root 镜像自身：`/usr/sbin/bluetoothd`（37,723,136 B，通用二进制）、`/usr/sbin/BlueTool`（1,118,736 B），无 `/usr/lib/QcaBTType0.dylib`。t4 核对：root `/usr/sbin/bluetoothd` 的 arm64e arm64 slice sha256 `82e244d5…` = addon `sbin/QcaBluetooth.runtime` marker 的 `native_input_sha256` = `native_macos27.ORIGINAL_SHA256` → 这组 addon 二进制正是为 26C5035r root 的 daemon 打的补丁。stock launchd cache（= 我们的 rootfs，sha `9cbf4c2c…`）：
  - `/System/Library/LaunchDaemons/com.apple.bluetoothd.plist`: `ProgramArguments ['/usr/sbin/bluetoothd']`, `RunAtLoad true`, 无 `Disabled`（所以启动时本来就在跑，只是没有 controller；7035b/7035e 日志有 `/usr/sbin/bluetoothd` 的 AMFI eval 行）。
  - `/System/Library/LaunchDaemons/com.apple.BlueTool.plist`: `['/usr/sbin/BlueTool','-R']`（XPC 按需）。
  - 因此 overlay 后 `/usr/sbin/bluetoothd`、`/usr/sbin/BlueTool`、`/usr/lib/QcaBTType0.dylib` 都是 addon 版本（无需 root 改 launchd cache；t4 核对 `native_macos27.ORIGINAL_SHA256=82e244d5…` 与 root 26C5035r 匹配）。
- 启动顺序：`uke_bluetooth_probe()` 起 `bluetooth` 线程 → `worker` 先等 `native_gpu_addon_stage>=1`（7035g addon 存在→stage 5），再等 `native_wifi_wpss_stats[0] < 0 || >=13`（7035g 是 14，立刻过）→ `powerOn()`。`firmware` 读 `/private/var/ngpu/firmware/qca`（已落盘，addon 覆盖 3 个文件）。
- 12-19 旧文档提"5/5 硬死机"；12-28 commit 与当前 `BluetoothProbe.cpp` 的差异（等 addon/wifi、GENI line flags、FIFO WC、TX CTS、WCN6750 boot）正好覆盖已记录的问题，故 7035i 是第一次实测。

### 4.4 风险 / 回退 / 判据
- **风险**：仍可能在 `powerOn()`/GENI/固件下载处卡住（UART/时钟/rails 问题未被 12-28 commit 覆盖）；那会是**整机硬挂**，但因只改 vendor_boot，长按重启进 fastboot 回刷 7035h/7035g 即可，Data/auto-login 不受影响。
- **步骤**：先刷 7035h 并确认 Wi-Fi/桌面；成功后再刷 `vendor_boot-clean-addon-7035i.img`（args 1009 B）。失败回退：`fastboot flash vendor_boot_a build\\images-clean\\vendor_boot-clean-addon-7035h.img`（或 7035g）；`set_active a; reboot`。**不要**在 `bluetooth=1` 首次启动失败后再叠加其它改动。
- **args 长度**：DarwinBoot 硬限 `CommandLine[1024]`，`index>=1023` 拒收（`DarwinBoot_r16-uke.c:1093,1134`）→ 1009 可过；但 core `scripts/unixnu/payload.py:39` 拒绝 `>1000` → **只能用直接改 TOML 的方式**（t2/t4 都是 PyFatFS 改 TOML），不要对 1009/1020 的变体跑 `unixnu build payload`；若必须走 builder，需先删 ≥9 B（可考虑 `uke-stall-off=1` 14 B 或 `use_contiguous_hint=0` 22 B，但会改变行为，非必要不做）。
- **成功判据（内核日志，无需额外参数）**：
  - `[bluetooth] SW_CTRL=...`（`BluetoothProbe.cpp:462`）
  - `[bluetooth] power=1 state=<n> error=0 baud=3000000 soc=<...> rom=<...> firmware=<name>`（`:556-557`；`error=0` 且 `firmware` 非空为通过；`error!=0` 看 `[bluetooth uart]`/`[bluetooth rom]` 行）
  - `[bluetooth proc] bluetoothd=<pid> starts=<n> BlueTool=<pid> starts=<n>` **仅当 `log-bluetooth>=2`**（`:634-650`；`processWatch` 只在 `bt.log>=2` 启动）→ 需要加 `log-bluetooth=2`（17 B）：1009+17=1026 >1023，须先删 ≥3 B；不建议首轮加。可用 `exec-log=1` 看 `/usr/sbin/bluetoothd`、`/usr/sbin/BlueTool` 是否 exec（但路径与 Apple 原版相同，无法区分 overlay；可看 AMFI `cache` eval 的 CDHash 或另加 `log-bluetooth=2` 诊断轮）。
  - UI：设置 → 蓝牙开关可开、扫描到设备、配对/音频；`[bluetooth] power=1 ... error=0` 但 UI 仍灰 → 问题在 bluetoothd/BlueTool/overlay 或设置策略，不在内核 HCI。
- 若 BT 首轮失败但未卡死：第二轮可试 ` log-bluetooth=2`（需腾 3 B；例如把末尾 ` bluetooth=1` 与另一个短参数换位/删一个非关键参数；或先删 `uke-stall-off=1`（-14 B）→ 1026-14=1012 ≤1023，但 uke-stall-off 关系到 stall 检测，改前评估）。`uke-diag-log=1`（+15 B）可打印 `UKE HW: ... bt(st= err= baud= soc= own=)`，但也超 1023，需要先腾位置；不值得首轮。

---

## 5. 两轮执行顺序（最小改动、可回退）

**T0 准备（已完成/离线）**：7035h/7035i 已构建并复验；7035g 回退镜像哈希锁定。
**T1 Wi-Fi only = 7035h**（只刷 `vendor_boot_a`，`boot_a`/`recovery_a`/`misc`/`userdata` 不碰；`data-reset`/`data-fua` 不在 args；seed 自动登录状态保留）：
1. 设备进 fastboot；跑 `artifacts/candidate-7035h/flash-candidate-7035h.ps1`（内部先校验 sha `b4e88a85…`、电量、只写 `vendor_boot_a`，`set_active a`，`reboot`）。
2. 等桌面（~2.5–3 min；auto-login）。**再等 15–20 s**，开关一次 Wi-Fi 或打开 Wi-Fi 菜单（触发 airportd 重新扫描）。
3. 读回：`readback-clear-1231.ps1` 或惯用 ukelog 读取 → `decode-ukelog.py`，检查：
   - `owner Data: GPU addon 37 files, ...`（可能因抓取窗口缺失，非必需）
   - **`UKE WIFI AHB: control connect entry unit 0`**（必须；出现即 supplicant 已 attach）
   - `UKE WIFI AHB: control connect unit 0 session <N>`；`UKE WIFI CTL: receive session <N> bytes ...`
   - 若 `log-wifi` 不在本轮：仍应有 `UKE WIFI CTL: receive ... op 2`（SCAN）和 `UKE WIFI CTL: send ... kind 3 op 267`（若机场 d 发新请求）
   - **`UKE WIFI STATS: stage=14 scans>0 ... bss>0 ...`**（`beacons` 恒 0；`bss` 可能 1..N；`err=0`）
   - `wifi-net: scan result N: <MHz>, <dBm>`（前 24 条；可能被日志节流丢弃，见下）
   - 屏幕：Wi-Fi 列表出现 SSID；选中输入密码后连上、拿到 IP/能上网。
4. 失败分支：
   - 无 `control connect entry` → 先看 `exec-log=1` 是否 exec `/private/var/ngpu/sbin/unixnu-wpa_supplicant`；若没有，说明 `/Library/LaunchDaemons` job 没被 launchd 加载或未到 loginwindow（等更久/确认桌面）；下一轮加 `log-wifi=1`（1008 B，≤1023，但 >1000 builder 限，仍只能 TOML 直改）看 `UKE WIFI CTLSTAT`（`rx[... 267 ...]`）与 `UKE WIFI AHB: rings`；仍不行则改 seed 注入 `/Library/LaunchDaemons`（t5 recipe）或走官方 root 重建。
   - 有 `control connect entry` 但 `scans` 始终 0 → 看 `UKE WIFI CTLSTAT` 的 `rx[2 ...]`（supplicant 是否发 SCAN 请求）与 `tx[267 ...]`（内核是否发 SCAN_REQUEST 事件）；再查 `UKE WIFI AHB: rings`/`UKE WIFI STATS err`；问题在控制协议/驱动扫描，而非缺少进程。
   - `scans>0` 但 `bss=0` → 首次 `freqs 3` 可能只扫了 3 个频点；打开 Wi-Fi 设置触发 `kBeaconScanCache`（`WifiNet.cpp:805` → 全频段 `nw_wifi_scan(NULL,0)`）再等一轮；仍未看到再加 `log-wifi=1` 抓 `wifi-net: scan result`。
5. **回退**：`artifacts/candidate-7035h/rollback-7035g.ps1`（校验 7035g vb sha `1872606e…` 后只刷 `vendor_boot_a`）。Data/auto-login 不丢。

**T2 Wi-Fi + BT = 7035i**（仅在 T1 Wi-Fi 与桌面验证后）：
1. 刷 `artifacts/candidate-7035h/vendor_boot-clean-addon-7035i.img`（sha `d342141c…`；先手工核对或写同款守卫）。
2. 看 boot / 读回 `[bluetooth] SW_CTRL=`、`[bluetooth] power=1 ... error=0 baud=3000000 ...`；桌面蓝牙开关/设备列表。
3. 若卡死：长按重启进 fastboot → 回刷 7035h（保留 Wi-Fi）或 7035g（完全回退）。
4. 若 `[bluetooth] power=1 error=0` 但 UI 仍无：下一轮诊断（`log-bluetooth=2` 需腾 3 B；或 `exec-log=1` 看 `/usr/sbin/bluetoothd`、`/usr/sbin/BlueTool`；判断是 overlay/daemon 还是设置策略）。

**不要做的事**：
- 不要在首轮把 `bluetooth=1` 与 Wi-Fi 改动合并（变量隔离；t2 的 7035i 已备好，但先 7035h）。
- 不要重刷 `userdata`/`boot_a`/`recovery_a`/`misc`；不需要。
- 不要用 `unixnu build payload` 重建 1009/1020 B args 的 payload（builder 限 1000）。
- 不要以 `beacons>0` 或 `UKE WIFI DIAG: open error 2` 消失作为判据。
- 不要运行 `data-reset=1`（会重置 Data/auto-login 87 GiB 状态）。

---

## 6. 官方路线（root 重建 / CI）——仅作备选，不是最小路径

（来自 t1-scout 的 workflow 考古 + t2 核对；我复核了 workflow 文本）
- **wifi userland artifact**：分支 `wifi-userland-ci`，workflow **`build-wifi-userland.yml`**（`workflow_dispatch` 无输入，macos-latest，~10–20 min）；产出 `wifi-userland`（含 `bin/`、`etc/`、`daemons/`、`stock/`、`xpc/`）。最新成功 run 46415350456 / artifact 15376153898（未过期时可直接 `gh run download`；t1 已下载副本）。
- **supplicant only**：`build-wifi-supplicant-macos.yml`（分支 `wifi-ci-supplicant`）→ artifact `uke-wifi-supplicant-macos`（ios27，r4 CDHash 357a2f7e…，**不适用 macOS**；11-28 run 46129251755 的 macos27 二进制是另一支 workflow/分支产物，见 t1-scout 报告）。
- **full kernel**：`build-wifi-full.yml`（分支 `wifi-full-ci`）用 `Allenwdk/Ath12kWifi@384c899c` 覆盖内核驱动 + 本地 Wi-Fi kernel mount patches；产出 `wifi-full-kernel`（macOS/Xcode 路径）。**不要**把它的内核当我们的 12-30 clean 内核：我们的内核是 `UniXNU-uke-macOS@087311a` + 本地 `drivers/Ath12kWifi`（含 12-29/12-30 修复），且已实机点亮桌面；Wi-Fi 问题已证明在用户态缺位，不需要换成 384c899c 驱动内核。
- **root 镜像重建（若坚持官方 `/usr/libexec` + cache 路线）**：fork 的 `build-userdata-root.yml`（`build-uke-userdata-root`，core pin `1b9e53a2`；上次 run 51759333113 → artifact `uke-userdata-root` 17840525246，~45 min，macOS runner；产物 `userdata-root.img.gz` ~17 GiB 压缩）生成新 root + 新 `vroot`/policy 表；需要把 `wifi/` stage 合入 root 构建脚本（`/usr/libexec/unixnu-wpa_supplicant`、`/System/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`、替换 `/System/Library/xpc/launchd.plist` + `.sig`）、把二进制与 cache 的 CDHash（54313832…、ea563933…）加入 payload trustcache，并重新生成 payload 的 `kernel.macho.vroot`（root 变了，vroot/policy 必须匹配）；刷 `userdata`（`fastboot -S 256M flash userdata userdata-root.simg`）会覆盖 root 区，Data 在 userdata 尾部（由 seed 写入 `scratch-data.img` 初始化，`data-reset=1` 仅首次）——**是否能保留现有 87 GiB Data 需在不带 `data-reset` 下重刷整个 userdata 验证，风险远高于 addon 路线**。**不推荐**，除非 addon 路线被 launchd 拒绝且无法 seed 注入。
- 另一备选（t5 的 seed 注入）：重建 Data seed 时直接写 `/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` + `/private/var/ngpu/sbin/...` + `/private/var/ngpu/etc/wifi/...`，并确保对应 CDHash 在 tc；但要重刷 87 GiB seed（`data-reset=1`），会重置现有用户数据/auto-login 状态；同样不优先。

---

## 7. SSH 与其它缺失 userland（事实与可选方案）

- **Wi-Fi supplicant**：root 镜像无 `/usr/libexec/unixnu-wpa_supplicant`（lead 已确认；`/mnt/rootimg/usr/libexec` 无）；addon 路线补齐（§2）。
- **`unixnu-absentd`**：root 无，addon `bin/unixnu-absentd` → `/private/var/ngpu/bin/unixnu-absentd`，CDHash 0cef40d0 在 seg3；7035b 日志 AMFI `exec allowed cache` 证明可执行；不在 `/usr/bin`，由谁启动未知（不影响 Wi-Fi/BT）。
- **SSH**：root 镜像有 `/usr/sbin/sshd`（958,480 B）、`/usr/libexec/sshd-auth`、`sshd-session`、`sshd-keygen-wrapper`；无 `/usr/sbin/ssh-keygen`（仅查了该路径）；无 `/etc/ssh`（rootfs 无 `/private` 内容，`/etc -> private/etc`，Data 侧 `/private` 才承载）。launchd cache 有 `/System/Library/LaunchDaemons/ssh.plist`：`Label com.openssh.sshd`，**`Disabled: true`**，`Program /usr/libexec/sshd-keygen-wrapper`，`Sockets.Listeners.SockServiceName = ssh`，`inetdCompatibility`，无 `ProgramArguments` 的显式 sshd 行。→ 默认 **SSH 关闭**。独立于 Wi-Fi；要开需 Data 侧 host key/config + 启用 launchd job（可做 addon `Library/LaunchDaemons/org.uke.sshd.plist`：`/usr/sbin/sshd -D -p 22 -h /private/var/ngpu/etc/ssh/ssh_host_ed25519_key -o PermitRootLogin=yes -o PasswordAuthentication=yes -o AuthorizedKeysFile=...`，host key 用主机 `ssh-keygen` 生成放 addon；需要实测，且 rootfs 的 `/private/etc` 结构/用户密码 `uke:uke1234` 要配合）。**不建议**与 Wi-Fi 首轮混合；先把 Wi-Fi 打通再考虑用 SSH 读日志（否则每次都要 ukelog 回读）。
- **其它**：`wifid` 在 macOS rootfs 无（lead 查过），但 macOS 27.3 的 Auto-Join 由 airportd/CoreWiFi 负责（`WifiNet.cpp:758-773` 注释与 `kEvDriverAvailable=55` 专为 airportd 设计），**不是缺 wifid 导致扫不到**；官方 uke 文档里的 wifid/RSSI_BOUNDS(106) 是 iPadOS 24A446 路径，macOS 内核 `WifiNet` 没实现 106（返回 EOPNOTSUPP），但当前扫描/列表不依赖它；若未来自动加入失败，再考虑 RSSI 相关。
- **官方 `build-wifi-full` 的 384c899c 驱动内核**与我们 12-30 内核不是同一棵；不要因为"官方验证"就切内核（会丢 12-29/12-30 修复与当前桌面验证）。

---

## 8. 我产出的可复用脚本/工件（都在本 field artifacts）

| 文件 | 用途 |
|---|---|
| `t3-seam-report.md` | 本报告 |
| `t3-validate-7035h.py` | 独立校验 7035h/7035i：payload 差异、addon 条目/plist、trustcache 结构、args；当前用于 `candidate-7035h/` |
| `t3-tc-analyze.py` | 解析 7035g/候选 tc 每段条目、flag、addon 可执行 CDHash 命中（seg3 11→12 的推导） |
| `t3-inspect-payload.py` | 任意 payload 的 files/args/tc/addon 列表速查（7035g 与 clean payload） |
| `t3-kernel-strings.py` | 对 `kernel.macho` 扫 BT/Wi-Fi/addon/control 字符串 |
| `t3-check-kernel-identity.py` | 核对 7035c/e/g/clean payload 的 `kernel.macho.lzma` 同一性（LZMA 解压因 payload 头部字节特殊未成，但压缩流 sha 一致，见 §4.2） |
| `t3-ref/btfix-3a36fdf896.patch` | 12-28 BT 修复 commit patch（gitHub API 取回） |
| `t3-ref/nw_control_28de7b91.h`、`nw_control_384c899c.h` | artifact 源码参考 `nw_control.h`（用来 diff 出仅 2 个追加 attr） |

---

## 9. 尚未证实 / 明确未知

1. **launchd 是否会在 7035g 的 loginwindow 启动后加载 Data `/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`**：由 7035g auto-login addon daemons"确实执行"（lead/t4 证据）外推，但该新 label 本身未实机验证。若未执行，回退方案是 seed 注入或 root 重建；不认为是高概率（同目录同机制）。
2. **supplicant attach 后 airportd 是否立刻再发扫描**：64 s 的首扫已在无 owner 时超时返回；首启后需要用户开关 Wi-Fi/打开菜单或等 airportd 自然重扫（候选 README 也如此建议）。若 attach 后 1–2 分钟内仍无 `scans>0` 且无新 type 10/86/390 请求，再加 `log-wifi=1` 诊断。
3. **`scans>0` 但 `bss=0`**：airportd 首个请求 `freqs 3`（只 3 个频点），可能不含实际 AP 信道；开 Wi-Fi 设置触发 `kBeaconScanCache` 的全频段刷新（`WifiNet.cpp:805`）后再判。这一分支尚未有实机样本。
4. **BT 首次实机**：`[bluetooth] power=1 error=0` 是否出现、是否硬挂，纯未知（无 12-30 bluetooth=1 日志）。风险与回退见 §4.4/§5。
5. **`UKE WIFI DIAG` 文件谁写**：内核读 `/var/log/unixnu-wifi-diag.txt`；两份预编译 supplicant 都不含该字符串（可能由某调试变体/未来用户态写）；`open error 2` 预计持续。不要因此误判失败。
6. **SSH 可用性**：未实测 addon sshd 方案；`com.openssh.sshd` cache job `Disabled:true` 是确定的，开启需要额外工作。
7. **命名已收敛**：t2 的 7035i（vb `d342141c…`）与 t4 用新 7035h 重建的 7035j（vb `36b35bf5…`）逻辑等价（payload 内文件/TOML 逐字节相同，仅 FAT 元数据不同）；t4 的 BT-only 隔离候选是 `candidate-7035g-bt`（vb `13bc5041…`）。建议 lead 以 t2 的 7035h/7035i 为主，t4 的 7035g-bt 仅作 BT 隔离诊断；t6 的 spine 变体（vb `f84323a9…`/`0e0246e3…`）等价备用。

---

## 10. 一句话给 lead 的行动建议

> 刷 `candidate-7035h/vendor_boot-clean-addon-7035h.img`（sha `b4e88a85…`，只动 vendor_boot_a）；进桌面后等 15–20 s，开关一次 Wi-Fi/开 Wi-Fi 菜单；抓 ukelog 看 `UKE WIFI AHB: control connect entry` + `UKE WIFI STATS ... scans>0 ... bss>0` 和 Wi-Fi 列表。Wi-Fi 成功后，再刷 `candidate-7035i`（`d342141c…`，+`bluetooth=1`），看 `[bluetooth] power=1 ... error=0` 与蓝牙 UI；任何一步异常，回刷 7035h 或 7035g 的 vendor_boot_a，Data/boot_a 均不受影响。
