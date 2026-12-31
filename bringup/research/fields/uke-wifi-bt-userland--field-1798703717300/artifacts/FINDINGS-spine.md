# t6-spine — Wi-Fi/BT 最小修复追踪（只读调查 + 离线候选，未刷机）

时间：2026-12-31 16:15 CST 左右。基线：7035g（payload `ecaa9ed6…` / vendor_boot `1872606e…`），root 镜像 `userdata-root.img`（17,603,493,888 B）与 Data 均未改。

## 0. TL;DR

1. **Wi-Fi 扫不到 ≠ 驱动/固件问题**。驱动、固件、en0、airportd 都在工作；缺的是 **root 侧的 `unixnu-wpa_supplicant`**。`scan queued` 只把扫描请求放进 `nw_mainline` 的 `ui` 队列；`nw_cfg80211_event_send()` 在没有 `owner`（即没有 root 进程打开 `org.unixnu.wifi.control`）时返回 `NW_CONTROL_NOT_READY`，没人执行扫描，`scans` 永远 0；`WifiNet` 的 `gScanning` 又卡在 1，后续扫描请求被吞掉。
2. **最小修复不重建 root、不重编 kernel，只刷 `vendor_boot_a`**：7035g addon + 3 个文件（`sbin/unixnu-wpa_supplicant`、`etc/wifi/wpa_supplicant.conf`、`Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`）+ trustcache 追加 1 条 supplicant CDHash。supplicant 直接由 Data `/Library/LaunchDaemons` 的 plist 以 `/private/var/ngpu/sbin/unixnu-wpa_supplicant` 启动（addon `sbin/` 写入 `/private/var/ngpu/sbin`，与 `/usr/sbin` union **无关**；union 只是可选别名）；**不需要**官方 artifact 的 merged `launchd.plist`/xpc overlay（7035g 内核没有 `uke-wifi-mounts.patch`，那条 `/usr/libexec/unixnu-wpa_supplicant` job 原样不可用）。
3. **蓝牙看不到的直接原因**：7035g 的 997 B args 里**既没有 `bluetooth=0` 也没有 `bluetooth=1`**（`payload-clean-seeded.img` 1002 B 的 args 里才有 `bluetooth=0`）。`package/BluetoothProbe.cpp:656` 在没有 `bluetooth=1` 时直接 `return`。第二个候选（7035i）= Wi-Fi 候选 + 追加 `bluetooth=1`（args 1009 B，≤ 1023）。先单独验 Wi-Fi，再上 BT。
4. **不需要重建 `userdata-root.img`**：上游的 root 镜像构建本来就不往 root 里装 supplicant（官方 `wifi-full-ci` 分支靠新增内核补丁 `uke-wifi-mounts.patch`，把 addon 的 `wifi-bin→/usr/libexec`、`xpc→/System/Library/xpc`、`daemons→/System/Library/LaunchDaemons` 做 union）；7035g 内核没有该补丁，所以走 Data `/Library/LaunchDaemons` + `sbin` union。重建 root 反而要重刷 17.6 GB（~6.3 min）、会覆盖 root+Data，且 7035g 没有 `data-reset=1`，Data 不会自动重建。

## 1. Wi-Fi 0 扫描的根因证据

### 1.1 运行时日志（7035e）

- `logs/clean-boot-7035e-only.log`：
  - `60.643862 UKE WIFI STATS: stage=14 scans=0 frames=0 beacons=0 bss=0 err=0 primary=present`
  - `64.149169 UKE WIFI NET: wifi-net: scan queued source scan-request state 1 freqs 3`
  - `80.646016` / `120.710345` … 每 20 s 仍 `scans=0 ... beacons=0 bss=0`
  - 全日志 `UKE WIFI AHB: control connect` = **0** 次；`UKE WIFI CTL:` = **0** 次。
  - `UKE WIFI DIAG: open error 2` 是 `WifiProbe.cpp:1088` 的 kernel 线程打不开 `/var/log/unixnu-wifi-diag.txt`（用户态诊断文件不存在），**不是** Wi-Fi 驱动错误。

