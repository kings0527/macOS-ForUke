# 1833：Terminal普通启动输入与桌面服务依赖核准

1817已提交推送`48e38b0bcadb3ed3ecede5b724692da11e7e2a7a`，1824另查远端／HEAD一致，
138份原修改与当前／未来各172份冻结工具字节保持。

## 当前普通启动输入

08:07:01的display44实际显示Terminal选中与提示，1440×1080、101666非黑像素，RGB
`1b487f77ddadab2b704e5a666d4593b019fc91767b9b871f0c8cbeacaa38bc38`，已导出、核像素并打开。
据该已审阅画面，1820向原唯一guardian投递一次独立ID的平衡Return，间隔1000ms；
原guardian两步确认、无错误或cleanup。没有第二QMP、重复Control-F3／导航或应用命令。

1822从当前绑定RAM重查，原生键盘used=consumed24、客户端event_count12／drop0，
head=tail768、open_state1、报告全零，包含registry／GPU在内的所读字段复读稳定。
鼠标仍0。输入消费不等于应用启动；08:12:04的display45只有Dock，Terminal提示已消失，
RGB `e1234245cd5d9668b8add6017ed668aa36666337fc98b2058d7169a907204513`。

## 当前应用启动服务观察及独立接收

1823首次观察选择7个明确服务PID，再加loginwindow及WindowServer，共9个线程进程，
实际缓存解析器拒绝超过MAX_PROCESSES=8。wrapper与child均实际exit1／缺席，失败stderr、
state、discovery与脚本保留；1825接收器仅准备、未执行，不能当作通过。没有重启Guest或重放输入。

1826为新的明确只读观察，选择7个服务PID加WindowServer，保留8进程限制和原冻结工具。
实际正常exit0，1827另进程重核原启动／新零RAM／制品与资源绑定、10挂载及原始代码：
8个cache锚点、1992处代码、27窗口函数通过；67点未解析保留。原254／新253是全局进程
记录数，不能当活动数量。当前9条窗口／3条onscreen，没有验收Terminal窗口。

| 当前进程／TID | 已匹配原始代码的保存链 | 证明边界 |
|---|---|---|
| Dock424／5019 | LSAgentSetConnection／LSAgentGetConnection、canInvokeLocally、LSOpenURLs与LSOpenFromURLSpec | 保存位置进入打开流程，不是精确请求URL、实际peer或调用成功 |
| SystemUIServer435／4980 | CFPBXPCSendMessageWithReplySync、CFPasteboardSetupInstance、NSPasteboard与NSApplication initialize | 保存的同步等待链，不证明pboard就是已核接收者 |
| Finder439／5015 | 同一剪贴板创建及NSApplication初始化链 | 不证明永久等待或唯一阻塞原因 |
| lsd198／3470 | mapBundleIdentifiers:orMachOUUIDs、CSStore枚举 | 未核查询参数或回复结果 |
| lsd402／4846 | CSStore mutableCopy、LSDatabaseRemap | 不推断数据库损坏或需要删除 |

独立重读所选task挂起计数为0，所选线程未观察到自身挂起谓词；不据此强制resume。
1829另将Dock／Finder主程序匹配同一安装根快照提取收据，分别唯一128字节arm64e代码锚，
Dock50／Finder10处64字节原始／live代码相等。最近符号与LC_FUNCTION_STARTS边界分开保留，
不把剥离符号中的__mh_execute_header当具体函数。

## 进一步核查真实桌面依赖

1830由上述实际保存链触发，分别选择securityd135、trustd179／337／432、pboard401、
sharedfilelistd428，并加WindowServer；没有读取剪贴板内容、XPC payload、口令、变量原值或Apple代码原文。
实际正常结束，1831另一进程核启动／RAM／原始代码、窗口／挂载与所选状态：
7锚点、1342处cache代码通过，15点未解析保留，窗口函数27个。
pboard401／4092保存链包含_CFGeneralPasteboardStore handleCreate／notifyBiomeOfChange、
BMStream source／BMStoreSource／BMSegmentManager，BMFileManager createDirectory与_BMXPCFileManager fileHandleForFileAtPath的同步回复等待。sharedfilelistd428／4946保存链包含SecTrust与代码有效性检查；
securityd135／980保存链仍在au_sdev_read_aia读取。这里没有读取实际文件路径或剪贴板内容。
由此下一步选择实际biomed244、BiomeAgent404与dirhelper160观察其初始化条件；
不是已核IPC对端或可以删除数据库／绕过信任的依据。
逐线程已匹配标签另见desktop-frontier1832.json。它们仅表示这些服务当时的保存调用位置，
尚未建立实际IPC对端、请求／回复完整关联或唯一根因，也没有把它们标为不可解决外部阻塞。

当前原10:27:46截止、单Guest／单vCPU／静态vCPU:pCPU=1:1、40%／原内存限额及唯一guardian不变。
09:27:46五小时观察3499366／ticks183638030仍活着；优化1760与1787启动入口未执行。
下一步核这些服务当前初始化条件及应用窗口，保留原截止；原正常终态和完整RAM归档／释放交接后，
再实际启动已准备的优化驱动候选。完整桌面、普通应用输入与真实重启持久性继续待验。

## 证据与逐行说明

[证据目录](../macos/portable-el1/evidence/2026-11-24-terminal-launch-dependencies/)保留失败／成功观察、
请求／响应、实际unit日志、主程序核对及独立接收。manifest绑定来源／保存SHA，gzip无损。
没有Apple原始代码、RAM、磁盘、NOR、变量原值或凭据进入Git；本轮未修改生产或测试源。

| 位置 | 内容 | 说明 |
|---|---|---|
| 路线新 | <code>## 当前：1833，Terminal启动输入已消费，桌面服务依赖实物核准</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>(空行)</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>1817已推送`48e38b0`，另查远端一致。08:07:01实际画面确认Terminal选中，随后仅投递一次Return；</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>原guardian两步确认，1822原生队列24／客户端12／drop0、报告全零，整份观察字段复读稳定。</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>08:12:04画面仍只有Dock。1826／1827核8锚点、1992处cache代码、27窗口函数与10挂载，</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>67点未解析保留；9条窗口／3条onscreen，尚未取得Terminal进程或应用窗口。</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>Dock424／TID5019保存调用链包含LSAgent／LSOpen流程，Finder439／TID5015及SystemUIServer435／TID4980包含剪贴板同步回复等待；</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>两份lsd分别涉及应用标识查询与数据库复制。1829另核同快照Dock／Finder主程序，60处代码相等。</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>1830／1831进一步实查pboard401、sharedfilelistd428、securityd135及3份trustd，</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>7锚点／1342处代码独立接收，未解析15点保留；保存链与实际IPC peer／回复完成分开验收。</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>首次1823因9个线程进程超过既有8个上限而终止；失败与实际终态保留，后续观察保留上限／冻结源。</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>当前单Guest／单vCPU／静态1:1、原10:27:46截止和唯一guardian保持，09:27观察活着；优化1760未启动。</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>见[1833普通启动输入与桌面依赖范围](../../commit_doc/1833-2026-11-24-terminal-launch-and-desktop-dependencies.md)。</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>(空行)</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线删 | <code>## 当前：1817，当前25MHz实例已显示Dock，普通键盘产生可见焦点</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
| 路线新 | <code>### 1817：当前25MHz实例已显示Dock，普通键盘产生可见焦点</code> | 当前启动输入、服务实证与未完成范围；保持原资源／隔离约束 |
