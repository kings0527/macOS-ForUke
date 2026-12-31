# 1706：完整原生NVRAM集合一致，接收原计划五小时采样

## 已推送基线

1695成果`ca8bc8750979e8f06f53bc50936c463d52c4c991`已推送并独立核`origin/mac`。
继续Snapintosh对齐的原始macOS27／26A428无FEAT_NV路线。原KC SHA仍为
`95f42a48e8890bd46a2ede6aeaeaa545c903b041329feec7e77ddddad2887417`；
单Guest／单vCPU／静态vCPU:pCPU=1:1及隔离约束保持。本轮不改生产源或冻结运行工具。

## 完整原生集合与实际NOR

原生1700在02:24:07–02:24:30完成，实际exit0。293个注册节点的全部所读字段复读
未变，EAN对象／头及原始注册、EAN、12段NVV3函数逐一核准。原生控制器已绑定，
3项集合的非零offset、状态及数据SHA均与同次实际私有NOR一致：

| 变量 | offset | 原生状态／NOR状态 | 数据字节 | 数据SHA256 |
|---|---:|---|---:|---|
| `_kdp_ipstr` | 24 | 1／127 | 14 | `5ed24bde3ec40502adbe41850704f72ea8ec99ba7dde041b92d214da31b7da85` |
| `IASInstallPhaseList` | 85 | 1／127 | 697 | `6a48e9fe01c1a0156078e3fd9e8e9e012e607e866e03f7848ebfb0126506041a` |
| `IASCurrentInstallPhase` | 838 | 1／127 | 16 | `918eebd7c7fec908a558e902db9c450b60afb27483913c2c78c4dca97637248f` |

NOR代次4，3条记录／3活动变量，末尾913；128KiB SHA为
`9606e054c912ce01191fe3e2304600467678c6a00e656d4643d0cfff56bdf41c`。
这与启动的代次3种子不同；早期proxy仍为3且不等于当前NOR bank。
handler代次字段仍为3、currentoffset913、flags为0100000000，差异原样保存，
不能强制把handler字段写成4或由完整集合一致推断所有内部字段相同。
旧1574的`_kdp_ipstr`状态3／不匹配、1579全局复读失败均保留，不改旧观察。

1702是另一个真实宿主进程的独立复读，重新核EAN／原始函数、实际NOR及新鲜原生
集合，结果3／3一致、相对1700未变，实际exit0。另存128KiB诊断副本并完整重算SHA／
重新解析，其结构与1702报告完全一致；仓库仅保存摘要和结构，不收变量原值。
两个有效读取不构成原子快照，也不证明某个reload／sync调用的独占因果。
`exclusive_reload_call_verified=false`、`reboot_persistence_verified=false`、
`snapshot_restore_admitted=false`均保持。诊断副本来自运行态，不是停止态恢复包。

## PBKDF依赖：精确函数和有限计数

1699对同一opendirectoryd的2004／2172／4772／4890四个TID做24次固定1秒采样，
仅当保存PC落在精确F循环、原生保存寄存器存储／精确调用者及frame复读通过时，
读取x20迭代上限和x26游标，不读密码、盐、摘要、派生密钥或payload。
5个接受样本均为4772，上限116279、游标965；其余不在循环内的样本跳过。
保存值重复不证明CPU未执行、循环卡死或整次口令校验无进展。

1701独立按LC_FUNCTION_STARTS核F完整348字节，范围0x1805c7f30..0x1805c808c，
SHA `dffeae1ef5325016b7ed74fd7368c29ee6c03c96dc692c8f4d17d2dfe60ed836`；
调用者完整496字节，0x1805e2e10..0x1805e3000，SHA
`4b3357d25187e2e80642219189ed6283542d108c84c5bfe1e50c462b04debe94`。
原始／live全文两次一致，5个循环站点和0x1805e2f34的精确BL目标核准。
新鲜接受样本是另一个TID4890，上限116279、游标1392；不能与4772的965作差或
计算整体完成百分比。当前执行、整次校验进度、授权结果和性能成因均未被证明。
1698探索性512字节跨到下一函数，未作为完整函数边界证据，Apple字节不入库。

## 原计划五小时样本的实际完成与接收

1559原观察器未重启：第二个预定采样child3480858／ticks181978151在
02:28:27开始、02:29:58实际exit0；父观察器02:30:29正常结束，最终状态为
`scheduled-observations-complete-awaiting-acceptance`。两次预定样本均完成。
1704同时核原冻结观察器／pins、两份实际样本摘要、父子句柄已终止、systemd journal
及完成态。已回收transient unit的默认零返回值本身不是正常完成证据；不能只凭
`show`的inactive／exit0宣称成功，也不再错误要求已完成观察器仍为active。
原guardian3453369及RAM holder3453381仍为原ticks、active，观察器完成不代表Guest终止。

五小时样本231条全局进程记录，独立1704新鲜复读237条；不是活动进程数。
3个缓存锚点、286个原始／live代码点、27个窗口函数及8个内核契约独立复读通过，
12点未解析保留。11个挂载与样本一致，根为`/dev/disk3s1s1`。
当前选择进程仍仅launchd1／loginwindow168／WindowServer171，没有Finder／Dock／
SystemUIServer。窗口表7条、屏幕数组3条，内容可见的8号窗口仍归Installer Progress122。
未以home自动挂载、窗口存在或保存链变化宣称登录完成。