### 1.2 代码链

- `drivers/Ath12kWifi/src/nw_cfg80211_control.c:28-34`：`nw_cfg80211_event_send()` 在 `owner` 为空时返回 `NW_CONTROL_NOT_READY`。
- `package/WifiAth11k.cpp:469-485`：`controlConnect()` 才设置 `owner`，日志 `UKE WIFI AHB: control connect entry unit …` → `control connect unit … session …`；调用者是 root 客户端 `unixnu-wpa_supplicant`（`drivers/Ath12kWifi/userspace/nw_control_client.c`）。
- `drivers/Ath12kWifi/src/nw_mainline.c:382-410`：`nw_wifi_scan_frequencies()` 仅设置 `ui.operation = NW_CONTROL_SCAN_REQUEST`；worker 在 `nw_mainline.c:687-735` 把该请求作为 `NW_CONTROL_SCAN_REQUEST` 事件发给控制客户端。
- `nw_mainline.c:245-253`：`scans++` 只在收到 `NW_CONTROL_SCAN_DONE` 时发生；没有 supplicant → 没有 SCAN 发起，也没有 SCAN_DONE。
- `package/WifiNet.cpp:586-614`：`request_scan()` 先 `__atomic_exchange_n(&gScanning, 1)`；只有 scan-done 事件才会清零。日志里只出现一次 `scan queued`，之后 `scans` 恒 0，正符合“第一次请求卡在 gScanning，后续请求全被吞”。

### 1.3 root 镜像与官方 full-wifi 路线

- root 镜像（WSL 挂载 `/mnt/rootimg`）：
  - `/usr/libexec` 无 `unixnu-wpa_supplicant`、无 `wifid`；有 Apple 的 `wifiFirmwareLoader`。
  - `/System/Library/xpc/launchd.plist` SHA-256 = `9cbf4c2c…`，无 `org.unixnu`；与 `wifi-userland` artifact 的 `stock/launchd.plist` 及 `xpc/cache-report.json` 的 `original_sha256` **完全一致**。
  - `/usr/sbin/sshd`、`/usr/libexec/sshd-keygen-wrapper` 存在；`/System/Library/LaunchDaemons/ssh.plist` 的 `Disabled=true`；无 `/etc/ssh`。
- 官方 `wifi-full-ci` 分支（不是 main）在 `patches/xnu/uke-wifi-mounts.patch` 里新增：
  - `/private/var/ngpu/wifi-bin` → `/usr/libexec`（union）
  - `/private/var/ngpu/xpc` → `/System/Library/xpc`（union）
  - `/private/var/ngpu/daemons` → `/System/Library/LaunchDaemons`
  - 并把 `wifi-only=1` 作为开关。该分支内核基于更老的 core（t1：`daafee3` 12-06），没有我们 7035g 的 12-30 clean 修复/GPU/Data 组合。
- **7035g 实际内核**（从 `payload-clean-addon-7035g.img` 解出；146,833,408 B，SHA-256 `949946a42a651741658fd212c69684a22c2a1f9305b0ddc85c20ebee8577e6a3`；注意与 `artifacts/uke128-clean/extracted/kernel.macho` `1068ce47…`、`build/images-16k-ufslog/.../kernel.macho` `5388016a…` 都不是同一份）字符串确认：
  - 有 `Library/%s` 路径映射、`owner Data: addon %s over %s` + `/private/var/ngpu/lib`→`/usr/lib`、`/private/var/ngpu/sbin`→`/usr/sbin`。
  - **没有** `unixnu-wpa_supplicant`、`etc/wifi`、`ngpu/daemons`、`ngpu/xpc`、`launchd.plist.sig`；`/usr/libexec/unixnu-wpa` 0 命中。
  - 有 `org.unixnu.wifi.control`、`qbt_geni_set_tx_cts`、`BlueTool`、`[bluetooth proc]`、`log-bluetooth`。
  - 因此 7035g 内核**只能**用 addon 的 `sbin/`、`lib/` union 与 Data `/Library/LaunchDaemons`，不能把文件塞进 `/usr/libexec` 或替换 `/System/Library/xpc/launchd.plist`。

