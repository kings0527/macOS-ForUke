# 1606：安装服务与目录服务的实际启动依赖

## 当前结果与边界

1582成果`ce4cdfc`已推送。本轮继续同一实际1532，不新启Guest；保持无FEAT_NV、
单Guest／单vCPU、vCPU:pCPU为1:1、静态分区与隔离、唯一guardian及原资源上限。
原截止为11月24日03:28:14，未延长。23:10前后的最新guardian画面仍为1920×1080
全黑，render完成3；没有完整桌面、普通应用窗口或应用输入验收。

Snapintosh实际远端HEAD再次联网核到`940eeb95ba637528dc45ba098e6b8091163dd489`，
未变化；继续对齐原已取得并核准的macOS27／26A428制品，不把远端HEAD查询等同于
重新取得系统制品。参见1535的本代完整交付与真实启动前审计。

本轮主要推进是真实依赖审计与原始主程序核准，未修改生产运行器或Guest机制，
不将观察工具修正、主程序映射或运行时长提升为新的桌面启动成果。

## 安装进度与登录服务

1584选择八个实际服务，1588独立复核10挂载、8缓存锚点、672个保存代码点及27段
窗口函数；13个缓存点未解析。Installer Progress122保存链为文件遍历／输入源
缓存初始化，经`NSApplication run`；loginwindow168主线程667经同步XPC到
`-[IASBootTimeInstallManager queuedPackagesReturningError:]`。这些是保存调用链，
不是当前PC、调用完成、请求／回复关联或黑屏原因证明。

MenuBarAgent238创建window7，但visible／content为false，且不在可见数组；
所选五个图形辅助进程task suspend／user stop／legacy stop及线程挂起计数均为0。
1585实际dyld观察取得Installer Progress加载地址、UUID及segments，但没有主程序
保存代码点；1586解析器因此明确未执行，不能用主程序头匹配替代主程序执行证明。

1591另将当前Installer Progress完整32字节Mach-O头和全部加载命令，与本代相同
冻结System原文件比较通过；UUID为`e459aff2-b016-3b89-9a61-0d3ab83afaa4`，
五个原生可执行vnode及挂起观察独立复验通过。原始文件全文SHA为
`f8542403c94f212358b6f22e03a71c92fc8f5fcf32b4d780cd346ca295c3a0cc`。

1590与1594独立复核登录／显示及bootinstalld，2锚点／318代码点通过、5缓存点
未解析；bootinstalld另因1584没有该进程锚点而保持整进程未解析。所选历史
loginwindow头部名称`0xb623`的新鲜权属链经一层转发到launchd1；同线程667的
原生receive-port计数0／limit5／无fullwaiters。历史参数为receive-only，显式
名称权属查询不构成saved-send条件，不能宣称对应安装RPC、服务身份或回复丢失。

## bootinstalld、dirhelper与日志接收端

1595为实际bootinstalld281重新执行唯一缓存锚点搜索，1599独立核1锚点／8代码点，
1点不在缓存。保存链为`_confstr → __dirhelper_internal → ___dirhelper_internal_server`
及Mach等待。1596从本代相同冻结System根提取`usr/libexec/bootinstalld`，完整
snapshot metadata／fext及所选logical-file hash通过。原文件239168字节，SHA为
`0da601d7948787623079f6b4ac81478f613305d173028e7c410187add6e3869f`。

1597实际dyld与1600原文件解析找到一个主程序保存代码点，1603独立核当前原始
Mach-O头／全部加载命令、UUID、唯一128字节原始／live代码锚点与该64字节点通过。
UUID为`f125d372-7e81-349e-b663-9248461bd4a1`；所在LC_FUNCTION_STARTS区间没有
精确符号标签，不编造函数名、完整unwind或当前执行证明。

1598选择dirhelper160及bootinstalld281，1599独立核2锚点／26缓存点，6缓存点
未解析。显式历史名称`281:0x1b03`的当前接收权属确为dirhelper160；bootinstalld
线程2041另核原生receive-port计数0／limit5。请求与回复关联仍未证明。

dirhelper工作线程618保存于`sendto → os_log_simple`链。1601对历史FD3作实际
UNIX datagram元数据观察，1603独立复读：连接peer由launchd1的FD2与logd88的
FD11持有，接收缓冲区接近131072字节上限。没有读取套接字payload或注入输入。

1602进一步选择launchd／logd／dirhelper三个实际进程，1604独立复核3锚点／61
缓存点，2缓存点未解析。该观察中peer缓冲区131052字节、mutex owner为launchd
线程471，logd638及UserEventAgent2047的等待event匹配mutex地址；launchd471
保存于日志发送链，logd638保存于kevent／dispatch链。独立复读使用自身新鲜
buffer／owner／waiter值，不强迫它们等于历史。前后实际buffer和锁状态有变化，
不能认定永久死锁、消息丢失、调度器错误或黑屏因果，更没有强制唤醒、丢日志或重放请求。

## 失败保持、运行验证与接续

