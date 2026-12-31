# 1610：同一实例显示苹果标志和启动进度条

## 实际突破

1606成果`8fab5c4`已推送且远端mac分支独立复验相等。本轮同一1532的原guardian
于北京时间11月23日23:11:15取得1920×1080、23672个非黑像素的实际画面；
render完成4，截图已经打开确认是苹果标志和进度条。不是历史实例截图、合成图
或新Guest结果。此前1606记录的全黑是较早观察，以下检查点明确更新当前状态。

首帧1557观察器实际触发一次，保存原guardian收据／PPM、无损PNG及一次原生
窗口采样，随后实际exit0。没有因其退出而重启或继续等待同一“首帧”事件。
补充汇总最初假定结束后的transient unit仍保留ExecStart，因属性已被systemd收集
而断言失败；未写证据目录或改变Guest。原失败另存，后续以不可变启动命令／SHA、
原启动journal、完成状态和实际PID已消失核对观察器身份，不重建或重启该服务。

截图：`/home/planck/xhyper-macos-20261123-231115.png`；
`/home/planck/xhyper-macos-latest.png`同时更新。可在Windows PowerShell下载到桌面：

```powershell
scp -P 12319 planck@sz.frp.one:/home/planck/xhyper-macos-20261123-231115.png "$([Environment]::GetFolderPath('Desktop'))\xhyper-macos-20261123-231115.png"
```

## 独立验收

1608独立核首帧服务真实inactive／exit0、观察子进程exit0、同一owner／RAM绑定、
原guardian收据与归档PPM／PNG逐像素一致，重新计算RGB SHA、非黑像素数及bbox；
截图前后均running，render均已实际完成。原1555观察源码107项与当前接收器1576
源码107项分别核准；没有把两个包混称同一套源码或热换guardian。

同次独立复读核153条历史／156条当前进程记录、10挂载、3个缓存锚点、442个
原始／live代码点、27段窗口函数；7个缓存点未解析。当前原生窗口表中，Installer
Progress122拥有window8／9：两者window_visible为true，window8同时content_visible
为true；onscreen总数3含一条无应用归属背景。没有把所有onscreen窗口都当成应用。

loginwindow667保存链已从先前待安装包查询推进到NSXPCSharedListener／ViewBridge
辅助服务连接及AppKit激活事件。原记录中又出现ViewBridgeAuxili309，原265仍在。
这些是保存调用链，不能证明当前PC、RPC完成或首次非黑画面的唯一因果。

这里验收的是可见启动画面和原生Installer窗口。Finder／Dock／SystemUIServer
尚未出现在该次选中进程中；普通应用窗口、完整桌面和应用内输入仍未验收，未据此
投递键盘／鼠标输入。此前原生完整NVRAM集合重载／NOR同步／重启持久性也保持待验。

## 接续与约束

1609已针对实际loginwindow／WindowServer／Installer Progress和动态发现的两条
ViewBridge辅助进程派发下一次有界只读观察；独立接收结果尚待后续检查。
1559系统与1579原生观察保持原23:28两小时采样点；原11月24日03:28:14截止不变。
单Guest／单vCPU、vCPU:pCPU为1:1、无FEAT_NV、静态隔离、唯一QMP guardian以及
原CPU／内存限制保持。没有生产代码变更或新人工测试；独立原始／live复读及图像
逐像素检查通过。不以当前突破宣称完整目标完成，继续推进实际会话启动。

## 逐行变更说明

本轮仅更新路线、索引、治理记录及真实证据，无生产源码或配置修改。外部观察／
接收器以manifest固定路径和SHA；下表逐行解释当前路线变化，本文和机械记录行不递归。

| 文件及行号 | 类型及旧／新内容 | 原因、行为影响及验证 |
|---|---|---|
| `doc/macos/portable-el1/README.md` 旧3 | 删除：## 当前：1606，安装服务与目录服务的实际依赖核准 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新3 | 新增：## 当前：1610，同一实例已显示苹果标志和启动进度条 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新4 | 新增：空行 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新5 | 新增：1532在11月23日23:11:15实际显示苹果标志与启动进度条：1920×1080、23672非黑 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新6 | 新增：像素／render4，已打开核图并独立验证收据、PPM和PNG逐像素一致。原生Installer | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新7 | 新增：Progress122的window8／9已进入可见数组，window8同时content_visible为true。 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新8 | 新增：独立核3缓存锚点／442代码点／27窗口函数，7缓存点未解析；loginwindow保存链 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新9 | 新增：推进至NSXPCSharedListener／ViewBridge连接和AppKit激活事件。首帧观察器一次完成 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新10 | 新增：并实际exit0；下一次辅助服务采样已派发，原23:28系统／原生采样继续。 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新11 | 新增：完整桌面、普通应用窗口和输入、完整NVRAM集合重载／NOR同步及重启持久性仍待验。 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新12 | 新增：原预算、单vCPU、静态隔离、唯一guardian和资源上限保持；见&#91;1610截图、实际窗口与验证边界&#93;(../../commit_doc/1610-2026-11-23-visible-installer-boot.md)。 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新13 | 新增：空行 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |
| `doc/macos/portable-el1/README.md` 新14 | 新增：### 1606：安装服务与目录服务的实际依赖核准 | 同步同一1532真实非黑启动／可见Installer和剩余边界，1608逐像素与原始代码复核通过；不改变生产行为或原预算 |

[实际截图、原生窗口与独立接收证据](../macos/portable-el1/evidence/2026-11-23-visible-installer-boot/manifest.json)。