应用户要求，新guardian display61在北京时间02:33:18截图并导出
`/home/planck/xhyper-macos-20261124-023318.png`；原始PPM与PNG逐像素一致，已打开核图。
仍为苹果标志和进度条，像素SHA与02:02:59相同。PNG SHA为
`19aa2b26963666fb1ac672b2232e8e3c0963d5bceb5cd88aefcf0c2eb2ed8bb9`。
新帧收据独立保存；画面未变不能单独证明Guest卡死。完整桌面、应用窗口与输入待验。

## 冻结约束和下一步

1705重新核原1532／171工具、未来1640／172工具／启动器／plan全文SHA及138份无关
tracked原字节。原截止仍为11月24日03:28:14，不延长；guardian40%／3.5GiB、
holder10%／6.5GiB、swap0保持。1640没有服务、RAM、QMP、启动意图或启动结果。
本次检查正确的`cache-races518/start1640-intent.json`；旧1694检查过另一通用路径，
其当时另有服务／RAM／QMP不存在证据，原收据保留，不事后修改。

1. 原1532按原预算到真实停止终态，guardian完成RAM导出／验证／holder释放；
   不手动重复导出或由观察器正常退出提前交接。
2. 按已冻结1640准入核终态／资源交接／容量／原频率域，再单次启动25MHz原生域
   对照。保留原generation3对照种子，不能用1702的generation4运行态副本替换。
3. 持久性验证独立使用停止态同owner／boot／terminal／磁盘代次绑定的NVRAM包，
   复用`vmapple_nvram_resume.py`双路种子交付；验证新RAM、完整集合／值与真实NOR，
   最终以完整重启后的证据验收。运行态一致性不替代该验证。
4. 推进登录链至Finder／Dock／SystemUI、完整桌面和普通应用输入；低版本CPU完整
   macOS目录校验及可选物理计数器缩放仍待真实实现／运行，1695边界保持。

当前有可继续执行的工作，没有需要用户输入才能解决的外部阻塞。目标继续保持活动。

## 逐行变更说明

本轮仅文档及外部观察／独立接收证据入库，不改生产执行路径。编号文档、机械索引、
治理行和证据包不递归解释。完整外部脚本、结果、journal与截图由
[manifest](../macos/portable-el1/evidence/2026-11-24-full-native-nvram-five-hour/manifest.json)绑定；
原始NOR变量值、Apple代码／缓存、RAM、磁盘与凭据不入库。

| 文件与行号 | 新增内容 | 原因、影响及验证 |
|---|---|---|
| `doc/macos/portable-el1/README.md` 新3 | <code>## 当前：1706，完整原生NVRAM集合与当前NOR一致，五小时采样接收通过</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新4 | <code>(空行)</code> | 仅分隔段落 |
| `doc/macos/portable-el1/README.md` 新5 | <code>同一1532新鲜注册树293节点复读未变，完整3项原生变量均与当前NOR匹配，</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新6 | <code>1702独立复读通过；此前不一致的`_kdp_ipstr`现也匹配，NOR从启动种子的代次3变为4。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新7 | <code>早期proxy及handler代次字段仍为3，按实际差异保留；未证明独占reload调用或跨重启持久性。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新8 | <code>02:28原五小时采样实际exit0；独立1704复核3锚点／286缓存代码点／27窗口函数，</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新9 | <code>12点未解析保留，根仍`/dev/disk3s1s1`、11挂载；仍无Finder／Dock／SystemUIServer。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新10 | <code>231条采样记录／237条独立复读记录是全局进程记录数，不是活动进程数或登录完成证明。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新11 | <code>PBKDF原始完整函数与调用目标核准；只在确切保存PC位于循环内时读取非秘密计数，</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新12 | <code>不同TID的965／1392不比较为进度，不由保存状态判定卡死、授权结果或性能瓶颈。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新13 | <code>02:33:18新截图仍为苹果标志／进度条，完整桌面及应用输入待验。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新14 | <code>1559两次预定采样正常结束，按完成态接收；不把观察器退出等同原Guest终止或自动重启。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新15 | <code>原1532／03:28:14截止、171运行工具及未来1640／172工具保持；25MHz对照尚未启动，</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新16 | <code>实际检查的是`cache-races518/start1640-intent.json`，原实例终态及资源交接后才单次启动。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新17 | <code>后续持久性使用停止态同owner／同磁盘代次绑定包；1702诊断NOR不能替代该包或1640种子。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新18 | <code>见[1706证据、边界及后续验证](../../commit_doc/1706-2026-11-24-full-native-nvram-and-five-hour-acceptance.md)。</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
| `doc/macos/portable-el1/README.md` 新19 | <code>(空行)</code> | 仅分隔段落 |
| `doc/macos/portable-el1/README.md` 新20 | <code>### 1695：完整KC计数器扫描与无NV的ECV陷入边界实测</code> | 记录完整集合一致性与独立五小时接收的实际范围，保留持久性／桌面未验收和原预算；1700／1702／1704／1705及display61相互绑定 |