### 1.4 为什么 Data `/Library/LaunchDaemons` 可行

- 更早的 clean boot 日志直接记录了 addon 安装、`sbin/lib` union 与 launchd 的先后顺序（`logs/clean-boot-1255.log:457-460`，`logs/clean-boot-union.log:485-486`）：
  `UKE GPU addon: stage=0 files=30 bytes=30 error=0` → `owner Data: GPU addon 30 files, 30 written, 0 same, 0 failed (0); GPUBundles stage 5, status 0, protected 36 (0)` → `owner Data: addon /private/var/ngpu/lib over /usr/lib: 0` → `owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0` → `load_init_program: attempting to load /sbin/launchd`。这同时证明：addon 文件（含 `Library/LaunchDaemons`）在 launchd 启动前已落到 Data，且 `sbin→/usr/sbin` union 实际挂载成功（status 0）。7035e 日志只是没包含这段（不是失败）；7035g 实际内核字符串与代码路径一致。
- 7035g 的 addon 已有 `Library/LaunchDaemons/org.unixnu.autologin-unlocked.plist`、`org.unixnu.dismiss-installer-progress.plist` 等 4 个文件（见 `tools/autologin-fix/README.md`，2026-12-31 15:44 实测进桌面）；这些文件在 7035g seed 里不存在（t2 核对 seed 0 命中），只可能由 addon `Library/` → Data `/Library` 写入并在启动时被 launchd 加载执行。
- 7035g 内核字符串 `Library/%s` + `macos-gpu-bundles.patch:99` 证实 `Library/` 直接写到 Data `/Library/`（`GPUBundles/`→`/Library/GPUBundles`）。
- `no-lc=1` 已在 args 中（launch constraints 关闭），对 launchd 启动自定义二进制有利。

## 2. 最小注入设计（addon + trustcache）

| addon entry | 运行时路径 | 说明 |
| --- | --- | --- |
| `sbin/unixnu-wpa_supplicant`（0755，792,960 B） | `/private/var/ngpu/sbin/…`，经 union 可见为 `/usr/sbin/unixnu-wpa_supplicant` | arm64e，仅链接 `/usr/lib/libSystem.B.dylib`；entitlement 仅 `com.apple.private.security.no-container`；`-Dsheng` 内置原生驱动 |
| `etc/wifi/wpa_supplicant.conf`（0644，67 B） | `/private/var/ngpu/etc/wifi/wpa_supplicant.conf` | 内容 `ap_scan=1`；网络由 native control channel 下发 |
| `Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist`（0644） | Data `/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` | Label `org.unixnu.wifi.supplicant`；`RunAtLoad`/`KeepAlive`/root/Interactive；`ProgramArguments[0]` 由 `/usr/libexec/unixnu-wpa_supplicant` 改为 **`/private/var/ngpu/sbin/unixnu-wpa_supplicant`**（直接路径，t3-seam review 推荐：不依赖尚未实测的 `/usr/sbin` union 挂载）；`-Dsheng -ien0 -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf -q`（t2 候选保留 artifact 的 `/var/log/unixnu-wifi.log` 重定向；t6 候选改用 `-q -s`，由 syslog 记录，二进制 usage 明确支持 `-s`）。若 launchd 拒绝该直接路径，再退回 `/bin/sh -c 'exec /private/var/ngpu/sbin/unixnu-wpa_supplicant …'`（t5 建议，`/bin/sh` 为 Apple 签名）或 `/usr/sbin/…` union 别名 |