1589独立验证器将hex字符串cache_slide直接参与地址加法而TypeError；1591显式
解析整数后单独通过。1592误读1584的state来核1590摘要而失败；1594改为对应
1590 state后单独通过。1593仅选bootinstalld却残留`--windows`，被CLI依赖检查
拒绝；1595去掉该不适用选项后执行。所有原stderr／状态保持，未覆盖或重启原失败服务。
这些是宿主观察／验收错误，不是Guest故障或生命周期授权。

1605实际复核全部171运行器源码、138个无关tracked文件、owner/PID起点、RAM
binding与原预算；guardian／holder／首帧1557／定时1559／原生1579五服务均实际
存活，CPU／MemoryMax／swap限制保持。没有生产代码变更，因此没有新增人工测试；
本轮验证为上述独立原始／live代码和当前元数据复读，不重复计入先前106项回归。

继续等待同一guardian真实非黑render，并保留原23:28的两小时原生／系统采样；
下一步对照实际日志接收端进展及安装服务状态，只有得到资源等待的真实关联后才
选择机制改动。完整桌面／应用输入、完整原生NVRAM集合重载、NOR同步和重启
持久性仍待证明；当前没有不可独立解决的外部阻塞，目标保持推进。

## 逐行变更说明

本轮无生产源码、测试或配置修改。外部执行器及冻结包以证据manifest固定路径和
SHA；不将Apple可执行文件或原始plist纳入仓库。当前路线新增行的具体说明见下表，
本文、机械索引行及治理表机械记录行不递归列出。

| 文件及行号 | 类型及旧／新内容 | 原因、行为影响及验证 |
|---|---|---|
| `doc/macos/portable-el1/README.md` 旧3 | 删除：## 当前：1582，原生NVRAM控制器绑定，接收等待队列实际核准 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新3 | 新增：## 当前：1606，安装服务与目录服务的实际依赖核准 | 区分当前1606实际依赖结果与1582历史检查点；不改变生产行为，6组独立复核及1605约束检查通过 |
| `doc/macos/portable-el1/README.md` 新4 | 新增：空行 | 区分当前1606实际依赖结果与1582历史检查点；不改变生产行为，6组独立复核及1605约束检查通过 |
| `doc/macos/portable-el1/README.md` 新5 | 新增：同一1532仍在原预算内运行，当前1920×1080全黑／render3，桌面及应用输入待验。 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新6 | 新增：loginwindow已进入查询待安装包的保存链；MenuBarAgent窗口已创建但不可见。 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新7 | 新增：Installer Progress原文件身份、完整live头及加载命令核准，没有主程序保存代码点。 | 区分当前1606实际依赖结果与1582历史检查点；不改变生产行为，6组独立复核及1605约束检查通过 |
| `doc/macos/portable-el1/README.md` 新8 | 新增：bootinstalld已进入confstr／dirhelper保存链；另从本代冻结根核原文件、UUID、唯一 | 区分当前1606实际依赖结果与1582历史检查点；不改变生产行为，6组独立复核及1605约束检查通过 |
| `doc/macos/portable-el1/README.md` 新9 | 新增：128字节代码锚点与一个64字节主程序保存点，不能提升当前执行或函数完成证明。 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新10 | 新增：dirhelper的所选端口接收权属及日志socket实际核准；peer由launchd／logd持有， | 区分当前1606实际依赖结果与1582历史检查点；不改变生产行为，6组独立复核及1605约束检查通过 |
| `doc/macos/portable-el1/README.md` 新11 | 新增：接收缓冲区接近上限且前后有变化，锁／等待字段分别复读；尚无永久死锁或黑屏因果证明。 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新12 | 新增：多组原始／live代码及元数据独立复验通过；三个宿主验证／CLI错误保留并另行修正。 | 区分当前1606实际依赖结果与1582历史检查点；不改变生产行为，6组独立复核及1605约束检查通过 |
| `doc/macos/portable-el1/README.md` 新13 | 新增：未修改生产运行器或Guest机制，171源码／138无关文件／单vCPU／唯一guardian和 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新14 | 新增：11月24日03:28:14截止保持；Snapintosh远端HEAD未变，继续对齐27／26A428。 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新15 | 新增：原23:28两小时原生／系统采样及首个真实非黑帧观察继续；完整NVRAM集合重载、 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新16 | 新增：NOR同步和重启持久性仍待验。见&#91;1606实际依赖与验证边界&#93;(../../commit_doc/1606-2026-11-23-installer-and-directory-dependencies.md)。 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |
| `doc/macos/portable-el1/README.md` 新17 | 新增：空行 | 区分当前1606实际依赖结果与1582历史检查点；不改变生产行为，6组独立复核及1605约束检查通过 |
| `doc/macos/portable-el1/README.md` 新18 | 新增：### 1582：原生NVRAM控制器绑定，接收等待队列实际核准 | 明确未验收事项和原预算接续；以实际代码／元数据及5个服务存活为依据，不提升桌面／因果／持久性 |

[实际采样、失败、原始文件身份、独立复读及运行约束证据](../macos/portable-el1/evidence/2026-11-23-installer-and-directory-dependencies/manifest.json)。
