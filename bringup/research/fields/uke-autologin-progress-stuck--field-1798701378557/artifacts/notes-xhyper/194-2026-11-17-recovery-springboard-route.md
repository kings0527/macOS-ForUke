# 194：核准现代恢复入口，转场已显示 Apple 进度条

## 结果、基线与资源

193已提交推送`4e786f034243978d4704919dc05d43ecc6f9efbf`。本轮保留同一183实例PID1591484/start ticks121205912，运行EL2仍为183的`22c430798723cbbfc86d51f0aaab1d15a4dd22ca27fedac1073b9a0d9784f769`；184预算候选、193鼠标候选均未装载。单VM/单vCPU、普通EL1、无FEAT_NV、静态CPU/RAM/IRQ与W^X不变，无重启/暂停、Guest写内存、改优先级或新大镜像副本。

20:34:23 UTC真实画面仍为黑底指针；20:39:47首次取得Apple标志、进度条及指针，20:41:26/20:42:54同RGB保持。1920×1080、23943非黑像素，RGB SHA256 `12b605f24dfcd2f2e5c85c68673a1a6c2c11b23bae8293e53cb641552dc95ceb`。这证明恢复转场继续呈现，尚无语言选择窗口、恢复工具、安装界面或桌面。没有对进度条实施盲点输入。

![同实例Apple恢复转场进度](../macos/portable-el1/evidence/2026-11-17-recovery-springboard-route/apple-progress-203947.png)

## 真实等待与正式观察入口

`tools/macos/inspect_vmapple_processes.py`显式允许原生进程名`Language Chooser`和截断的`launchprogresswi`，同时读取它们真实argv。仍要求用户显式选择线程名称，沿用固定Guest RAM、进程/线程/页表/保存链界限和只读打开，不添加通用任意进程准入、Guest资源或权限。

20:32保存链为Language Chooser210/TID2359在NSApplication.init下读取日志偏好；20:34/20:37已到显示连接初始化。正式20:38:37、20:39:47两次观察把其send-only日志请求核到syslogd57同一接收端口：msgcount/qlimit6/6、fullwaiters，FULL事件和send turnstile/waitq一致且独立复读稳定，sequence22921→22943。20:41:26保存链已变为CAContext连接中的CFPREFERENCES_IS_WAITING_FOR_SYSTEM_CFPREFSD；此时send-only检查正确拒绝。不同阶段仍有进展，不证明永久等待、丢唤醒、日志为唯一瓶颈或偏好服务已ready。

这些是不同时间的只读保存EL0/FP链，不是原子快照、当前PC或完整unwind。dyld resolver对各进程独立核唯一原始/live锚，再逐站点核64字节；nearest symbol不充当完整函数范围。没有因观察耗时重启、重复Continue或调整Guest调度。

## 固定制品与恢复路径审计

交付BaseSystem整盘重新计算SHA256，仍为`7cab6d690cf173c194e846079484b524c09da8909607ac808a4f2b936d272416`，与固定Snapintosh目标一致。原始Language Chooser291552字节、SHA256 `d82d457a80d5d35ead3c13884578541a8820c69dd81d94a32ee33d6354d3bf0d`，UUID `aec3dfb4-e03a-3973-8eee-29550d640c3c`唯一映射到当前PID210的`0x1001a4000`。实际argv仍携带旧macOS Installer与OSInstall.mpkg，不能据argv断定该程序会按旧路径执行。

LC_FUNCTION_STARTS和format12真实链成员核出：原始_shouldLaunchInstaller/_shouldLaunchMSUAssistant均为8字节的返回0；runStateMachine在0x10000330c调用前者，否分支到0x100003390，再于0x100003394调用_launchSpringboard。后者检查`/System/Installation/CDIS/Recovery Springboard.app/Contents/MacOS/Recovery Springboard`，另有macOS Utilities回退。此为原始实现语义，未核到运行时方法dispatch/路径选择。

原始镜像完整读出Recovery Springboard149088字节、SHA256 `540dd5016421af788cb6e5bc652e7bfadaa6cf3d058da290c4171024b8c81a9c`；Info1615字节、SHA256 `9b7f7cf5a6c5716fce86a382141852c00d80ffc2b71f0f6dbdc9ed713181e638`，bundle为com.apple.Recovery-Springboard/version531，主storyboard为Springboard。其22个直接依赖在固定完整dyld cache均可解析唯一header/UUID；没有完成递归依赖闭包、所有资源、签名/代码页或根seal验证。