**Trustcache**：base 451,556 B（4 段，seg3 11 条）→ 追加 supplicant CDHash `54313832c5dec7ecd33c58adaa7bfc96968abaae` 到 seg3，flags `02000000`，排序后 seg3 12 条，总 451,580 B，SHA-256 `382de5f6d0f03164a5aedceb29f02f81c390106b25548b1500d2ba3e91e977fc`（t4-invert 独立生成；t6 独立重建结果逐字节一致）。
- `02000000` 依据：现有 7035g trustcache 中 `sbin/BlueTool`（seg3 #7）、`sbin/bluetoothd`（seg3 #0）、`lib/QcaBTType0.dylib`、`bin/unixnu-absentd`、V2 插件均为 `02000000`，其中 bluetoothd/BlueTool 正是由 launchd 启动的 addon 二进制（上游 12-30 已验证 BT audio）。
- 官方 `build-wifi-trust.py` 给 supplicant 的 `[2,0,5,0]` 是给 **iPadOS 24A446** 的 `/usr/libexec` + merged xpc cache 路径（约束类别 5 = system service platform validation）；本方案在 macOS 27.3 走 Data `/Library/LaunchDaemons`，沿用本机已验证的类别 0；不需要 merged cache 的 CDHash，也就无需缓存签名/角色。
- supplicant 二进制：`wifi-userland` artifact（run **46415350456**，branch `wifi-userland-ci`，artifact **15376153898**，2026-11-30），792,960 B，SHA-256 `25bb6aa37d497f8c3bae2d88454800b406d3167d1b7a7418193724e4b864166e`，CDHash `54313832…`；与 12-30 驱动 `include/nw_control.h` 仅差两行新增 `AUTH_*` 属性（`NW_CONTROL_VERSION 1` 不变），wire 兼容。不要用 `ios27` 的 `357a2f7e…`（run 46283301179）。

## 3. 已就绪的离线候选（均未刷机）

主要由 t2-probe 构建并已通过 t3/t4/t6 交叉校验；t6 另建一份等价候选（仅 plist 调用方式不同）。

| 候选 | 内容 | payload SHA-256 | vendor_boot SHA-256 |
| --- | --- | --- | --- |
| **7035h（推荐先刷，t2 最终版：直接路径）** `artifacts/candidate-7035h/vendor_boot-clean-addon-7035h.img` | 7035g + 3 addon 文件 + supplicant trust；args 997 B 不变（无 BT） | `04047eb2c4e08aa898eef33a956878e1deed281c6a72da922569c02158ab51dd` | `b4e88a856e848175d74295b1d65acb15c6debbdc6056481d95f88f76a0e43bcc` |
| **7035i（第二步 BT，t2 最终版）** `artifacts/candidate-7035h/vendor_boot-clean-addon-7035i.img` | 7035h + ` bluetooth=1`（args 1009 B），其余逐字节相同 | `ce2bd8b2…`（见 candidate-report；未在此表列全） | `d342141c9b4c085582c1d568f11c96b3167c2ea96a8855cc8fd5ee337ae944c9` |
| 7035h-spine（t6 备选，直接路径，`-q -s`，无 `/var/log` 重定向）`artifacts/candidate-7035h-spine/vendor_boot-7035h-spine.img` | 同 7035h 设计，plist 用 `-q -s` | `ce2204e2e53a2c2f0c8f2a9fe68a59e5644918b2608f6d320a165a7aada0a3f2` | `f84323a9e591bfc3987313c874f07453cb495a7cd952a29b9257af5ef0e6164b` |
| 7035i-spine（t6 备选 + BT，直接路径）`artifacts/candidate-7035i-spine/vendor_boot-7035i-spine.img` | 7035h-spine + `bluetooth=1`（1009 B） | `271dc0abe31a854ea7a9ca59e70578eaff195b8c6cf44af3fd9d81219720a038` | `0e0246e34e36bdd2802dbe7182e8c7b2d43a9dc43c9f6d2f7460f85bc516f907` |

