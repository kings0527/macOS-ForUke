# 1438：Dock像素和键盘聚焦已验证，Finder进程出现

1420成果已推送`02e5042`。同一1387在北京时间17:32实际呈现Dock，17:39经原
guardian交付一次新Ctrl-F3后，17:43画面显示Finder图标选中及名称提示。首个
普通键盘操作已有可见响应；完整桌面、普通应用窗口和应用内输入仍未验收。

## 实际画面与输入

17:37截图为1440×1080黑背景及底部Dock，RGB摘要
`3812020b4059dd46786b4ba5e834e532e3e9e434d10a7a3611cfcf5d3ce400e8`。
截图与原PPM逐RGB字节一致。17:39:40新Ctrl-F3的4个事件分别确认，按下与释放
均在同批完成；17:43帧出现Finder选中和提示，不能把该结果升级为应用输入通过。

随后尝试通过Dock输入`term`选择Terminal。1429、1430、1433三份请求均因
实际画面与已看帧不一致而在发送前拒绝，原始回执确认没有尝试交付任何事件。
其独立原图比较差异全部位于左上角20×20忙碌指针区域；整帧摘要检查保持。
每次先读取明确拒绝结果、重新查看画面，再手工交付新ID；没有自动重试。
1435在17:48:18通过原检查，8个按下／释放事件全部确认，只有这一份`term`
实际交付。即时after及17:53:06画面仍为Finder选中，尚未确认Terminal选中，没有发送Return。
随后1441提交新的8步右方向导航，也因画面变化在发送前拒绝，未交付方向键。

Ctrl-F3及`term`分别独立复核请求、processed文件、同owner回执、每步确认和原始
PPM摘要；三次拒绝明确不计作输入。发送成功不证明Guest消费全部字符或应用启动。
旧1032 Return没有重放。所有输入均经原guardian邮箱，没有第二个QMP连接。

## Finder和实际会话依赖

只读观察1426退出0，独立接收1434重新核验原始缓存代码和保留引用通过：

| 项目 | 本次观察 |
|---|---:|
| 进程链记录，含影子 | 263 |
| 原生窗口表 | 10 |
| visible数组原始条目／排除条目／onscreen计数 | 3／1／2 |
| 挂载字段完整复读 | 10 |
| 各进程独立缓存锚点／保存代码点 | 6／2308 |
| WindowServer原始函数 | 27 |

实际服务为Dock412、SystemUIServer424、Finder429；本次仍无Terminal。Finder有
18条保存线程，原生窗口表没有其归属窗口。Dock有标记可见的原生窗口；该元数据
与实际Dock像素分别核验。完整memfd／QEMU绑定及两端owner相等，所有选中缓存
记录均没有unresolved；缓存代码匹配不证明整个cache认证或CPU当前执行位置。

Finder首条保存线程涉及`NSApplication finishLaunching`中的同步
`__send_to_talagent`；loginwindow进入热键焦点注册路径，SystemUIServer保存链
涉及输入源缓存初始化。WindowServer首条保存线程在
`MTLCommandBuffer waitUntilCompleted`及表面建立／合成路径，Dock首条在事务
提交。上述是同次只读保存状态，不足以判定永久等待、唯一卡因或所有线程状态。
后续1436针对实际launchservicesd132、hidd219、WindowManager409、talagentd410
的只读观察退出0，1442独立接收通过：267条进程链记录、10条窗口、原始数组3条／
排除1条／onscreen2条，7个独立锚点和1652个保存代码点、27段窗口函数复核通过。
talagentd首条线程保存链涉及登录钥匙串的`SecKeychainItemCopyAttributesAndData`
和SecurityServer解密等待；hidd及WindowManager首条在CFRunLoop服务循环。
没有发现Terminal或Finder归属窗口，也未证明钥匙串返回或这些等待的因果关系。
观察没有重启Guest或重复已完成的1426。

1431接收器误把onscreen计数当成visible数组长度；1432又未在归属查询中跳过
已排除的条目，分别触发断言和KeyError。失败脚本／journal保留。1434按原始
inspector语义核对排除窗口指针、3条数组和2条计数，原始字节复核通过；这些是
接收器错误，不是Guest重启或窗口报告失效。

## 后续与保持条件

继续查看已交付`term`之后的真实画面，确认Terminal被选中才交付一次新的Return，
再用应用进程、归属窗口、实际像素及应用内输出验收。当前没有Terminal窗口或
应用内输入通过证据，桌面仍为黑背景／Dock，Finder菜单栏尚未确认。

原QEMU3418189／start_ticks177139970、guardian3418095和独立RAM holder继续运行。
原1393的五小时采样仍按18:03执行，原19:03:11截止不变。单Guest／单vCPU、
无FEAT_NV、静态分区／隔离、时钟及原资源配额保持；新观察器为25% CPU、1GiB、
swap0、nice19，只读且不连接QMP。当前截图继续发布到
`/home/planck/xhyper-macos-latest.png`，1356旧Finder截图仍单独保留。

[截图、普通输入、Finder保存状态、独立代码复核及接收器失败证据](../macos/portable-el1/evidence/2026-11-23-dock-focus-and-finder/manifest.json)。

[上一阶段会话服务和登录依赖](1420-2026-11-23-session-services-and-login-progress.md)。
