# 1099：当前实例已呈现苹果Logo/进度条，安装进度窗口进入屏幕数组

沿用1096的992实例继续验证。guardian第20份观察已从全黑变为真实苹果Logo及
部分填充进度条；1098后续原生窗口检查核到Installer Progress122的两个窗口进入
屏幕数组。完整桌面、菜单栏/Finder及应用输入仍未验收。

## 实际画面与截图

guardian观察时点为北京时间11月22日05:21:01.782974，QEMU owner仍为3114629/
165140301。独立读取其已有PPM并保存PNG，没有另建QMP连接或发送输入。

- 原始PPM与PNG尺寸均为1920×1080，解码后的RGB逐字节一致。
- RGB SHA-256为`a83e28338eb0e1b4335d896d151d9dbccbc3e50ff583b3839e7cbd2480d367f3`。
- 独立像素统计核23672个非黑像素，包围盒为[726,448,1194,954]，与guardian记录一致。
- 该次观察前render-completed为2，观察后为3；当前running状态保持。

已实际看图，内容为黑色背景、白色苹果Logo及部分填充进度条。这是本次真实Guest
画面的归档，不是此前853或344实例的历史图片，也不是合成示意图。它只证明
启动进度画面，不证明完整GUI、安装完成或交互成功。

[当前实例截图](../macos/portable-el1/evidence/2026-11-22-live-installer-progress/progress1097.png)

## 后续原生窗口和线程

1098正式CLI在05:25:32.597833结束、exit0。固定源码、前后owner及完整RAM绑定
均核准，报告SHA为`a05e8394019ea63a0ac28b5bf149f84980144ea00bf755c515420d75f157e593`。
保存凭据34831字节，另核其完整摘要及与pre-guest-loader相等的RAM绑定。

窗口检查仍通过27段原始/live函数、5752字节及字段/计数复读，窗口表从1094的7项
变为8项，屏幕数组从1项增至3项：

| 窗口 | 所属 | content visible | window visible | 屏幕数组 |
|---:|---|---|---|---|
| 9 | Installer Progre122 | true | true | 是 |
| 10 | Installer Progre122 | false | true | 是 |
| 8 | MenuBarAgent272 | false | false | 否 |
| 2 | 内部窗口 | false | true | 是 |

其余4项无客户端connection。不能因为window10位于屏幕数组就忽略其content
visible=false，也不能把MenuBarAgent进程存在当作菜单栏可见。

本轮进程表已观察到Installer Progre122、WindowServer163、loginwindow168及
MenuBarAgent272，分别取得6/70/11/7份线程保存状态，所选进程没有thread_error。
安装进度TID544和MenuBarAgent TID2019主线程保存链含AppKit/CFRunLoop；
loginwindow168/TID672仍在NSXPCSharedListener/ViewBridge辅助服务同步等待链。
本次所选桌面名字中仍未观察到Dock、Finder、SystemUIServer。

原生字段采集结束05:24:30.072635，窗口检查结束05:25:32.382047；图像时点更早。
这些不是同一原子快照，没有核具体窗口与该次render的关联，也不以保存帧推断
当前CPU正在执行某条指令或永久死锁。

## 保存与下一步

12项证据包含原PPM压缩归档、无像素变更的PNG、guardian记录、正式CLI/退出凭据、
完整原生报告、独立保存凭据及验证脚本；压缩前后摘要均核准。本轮不改运行源码、
Guest磁盘或原启动预算，仍只有992一个QEMU，1032未启动，既有串行衔接继续。

下一步核ViewBridge辅助服务启动/回复、安装进度程序退出、Dock/Finder/SystemUIServer
出现及实际桌面/应用输入。不得以本次Logo/进度条替代这些后续验收。

[12项图像与原生窗口证据](../macos/portable-el1/evidence/2026-11-22-live-installer-progress/manifest.json)