- 7035g 基线：payload `ecaa9ed6…`，vendor_boot `1872606e…`。
- 所有候选均只改 addon+trustcache（7035i 额外只改 TOML args）；kernel.lzma、ADT、scratch-data.img（Data seed SHA `f446d4d1…`）、vroot、crypto-hmac、stock vendor_boot 的 DTB/table/bootconfig/vbmeta 不变。7035g 可由 stock vendor_boot 逐字节重建（t2 验证）。
- t6 的校验脚本：`artifacts/validate_candidate_t6.py`（两候选均通过：args/新增 3 文件/权限/trustcache 结构/哈希）。
- 候选 README（t2）：`artifacts/candidate-7035h/README.md`；flash/rollback 脚本在同一目录（`flash-candidate-7035h.ps1`、`rollback-7035g.ps1`）。

## 4. 执行顺序（推荐）

0. **前提**：刷之前用 `fastboot getvar battery-soc-ok`、`battery-voltage` 确认电量；槽位 a；备份 7035g 的 `vendor_boot-clean-addon-7035g.img`（已有）。
1. **仅 Wi-Fi**：`fastboot flash vendor_boot_a <…>\candidate-7035h\vendor_boot-clean-addon-7035h.img` → `fastboot set_active a` → `fastboot reboot`。不刷 boot_a/userdata。
2. 等待 3–5 分钟进桌面（正常应保持 7035g 的桌面/触摸/自动登录；如果黑屏/卡死，直接按回退）。
3. **读回与判据**（`logs/` 里的 `ukelog-latest.bin` 用 `tools\decode-ukelog.py` 解码，或现有 readback 脚本）：
   - `owner Data: GPU addon 37 files ...`；若走 union 别名则还应有 `owner Data: addon /private/var/ngpu/sbin over /usr/sbin: 0`（直接路径不依赖它）；
   - `UKE WIFI AHB: control connect entry unit 0` → `control connect unit 0 session …`（**此前 0 次**）；
   - `UKE WIFI CTL: receive session …`（首个常见 `op 1` = INFO）/ `UKE WIFI CTL: send ...`；
   - `UKE WIFI STATS: ... scans>0 ... bss>0 ...`；**`beacons` 字段是退役计数，保持 0 不代表失败**（`nw_mainline.c:188` 只写 `bss_seen`，没有 `beacons++`）；`UKE WIFI DIAG: open error 2` 也会持续出现（只是 `/var/log/unixnu-wifi-diag.txt` 不存在）；
   - `wifi-net: scan result N: … MHz, … dBm`（`WifiNet.cpp:821`）逐条出现；
   - GUI：Wi-Fi 列表出现热点；连接 WPA2 网络（可先关/开一次 Wi-Fi）；然后 Safari/设置可上网、`ifconfig en0` 有 IPv4（DHCP）。
4. **失败分流**：
   - 没有 `control connect entry`：job 未启动。查 `owner Data: GPU addon 37 files …` 与 Data `/Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist` 是否写入；若 launchd 拒绝 `/private/var/ngpu/sbin/...` 直接路径，回退 1）plist 用 `/bin/sh -c 'exec /private/var/ngpu/sbin/unixnu-wpa_supplicant -Dsheng -ien0 -c/private/var/ngpu/etc/wifi/wpa_supplicant.conf -q'`（`/bin/sh` Apple 签名，shell 脚本本身不需 trustcache）；回退 2）`/usr/sbin/unixnu-wpa_supplicant` union 别名（同一 addon/trustcache，仅重打 plist/payload）。SSH/串口可用后 `launchctl print system/org.unixnu.wifi.supplicant`。
   - 有 `control connect entry` 但 `attach failed`：记录完整 `UKE WIFI AHB: control …` / `UKE WIFI CTL:` 行（ABI/权限问题，不是 launchd）。
   - 首轮仍无列表但出现了 control/CTL 行：关/开一次 Wi-Fi（上游已知冷启动时序）；再读 `scans/beacons`。
