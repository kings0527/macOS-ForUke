# 1420：会话服务出现，登录依赖继续推进

1408成果已推送`220abfc`。同一1387的两小时采样及两份针对实际服务的只读观察
已完成，Dock412、SystemUIServer424及标记可见的Dock原生窗口已经出现。最新
17:27:50画面仍为Logo／进度条；完整桌面、Finder／Terminal窗口和应用输入未验收。

## 实际观察及独立接收

| 观察 | 进程链记录（含影子） | 窗口表 | onscreen数组 | 独立缓存锚点／代码点 |
|---|---:|---:|---:|---:|
| 原定两小时 | 158 | 6 | 1 | 3／222 |
| 安装依赖观察1412 | 173 | 8 | 3 | 6／256 |
| 认证依赖观察1414 | 213 | 10 | 4 | 6／1623 |

三份观察均退出0；报告／retention reference摘要、同owner及完整memfd／QEMU
绑定核验通过。每份10项挂载字段复读和27段WindowServer原始函数重新核验通过。
所选缓存锚点为各进程本次新独立匹配，代码点与所选原始缓存字节摘要再次比较；
并非整个共享缓存内容认证，也不是CPU当前PC或完整unwind证明。

两小时原生WindowServer为253／10条保存线程、loginwindow169／5条。窗口表有6条
记录，onscreen数组1条；尚无普通应用归属。loginwindow主线程保存链涉及
IASBootTimeInstallManager的`queuedPackagesReturningError:`及同步XPC查询。

随后1412按完整新进程链选取bootinstalld309、softwareupdated112／310的精确PID，
沿原始inspector的`--thread-pid`入口读取，没有修改冻结源码或绕过CLI限制。
bootinstalld保存到NSRunLoop服务循环；loginwindow主线程链已转为登录钥匙串
读取，另有目录服务密码校验等待。旧IAS保存链不证明安装队列永久卡住。

1414选取securityd135、opendirectoryd172、authd211，并继续读取launchd、loginwindow
及WindowServer。loginwindow主线程保存链进一步涉及AppKit事件循环中的
`__spawn_via_launchd`路径；目录服务有PBKDF2／SHA-512保存调用链，包括所选
`_AccelerateCrypto_SHA512_compress_hwassist`代码点。该事实不证明认证已返回或
所有处理器版本均支持相同路径；1298的处理器依赖验证边界继续保持。

1414报告中有Dock412、SystemUIServer424；原生窗口表及onscreen数组均找到标记
可见的Dock记录。没有Finder或Terminal。额外launchd431在解析时用户映射变化，
它的缓存解析部分保持不可用；其他6个所选进程各自核验，未把其错误写成通过。

独立接收1417沿用了旧阶段“这些应用服务都不存在”的断言，因实际已出现Dock／
SystemUIServer而失败。旧脚本和journal保留；1419改为明确核对实际PID／名称及
Dock窗口记录，并重新核对原始字节，普通应用窗口及GUI／输入验收仍为false。
这次接收修正未重启Guest、重复采样或发送输入。

## 最新画面与后续

真实guardian的17:27:50帧为1440×1080 Logo／进度条；PNG与原PPM逐RGB字节一致，
已更新`/home/planck/xhyper-macos-latest.png`。15:51:53帧也另行保留。此前1356
Finder截图仍为单独文件，两代画面不混用。原生Dock窗口元数据与Logo截图并存，
不能只凭其中一项就宣布完整桌面已经启动。

原QEMU、guardian和独立RAM holder继续运行，5小时采样仍按原cont起18:03执行，
原截止19:03:11保持。单Guest／单vCPU、无FEAT_NV、静态分区／隔离、时钟及资源
预算未变；没有重放旧Return或提交普通输入。项目盘约8GiB，保留终止后的6GiB
RAM导出和1GiB余量准入。下一步接收五小时状态，取得可交互桌面后验证应用
窗口与应用内输入。原生NOR完整集合与实际介质匹配的1408结论保持其观察范围，
不提升为后续重启持久性或整机快照。

[真实服务观察、独立核验、接收失败及截图证据](../macos/portable-el1/evidence/2026-11-23-session-services-login-progress/manifest.json)。

[原生NOR控制器绑定与完整集合](1408-2026-11-23-native-nor-controller-bound.md)。
