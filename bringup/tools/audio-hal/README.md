# ShengAudio HAL（音频用户态，ABI v1）

7035m/7035n 的音频修复由两部分组成：

1. **用户态 HAL**：`ShengAudio.driver`，加入 addon 的 `Library/Audio/Plug-Ins/HAL/ShengAudio.driver/`（3 个文件），并把它 `Contents/MacOS/ShengAudio` 的 CDHash 插入 owner trustcache（seg3 12→13 项，+24 B）。
2. **内核 ADSP 存活**：bootarg `uke-sensors=0`，绕过缺失 `/private/var/root/uke-sensors.pack` 的 sensor RPC 路径，避免 sensors PD 崩 → ADSP 在 ~278 s 重置 → 音频和电池遥测一起冻结。

## 预编译 HAL（7035m/7035n 实际使用的版本）

`prebuilt/ShengAudio.driver/` 从 **yunbim/UniXNU-uke-macos v0.1.0** 提取：

| 项 | 值 |
| --- | --- |
| ABI | **v1**（`SHENG_AUDIO_VERSION 1`，与当前 clean 内核一致） |
| macOS arm64e | 是（`kAudioDeviceTransportTypeBuiltIn`，设备名 `Speaker`，2ch 输出 + 1ch 输入 48 kHz float32） |
| CDHash (SHA-256, 20 B) | `c2f5570d31cdc715ee90f82a49e55a34e03365c8` |
| 页面大小 | 签名脚本用 `--pagesize 4096`；**在 16K macOS 27.3 上是否被 AMFI 接受尚未实测** |

来源：`yunbim/UniXNU-uke-macos` v0.1.0；其 ABI v1 HAL 的源码对应 `Allenwdk/UniXNU-uke@84197ad`（PR #7，4×FS19xx speaker + mic）。源码副本在 `research/sources/audio-hal-Allenwdk/`。

## 7035m/7035n 的打包结果

- addon 40 → **43** 项（新增 `Contents/Info.plist`、`Contents/MacOS/ShengAudio`、`Contents/_CodeSignature/CodeResources`）。
- owner trustcache 451580 → **451604 B**，seg3 13 项；完整 trustcache sha 见 `manifests/candidate-7035m-report.json`。
- args 1023 B（达 DarwinBoot 上限），末尾 `... gpu-bundle-system=0 exec-log=1 bluetooth=1 uke-sensors=0`。
- 7035n 只把 `touch-hid=1` 改为 `touch-hid=2`，addon/trustcache/内核不变。

## 验证（7035n 刷入后）

```sh
system_profiler SPAudioDataType        # 应出现 ShengAudio / Speaker / Microphone；不再为空
ps -axo pid,user,comm | grep -i coreaudiod
ls -la /Library/Audio/Plug-Ins/HAL      # 应有 ShengAudio.driver
ioreg -c ShengAudio -r                  # 节点 active
ioreg -c ShengAudioUserClient -r        # 应非空（coreaudiod 已连接）
log show --last 2m --style compact --predicate 'process == "coreaudiod" OR process == "coreaudiod"' | grep -i -E 'ShengAudio|loaded|connected|version|error'
say "audio test" ; afplay /System/Library/Sounds/Glass.aiff   # 需要用户实际听声
dmesg | grep -E 'UKE AUDIO|ShengAudio|TSN|TDM|WCD939' | tail -30
```

- 若 `ShengAudio: loaded, not connected`：ABI 或 trust 校验失败；先确认 HAL 是 v1、CDHash 在 trustcache。
- 若 AMFI/`Code Signature Invalid`、插件未加载：在 macOS 上重新 **16K 签名**并更新 CDHash/trustcache，然后重打 7035m/n。示例（需在 macOS 上执行）：

  ```sh
  codesign --force --sign - --pagesize 16384 --identifier org.unixnu.sheng.audio /path/to/ShengAudio.driver
  codesign --verify --strict --verbose=4 /path/to/ShengAudio.driver
  # 取新的 CDHash，更新 make_7035m_audio.py 的 AUDIO_CDHASH，并重新打包/刷机
  ```

- 若 `ShengAudio` 已连接但无声：检查系统音量/输出设备选择、`system_profiler SPAudioDataType` 默认输出、HAL 的 volume/mute 属性、内核 TDM/amp 初始化日志；下一步需要 7035n 实机数据再定位。

## 重建 v1 HAL（macOS + Xcode）

```sh
git clone https://github.com/Allenwdk/UniXNU-uke.git
cd UniXNU-uke && git checkout 84197ad85a0c9a952d012ae9fafd451cd2c437e1
python3 scripts/build-sheng-audio-hal.py /tmp/audio-out arm64e-apple-macos27.0
# 若 27.0 SDK 不可用可试 arm64e-apple-macos26.0；产物在 /tmp/audio-out/ShengAudio.driver + trust.json
```

`UniXNU/UniXNU-sheng` main 已是 ABI v2（`SHENG_AUDIO_VERSION 2`），不能直接配当前 v1 内核（会 `loaded, not connected`）。本目录 `research/sources/sheng-main/` 只为后续升级内核/ABI 参考。
