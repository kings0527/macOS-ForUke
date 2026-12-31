# 298：释放根与项目空间并继续WindowServer原生验证

## 目标、基线和资源

基线2d86bbd8c37996372de3a6c088c34f232b29feaa。297已实证原生AppleVirtIONetwork、正确MAC、IOEthernetInterface和TimeSync selected=1。本轮在保留同一295运行的同时解决根/项目分区空间紧张，并继续验证图形服务；生产源码和原138脏跟踪文件SHA均保持。

旧183独立RAM逻辑6GiB、实际分配约5.8GiB，未见可读同UID FD/maps引用；当前唯一QEMU明确使用独立295 RAM。完整复制到应用分区并独立复读SHA均为bfa6373509fe2a6e45917ac193b21f3980351dca43d9d13e7fee1e980bfc940e，源stat保持后移除原分区副本并保留路径链接。归档于11:15:36 UTC完成，根可用从约3.6GiB增至9.4GiB。扫描明确限可见同UID，列出不可读桌面/sshd/僵尸进程，不冒充全系统原子锁或旧RAM可复用证明。

为释放项目分区，将正确安装SystemOS dyld缓存79分片、主文件和map共81文件/7045296773字节完整迁至应用分区。每个源复制SHA和目标独立复读SHA均与292原有提取收据相符，79分片UUID逐项核；源文件身份/大小/mtime/ctime前后保持。暂停的只有只读WindowServer分析任务，Guest和guardian继续运行。切换前未见可读同UID FD/maps引用，目录rename后建立原路径链接，再移除精确81项已校验旧副本；这是两步路径切换，不声称原子exchange。全部缓存保留，原始镜像与所有当前RAM/overlay未删除。完成后项目分区可用约8.3GiB、根约9.4GiB、应用分区约24GiB。

## 当前原生进度

同一QEMU owner2180767/start_ticks144700731保持。loginwindow161和WindowServer164已真实拉起；目录服务早期130/162/167等有AMFI拒绝core dump记录，当前172已见18至19线程和属性列表处理，不能把历史退出描述为当前持续崩溃，也未确认先前退出根因。

迁移后重新运行原生观察/解析，三个进程均取得本进程独立原始/live dyld anchor；所选地址64字节代码比较通过。WindowServer的保存链从pthread/libSystem初始化推进到confstr→dirhelper→user_local_dirname→mbr_uid_to_uuid→od_rpc_call→xpc_pipe的目录查询。当前所选命名端口0x1703的终端receive owner为opendirectoryd172并复读相等；端口权属与保存链分别核准，不冒充消息关联、当前PC、完整unwind、服务回复或永久等待。

目录服务保存链同时有CFPropertyList解析/序列化、dispatch等待和IOPMConnectionCreate请求等不同工作线程；未将某一个等待推广为完整根因。完整解析源报告保留仓库外，入库派生报告保留所选进程保存状态、三份anchor、WindowServer/loginwindow及两项目录工作线程代码核准结果，并绑定原始报告SHA。

额外只读注册图核到IONetworkStack、AppleVirtIONetwork和其IOEthernetInterface，MAC保持525400112233；接口前缀en，但尚无IOInterfaceUnit/BSD Name，不能宣告en0命名完成。原生controller的IOLinkStatus=3、IOLinkSpeed=10000000000只是Guest属性观察，不提供物理吞吐或外部uplink证明。297的selected clock结果保留，完整GUI、输入/会话/持久化与外部通信独立待验。最新已保存显示render仍0。

## 持续验证、踩坑与限制

缓存归档完成后已重新提交同一实例的有界只读跟踪：每90秒核进程/保存状态，最多三次按新进程anchor解析调用链，并读取guardian已有显示收据；不连接其独占QMP，不写Guest，不发生生命周期命令。只读观察预算结束不重启Guest。原先启动的网络/时钟观察仍按既定时间运行，未覆盖其原始结果。

旧RAM归档的首次宿主准备错误地将Linux comm的15字符截断名与长串比较而拒绝，随后的缺脚本unit exit2，均在复制前；改用实际exe/owner检查后r2归档exit0。缓存完整复制/独立校验exit0，迁移后的真实缓存解析exit0。归档/分析CPU25%、Nice15、2GiB、swap0，Guest仍CPU50%、Nice15、8GiB、swap0，无新增Apple Guest。

## 逐行变更说明

本轮仅本记录、四处机械索引/治理和派生证据JSON/README/manifest；无源码、头文件、配置、构建或测试修改，逐行代码表无适用行。仓库外操作脚本和完整诊断保留在本轮artifacts。未重复运行295未变化的NET244/配置47和设备回归；新增通过项是完整归档校验、缓存路径实际解析、命名端口/注册图和owner/RAM backing复验。运行进度与文档一致，未宣告GUI通过。

见[297](297-2026-11-19-native-net-clock.md)与[本轮证据](../macos/portable-el1/evidence/2026-11-19-space-and-window-progress/README.md)。
