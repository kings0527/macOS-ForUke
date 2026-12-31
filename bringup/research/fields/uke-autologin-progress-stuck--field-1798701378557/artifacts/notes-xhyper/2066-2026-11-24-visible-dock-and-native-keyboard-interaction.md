# 2066：实际Dock、视觉焦点响应及当前原生键盘链

2048已提交推送`04c1561`，另用远端refs/heads/mac核准全文提交号。继续同一1975、QEMU3542396／start_ticks187304291、原23:17:12截止、静态单核无FEAT_NV、25MHz／shift0及隔离约束，没有第二个QMP、重启或热改运行依赖。18:50:50联网核Snapintosh远端HEAD仍为940eeb95，与本地参考一致，dyld helper摘要保持。

## 实际画面及桌面初始化

guardian的display-19在18:50:07实际显示1440×1080 Dock和应用图标，99,564个非黑像素，启动Logo／进度条已消失。另读完整RGB摘要，导出PNG再解码全文一致；查看原图后确认底栏，而非仅据窗口标志推像素成功。背景仍黑，尚无完整菜单栏／普通应用窗口。

2050采样见csnameddatad373，Dock2080、SystemUIServer2115主线程保存链已从named-data同步等待推进到普通CFRunLoop／NSApplication循环。Finder2170仍有ViewBridge／NSRemoteView辅助初始化同步回复保存链，不能判永久阻塞。2050的coreservicesd不在2041的已取锚点选择内，保留整个进程`prior anchor process identity or user mapping differs`；没有用另一个进程slide补齐它。

2052独立复核4个缓存锚点、455处原始／live代码、27个窗口函数、8段内核代码及10挂载，17个点未解析；另核Dock／SystemUI／Finder／coreservicesd四个可执行vnode候选、5段对应代码、44处IPC站点及4段原生接收等待代码。当前Dock和SystemUI处于各自port-set的原生接收等待，窗口15／屏幕2条，Dock内容可见，显示更新禁用计数0。事件循环及队列状态不证明所有请求返回或整个桌面就绪。

## 普通键盘与应用启动

2053原计划Cmd+Space，但guardian输入前的完整画面已有日历图标变化，因此严格拒绝、没有投递。原请求／拒绝收据和两帧均保留，没有自动重放或忽略变化像素。

查看两份完整Dock画面后，另一个2054请求经原guardian的v3 mailbox投递Ctrl+F3，按下／释放平衡、四事件各自SYN。19:00:13的真实截图出现Finder焦点与名称。2058再投递End及两次Left，共六事件；19:05:16真实截图已显示Terminal焦点与名称，另查看底栏裁剪确认选择。2060只投递一次Return的两事件，没有在未见窗口时输入shell命令。

2056的原生键盘队列consumed／used／物理getter均20；2065独立新读三者均24，getter不与available重叠，当前HID八字节全0、按键和修饰键已释放。计数、投递确认及视觉焦点变化分别成立，不能把它们升级成Terminal进程／窗口／命令执行证明。2061于19:07:19的原生遍历未见Terminal，不能据此推启动最终失败；2063继续按原预算检查Dock激活和Finder真实依赖。

## 注册树服务选择实现与真实绑定

原NVRAM provider观察器只返回类别计数，无法为键盘队列检查提供当前注册树成员地址。新增可选`selected_classes`，仅接收最多8个互异的原始vtable符号，在既有IOService根／子链遍历中最多收集64个精确类型成员，保持节点／字节／深度预算和完整所选字段复读。默认返回内容不变，未知／未链接对象不补齐。21项相关测试通过，其中4项覆盖新选择、非法选择在遍历字段读取前拒绝、vtable竞态及结果数量上限；公开observe接口仍会先核原始／live代码。

2055因原107文件冻结集合缺少vmapple_nvram_controller，在RAM绑定前导入失败，原stderr保留。2056显式使用已核119文件依赖集合及新的独立模块副本，未修改旧副本或运行中的176文件；实际308节点中找到2个Input和1个Keyboard。核Keyboard provider、注册树成员、队列回调owner及反向指针、原始vtable和映射，队列可用且未stopped。

2065不调用新增选择入口，另核3个所选对象vtable、27段原始／live注册代码、8段Input代码、Keyboard报告函数／描述符／getter及当前完整RAM绑定。它没有复遍当前完整注册树，报告明确`current_registry_membership_rewalked=false`；完整成员遍历实证仅属于2056原采样，不能冒充同时刻原子快照。见[精确服务选择契约](../macos/portable-el1/registry-service-selection-contract.md)。

原19:17:12两小时观察2043与一次接收门2046继续；普通应用窗口、应用内命令输入、完整桌面及真实重启持久性尚待验证。原生NVRAM一致性仍限2011／2012范围。本轮[证据及截图](../macos/portable-el1/evidence/2026-11-24-visible-dock-and-keyboard/)只含元数据、摘要和图像，无Apple代码、原始RAM／介质、变量原值或消息内容。