旧Installer/OSInstall.mpkg在原始镜像未找到；Packages为指向缺失PackagesLink的链接，macOS Utilities回退也未找到。不能因此要求伪造旧包或宣布外部阻塞：现代恢复程序实际存在，仍须观察原生选择及Guest挂载视图。完整System/Data/Preboot卷组、密封快照和cryptex交付仍未完成，恢复UI不替代完整macOS目标。

## 踩坑与验证边界

15个原始函数区间单独核live：6段相等、9段因页未映射明确不可核；441个调用位置中285个stub相等、156个不可核，217个live selector相等，其余不适用或不可核，无不相等。起初要求所有stub可读的私有尝试在未映射页拒绝；后逐项记录，不用原始文件填充live空缺，不将6段证明扩大为整应用或后续函数已执行。

首次APFS读取传绝对路径，FileEntry有元数据而Open返回invalid argument；改用fs相对路径后完整读取，原错误报告保留。macOS Utilities实际缺失，因此all_requested_files_read:false仍正确，不为绿色结果删除缺失项。只归档元数据/摘要/有界诊断/真实PNG，不归档Apple二进制、完整反汇编、RAM或磁盘。

正式CLI两种新名称、真实argv/线程/原生IPC均实际通过；错误名称在RAM/QMP访问前拒绝。`python3 tools/tests/macos_vmapple_live_inspection_test.py`39项、`python3 tools/tests/macos_vmapple_sealed_inspection_test.py`3项通过。本轮仅诊断名称与文档变化，没有生产EL2构建或候选实启结论。归档长度/SHA、JSON/gzip、PNG RGB、链接、代码逐行表与限定diff空白检查见[证据说明](../macos/portable-el1/evidence/2026-11-17-recovery-springboard-route/README.md)。

## 文档同步与后续

更新路线入口、boot-dependencies及root-media-contract最新状态，明确早期“无launchd/GUI”为历史范围；追加索引和治理记录。下一步继续保留当前实例，核语言窗口、可见控件响应及Recovery Springboard实际启动。字符输入、EAN持久性、完整安装/桌面、后端退休/READY/RAM复用、SMP和实板仍待完成，目标保持进行中。

## 逐行变更说明

下表覆盖正式只读诊断源码每个新增/删除行；文档/证据元数据无实现代码，不递归列行。此变更仅扩大两个已知原生名称，未改变读取界限或VM执行语义。

| 文件与行号 | 类型 | 旧/新内容 | 原因与行为/风险影响 | 验证依据 |
| --- | --- | --- | --- | --- |
| tools/macos/inspect_vmapple_processes.py 旧:58 | 删除 | <code>旧 &#x27;universalaccessd&#x27;, &#x27;authd&#x27;, &#x27;storagekitd&#x27;)</code> | 将原生语言选择器/进度窗口纳入显式线程名称选择，读取权限和界限不变 | 正式CLI/错误名称拒绝；39＋3回归 |
| tools/macos/inspect_vmapple_processes.py 新:58 | 新增 | <code>新 &#x27;universalaccessd&#x27;, &#x27;authd&#x27;, &#x27;storagekitd&#x27;,</code> | 将原生语言选择器/进度窗口纳入显式线程名称选择，读取权限和界限不变 | 正式CLI/错误名称拒绝；39＋3回归 |
| tools/macos/inspect_vmapple_processes.py 新:59 | 新增 | <code>新 &#x27;Language Chooser&#x27;, &#x27;launchprogresswi&#x27;)</code> | 将原生语言选择器/进度窗口纳入显式线程名称选择，读取权限和界限不变 | 正式CLI/错误名称拒绝；39＋3回归 |
| tools/macos/inspect_vmapple_processes.py 旧:412 | 删除 | <code>旧 &#x27;com.apple.CodeSi&#x27;, &#x27;logger&#x27;, &#x27;applekeystored&#x27;):</code> | 为两个已知恢复进程输出真实argv，继续沿用有界用户页表/进程身份校验 | 正式CLI/错误名称拒绝；39＋3回归 |
| tools/macos/inspect_vmapple_processes.py 新:413 | 新增 | <code>新 &#x27;com.apple.CodeSi&#x27;, &#x27;logger&#x27;, &#x27;applekeystored&#x27;,</code> | 为两个已知恢复进程输出真实argv，继续沿用有界用户页表/进程身份校验 | 正式CLI/错误名称拒绝；39＋3回归 |
| tools/macos/inspect_vmapple_processes.py 新:414 | 新增 | <code>新 &#x27;Language Chooser&#x27;, &#x27;launchprogresswi&#x27;):</code> | 为两个已知恢复进程输出真实argv，继续沿用有界用户页表/进程身份校验 | 正式CLI/错误名称拒绝；39＋3回归 |
