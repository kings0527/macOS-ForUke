# 电池充电上限守护（com.uke.charge-limit / org.unixnu.charge-limit）

来源：`uke-productivity-audio-camera-battery-perf` 的 T1/T2/T3 结论。2026-12-31 已通过 SSH 安装到 7035l 的 Data 卷；**重启后行为因 ADSP 已死尚未验证**。

## 文件

| 文件 | 安装到设备的位置 | 说明 |
| --- | --- | --- |
| `uke-charge-limit.sh` | `/usr/local/sbin/uke-charge-limit.sh` (0755) | 读取配置、等 ADSP 电池快照新鲜（最多 45×2=90 s）、写 `kern.unixnu_charge_limit` |
| `org.unixnu.charge-limit.prefs.plist` | `/Library/Preferences/org.unixnu.charge-limit.plist` (0644) | `LimitPct`：0=关闭限制；60–100=上限；当前应设为 **80**（默认模板为 100） |
| `org.unixnu.charge-limit.plist` | `/Library/LaunchDaemons/org.unixnu.charge-limit.plist` (0644) | LaunchDaemon：RunAtLoad + StartInterval 120 s |

脚本与日志：
- 运行日志：`/Users/Shared/uke-charge-limit.log`
- 内核接口：`sysctl kern.unixnu_charge_limit`（`0` 关闭；`60..100` 上限；`100` 满电停微充；2% 回差）
- 电池快照：`ioreg -l -w0 -c IOPMPowerSource | grep -E 'BatteryDataStale|ChargeLimitPct|ErrorCondition'`

## 安装 / 更新

```sh
sudo install -m 755 uke-charge-limit.sh /usr/local/sbin/uke-charge-limit.sh
# 选择上限：80 表示充到 80% 后停充并旁路供电；要关闭限制写 0
sudo install -m 644 org.unixnu.charge-limit.prefs.plist /Library/Preferences/org.unixnu.charge-limit.plist
sudo /usr/libexec/PlistBuddy -c 'Set :LimitPct 80' /Library/Preferences/org.unixnu.charge-limit.plist
sudo install -m 644 org.unixnu.charge-limit.plist /Library/LaunchDaemons/org.unixnu.charge-limit.plist
sudo launchctl bootout system/org.unixnu.charge-limit 2>/dev/null || true
sudo launchctl bootstrap system /Library/LaunchDaemons/org.unixnu.charge-limit.plist
sudo launchctl kickstart -k system/org.unixnu.charge-limit
```

注意：**不要**把 `LimitPct` 设成 1–59（脚本会夹到 60）。`LimitPct=0` 是“关闭限制/正常充电”，不是“停充”。

## 为什么需要轮询守护

内核 `package/ShengBattery.cpp`：
- 启动时把 `kern.unixnu_charge_limit` 下发给 ADSP；
- ADSP 断线重连、generation 变化时 `sheng_battmgr_init()` 会把内部 `charge_limit_pct` 清 0，但**没有重新下发** `set_charge_limit()`（`channelLost` 分支有，`up && !wasUp` 分支没有）；
- 通道断开期间的 sysctl 写入会被置 dirty 后丢弃（`ShengBattery.cpp:846` 附近）。

因此用 LaunchDaemon 每 120 s 重写一次 sysctl；ADSP 存活时（`uke-sensors=0` 或补齐 `uke-sensors.pack`）才能真正生效。长期修复应在内核重连分支补 `sheng_battmgr_set_charge_limit(&sel, gChargeLimitPct)`，见 `research/fields/.../t2-probe-report.md` §3.2 与 7035m/n 的 `uke-sensors=0`。

## 2026-12-31 设备上的状态（待验证）

- 已在 7035l 上安装并设置 `LimitPct=80`；当时 ADSP 已在 ~278 s 死亡，`BatteryDataStale=Yes`，日志中守护会记录 “ADSP battery snapshot still stale” 并把值写入 sysctl，但内核会丢弃直到 ADSP 重启。
- 7035n 启动后预期：`sysctl kern.unixnu_charge_limit` = 80；`ioreg -rc ShengBattery | grep ChargeLimitPct` = 80；`SmartChgRaw=0`（未到 80% 前）；`BatteryDataStale` 消失；`/Users/Shared/uke-charge-limit.log` 出现 `applied limit=80 ... stale=0`。
- 到 80% 后预期：`SmartChgRaw=1`、`IsCharging=No`、`ExternalConnected=Yes`（旁路供电）。若 `ChargeLimitPct` 又回 0，说明命中重连 bug，下一轮（≤120 s）应恢复 80。
- 定位服务曾在同一轮通过 Data ByHost plist + 重启 `locationd` 打开；命令未留存，重建脚本见 `tools/enable-location-best-effort.sh`（未跨重启验证）。
