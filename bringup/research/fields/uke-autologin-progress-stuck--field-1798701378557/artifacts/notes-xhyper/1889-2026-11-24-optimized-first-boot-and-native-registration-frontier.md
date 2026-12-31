# 1889：优化1760首次实际启动与原生注册边界

1877已提交并推送`d1cf2c9b8e8ce0177fd4e47d9defb73307ce3828`，1879独立核远端一致、原138无关修改和当前／未来各172冻结工具未变。

## 已完成的交接和实际执行

原1640按原六小时预算正常结束，6GiB RAM完整归档，独立回读SHA
`3897b8bfb889ac5d17937e0a9a7a445a5027c42621e238613b785600fdd771d2`。
原ram-preservation于10:46:54确认release通过、holder_absent；原guardian和holder均自然exit0。
1880只读准入完整流式再核归档、时钟、容量及冻结文件；1881通过1787唯一明确入口启动一次。
10:49:29建立新guardian；新6GiB memfd inode38358334，与旧38365731不同，全量零检查通过。
启动前实际loader101711872字节、XHyper370302字节均与源全文相等，优化binary SHA为
`c51398451daf962bcabcfc7257dcf317affd566df390468d080fdf58f67c7e44`。
独立磁盘绑定和NVRAM loader校验通过后，10:51:28只恢复Guest一次，新六小时截止为16:51:28。
1871另进程实际核QEMU3515768／ticks184990092、guardian3515695／ticks184984381、holder3515699／ticks184984883、完整rw-s RAM映射及真实收据，自然exit0。
这是新实例的实际启动，不是准备计划或延长旧实例预算；还不是完整macOS启动验收。

## 新实例已到launchd，优化驱动注册仍待验

实际串口有Darwin27.0.0／xnu13432.1.9 RELEASE_ARM64_VMAPPLE、系统根卷及cryptex根哈希核验、hello from launchd.1及原生nvram sync返回0。
这些仅是保留串口标记，不能由sync行推导优化驱动方法被调用或重启持久性。
1883在启动约113秒时重新遍历179个注册节点，唯一IODTNVRAM及handler均匹配原始／live契约，controller指针仍为0。
1885另进程重新核39段原始／live代码、node→handler→controller字段，并独立解码新旧driver／AuxKC字段；当前指针仍0。
早期空指针是实际观察，不是驱动永远不会注册；没有将null当作优化驱动已加载或回退为旧驱动。
首份10:53:28画面为640×480默认显示提示，尚无Guest render，不能验收桌面。

## 失败记录和固定后续观察

1884生成报告时重复关键字，Python在执行前语法拒绝；失败脚本未改写，完整unit日志和SHA保留。
1885另建脚本，先编译核准再单独执行；条件化报告方法数及版本，不对空对象标记三方法成功。
1871执行前包装器一次使用错误pin键名而拒绝，实际1871程序未启动；改用现有executor_sha256字段后，唯一1871unit自然exit0。
1888固定于新实例开始十分钟后11:01:28只读观察一次，期间只核原QEMU／guardian实际身份；本记录时unit3516230实际活着。
这不是重复输入、自动重启或失败重试。1888完成后另做独立验收；当前不能当作已执行或通过。

单Guest、单vCPU、静态1:1、无FEAT_NV、原始26A428内核保持。guardian仍为唯一QMP owner，实例guardian40%／holder10%、两部分总内存10GiB、宿主swap0、Restart=no；只读观察另限CPU10%／内存1GiB。
优化驱动实际注册、原生完整NVRAM集合、完整桌面、普通应用窗口／输入及真实重启持久性继续待验。
新实例没有重放旧Return或提交新的Guest输入。

[证据目录](../macos/portable-el1/evidence/2026-11-24-optimized-first-boot/)提供来源／存储SHA和无损压缩；原始串口全文仅在外部保存。
本提交没有生产或测试代码修改；Apple原始代码、RAM、磁盘、NOR、变量原值和凭据不入库。