5. **回退（Wi-Fi）**：`fastboot flash vendor_boot_a D:\mipad\build\images-clean\vendor_boot-clean-addon-7035g.img` → `fastboot set_active a` → `fastboot reboot`。boot_a、userdata、Data 均未动，回退即恢复 7035g 桌面；7035g 的 `data-persist=2` 保留 Data。若候选 boot 卡住，长按进 fastboot 后同样回退。
6. **第二步 BT（Wi-Fi 确认正常后）**：刷 `candidate-7035h\vendor_boot-clean-addon-7035i.img`（或 7035i-spine）。预期新增：
   - `[bluetooth] power=1 state=… error=0 baud=… soc=… rom=… firmware=…`（或诊断 error 行）；
   - `[bluetooth proc] bluetoothd=<pid> starts=… BlueTool=<pid> starts=…`；
   - 蓝牙图标/设置出现、可配对/音频输出（上游 README 称 12-30 已硬件验证）。
   - 若卡死/黑屏：回退到 7035h 或 7035g（vendor_boot_a）。`bluetooth=1` 下 `BluetoothProbe` 仅在 addon stage≥1 且 Wi-Fi stage≥13 后才上电，不阻塞早期启动；12-19 硬死机是 12-28 `3a36fdf896` 之前的旧内核，7035g 实际内核已含 `qbt_geni_set_tx_cts` 等修复符号。
7. **SSH（可选，不用重建 root）**：
   - root 有 `sshd`/`sshd-keygen-wrapper`/`ssh.plist`，但 `Disabled=true`、无 host keys、无 authorized_keys。
   - 最简：在平板 Terminal 执行 `sudo launchctl enable system/com.openssh.sshd; sudo launchctl bootstrap system /System/Library/LaunchDaemons/ssh.plist`（或 `sudo systemsetup -setremotelogin on`），随后 PC：`ssh uke@<平板IP>`（seed 账号 `uke`，密码 `uke1234`；建议尽快换密码/加公钥）。也可仿照上游 autologin addon 加一个 `Library/LaunchDaemons` job+脚本自动 enable 并写 `~/.ssh/authorized_keys`（脚本无需 trustcache）。SSH 依赖 Wi-Fi DHCP 成功；纯本地 7035g 无 Wi-Fi 时无法网络可达。

## 5. 蓝牙参数事实与限制

- 7035g args = **997 B**，token 里无 `bluetooth`；`clean-seeded`（1002 B）才有 `bluetooth=0`。`BluetoothProbe.cpp:656`：`if(!PE_parse_boot_argn("bluetooth",&enabled,sizeof(enabled)) || !enabled)return;` → 蓝牙完全未启动；addon 里的 BT 用户态/固件/trust 条目都在但没有内核 probe。
- 加 `bluetooth=1` → **1009 B**。DarwinBoot r16：`CommandLine[1024]`，`Index >= sizeof(CommandLine)-1` 拒绝（`DarwinBoot_r16-uke.c:1093,1134`），1009 可接受；但上游 `scripts/unixnu/payload.py:38-40` 的 `check_args()` 硬限制 1000 B，所以**不能**用 `unixnu payload` 重新生成 1009 B 的 TOML，只能像候选这样直接改 payload 里的 `unixnu.toml`（或删掉别的 token 腾出 9 B）。`log-bluetooth=2` 会到 1025 B，需要先删至少 2 B 才能加（当前未加）。
- 7035g 实际内核含 `qbt_geni_set_tx_cts`（2 处）、`BlueTool`、`[bluetooth proc]`、`log-bluetooth`、`bt-rails`；`drivers/QcaBluetooth` 源码含 `skip_rx_break` 与 `qbt_geni_set_tx_cts`，与 12-28 修复及上游 12-30“BT audio hardware-verified”描述一致。风险仍是本机/本 payload 首次实测：BT 上电（WCN6750 共享 PMIC/时钟）可能影响稳定性；回退只需 vendor_boot_a。

## 6. 重建 root 的评估（不推荐，仅备查）

