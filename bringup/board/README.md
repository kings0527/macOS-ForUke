# Board topics（2026-12-31 快照）

本目录是 `D:\mipad\.pi-board\topics\*.board.md` 的原始副本，共 6 个 topic；`.jsonl` 事件流未复制（board.md 已含渲染后的全部 notes）。Board 在本会话结束时**未统一 close/converge**，所以下面标明每个 topic 的状态与遗留问题；接手后可在原主机用 Board 工具继续，或直接把结论补进 `docs/HANDOFF-2026-12-31.md` / knowledge。

| topic | 主题 | 状态 / 遗留 |
| --- | --- | --- |
| `flux-1798449249942` | 自编 boot 被 AVB 拒绝 → 解锁/AVB footer | **已收敛**（#2 convergence）：解锁 orange 下 `OK_NOT_SIGNED` 非致命；自编 boot 必须带 AVB footer 和 stock `os_version`/fingerprint/security_patch props |
| `uke-16k-first-boot-r16-loader` | 16K 首启、UEFI loader、r16 UEFI | 已形成 r16 UEFI + props 方案（`boot-props-avb-16k-r16.img`）；当前 boot_a 使用它 |
| `uke-autologin-progress-stuck` | 自动登录 / Installer Progress 卡幕 | 已修复（7035g 起，addon 中 autologin unlock + dismiss 脚本）；当前 7035l 自动进桌面 |
| `uke-macos-gpu-loader` | GPU loader / NativeMetal / union | 已修复：`gpu-bundle-system=0` + V2 addon；WindowServer 正常、AMFI core dump 0 |
| `uke-productivity-audio-camera-battery-perf` | 音频、电池、摄像头、性能、触摸延迟 | **进行中**：根因/候选 7035m、7035n 已明确；需刷 7035n 验证音频、ADSP/电池遥测、touch-hid=2 的 1 秒延迟；摄像头确认不支持；设计变更待做 |
| `uke-wifi-bt-userland` | Wi-Fi supplicant、Bluetooth、root 用户态 | Wi-Fi/BT 可用；Auto-Join 重启不稳定（上游缺 event 55）；root 用户态是 stock 12-25 26C5035r（无 unixnu 组件、无 python3、`/` 96% 满） |

## 建议接手顺序

1. 先读 `../docs/HANDOFF-2026-12-31.md`（或仓库 `docs/HANDOFF-2026-12-31.md`）。
2. 读 `uke-productivity-audio-camera-battery-perf.board.md` 的末尾 digest（音频/电池/性能/触摸总结）和 `../research/fields/...-productivity.../artifacts/t1-audio-battery-report.md`、`t2-probe-report.md`。
3. 设备充好电后刷 7035n，按 HANDOFF §6 的验收清单逐项验证，并把结果写回 Board/worklog/knowledge。

> 部分 Board 内容是 Flux 子代理的实时 echo，包含未验证假设（例如早期 keychain 猜测）；最终结论以 HANDOFF + knowledge 为准。