- root 镜像 17,603,493,888 B（SHNGROOT v2；OS/SystemOS/App 窗口 + 三个 vroot 对象），由 fork workflow `build-uke-userdata-root`（`build-userdata-root.yml`，core pin `1b9e53a2`）在 macos-26 上构建，约 45 min；artifact `uke-userdata-root` id 17840525246（run 51759333113，保留 7 天，已过期风险）。
- 该流程只从 IPSW 拼 OS/SystemOS 镜像 + 重建 vroot/signed header，**没有 Wi-Fi 用户态步骤**；重跑不会加入 `unixnu-wpa_supplicant`。要走官方 `launchd cache + /usr/libexec` 方案，必须同时改 `build-userdata-root-img.py`（在生成 vroot 之前把 supplicant 写进 `/usr/libexec`、把 merged cache+sig 写进 `/System/Library/xpc`）并重签与 vroot 关联的摘要——复杂且没有现成脚本。
- 刷 root：`fastboot -S 256M flash userdata userdata-root.img`，实测 57 个 sparse 块、377–384 s；覆盖整个 userdata（root+Data）。7035g args 无 `data-reset=1`，不会自动重建 87 GiB Data seed（`scratch-data.img` 仍在 payload 中，需临时 `data-reset=1` 的 payload 或重新 seed），会丢失现有自动登录/用户数据。**因此不要为 Wi-Fi 重建 root。**

## 7. 其他缺失 userland / 结论

- 7035g 所需：`unixnu-absentd` 已在 addon（trust seg3，`exec-stand-in` 从 `/private/var/ngpu/bin` 运行）；`unixnu-wpa_supplicant` 缺（本方案补）；`wifid` 不在 root，但 `airportd` 在驱动 Apple80211 扫描，不需要 `wifid`。
- SSH 见 §4.7。动态岛/NPU 等与本次无关。
- 假设与未验证项（明确标注）：
  - **已证实**：扫描 0 与缺 supplicant 的因果链；7035g 内核的 addon 路由/无 libexec-xpc overlay；数据镜像与 baseline 哈希；trustcache 结构与现有 launchd 启动二进制 flags；root 镜像内 sshd/ssh.plist 状态；`bluetooth=1` 门控与 1009 B 限制。
  - **推断/待实测**：launchd 会加载 Data `/Library/LaunchDaemons` 的 supplicant job 并以类别 0 trust 通过 AMFI（有 autologin/blue­toothd 先例，但 supplicant 本身未在本机跑过）；直接路径 `/private/var/ngpu/sbin/...` 可被 launchd 执行（`unixnu-absentd` 从同目录树执行是 kernel exec-stand-in，不是 launchd 先例；首选直接路径，失败则 `/bin/sh` wrapper 或 `/usr/sbin` union —— 后者的 union 挂载已由 clean-boot-1255/union 日志证明 status 0）；supplicant Nov-28 二进制与 12-30 驱动握手成功（wire ABI 只增属性）；首轮 Wi-Fi 列表/关联/DHCP 与 BT 上电在 7035g 组合上均**尚未实测**。所有候选 **未刷机**。

## 8. 产物索引

- 候选（t2，主推）：`artifacts/candidate-7035h/`（payload/vendor_boot 7035h、7035i、README、flash/rollback ps1、checks、staged 文件）
- t6 等价候选：`artifacts/candidate-7035h-spine/`、`artifacts/candidate-7035i-spine/`、`artifacts/build_candidate_t6.py`、`artifacts/validate_candidate_t6.py`
- trustcache：`artifacts/kernel.macho.trustcache.with-supplicant`（= 我们独立重建结果）
- 7035g 实际内核：`artifacts/kernel-7035g.macho`（SHA-256 `949946a4…`，由 `kern_from_payload_t6.py` 从 payload 解出）
- 证据来源：`logs/clean-boot-7035e-only.log`、`payload-clean-addon-7035g.img`、`/mnt/rootimg`（WSL）、`artifacts/t1-scout/uke-wifi-mounts.patch`、`artifacts/wifi-upstream/userland/`、`gh-repos/UniXNU-uke-macOS` 源码、上游 `tmp-wifisrc` core 克隆。
