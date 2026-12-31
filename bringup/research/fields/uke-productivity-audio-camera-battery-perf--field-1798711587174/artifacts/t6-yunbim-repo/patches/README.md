# 上游基线与补丁

本目录的补丁都相对**公开上游提交**生成，已在干净上游源码树上通过 `git apply --check`。补丁只包含源码修改，不包含 Apple IPSW、原厂完整固件、trust cache 或构建缓存。

| 补丁 | 上游仓库 | 基线提交 | 内容 |
| --- | --- | --- | --- |
| `UniXNU-uke.patch` | `https://github.com/Allenwdk/UniXNU-uke` | `84197ad85a0c9a952d012ae9fafd451cd2c437e1` | UKE 板级配置、XNU/驱动补丁、音频/按键/电源/显示/网络/SEP 等完整适配 |
| `UniXNU-m-uefi.patch` | `https://github.com/Allenwdk/UniXNU` | `60e666ab5a4f4a7eba4510e2f93a6452bb5dab1f` | `UniXNUPkg` UEFI 菜单、按键导航、背光、关机/重启；已移除屏幕诊断输出 |
| `uefi-uke.patch` | `https://github.com/Allenwdk/uefi-uke` | `8044f8f1de532e00c96e29141e563f7d5020700d` | UKE UEFI 平台、PON 复位库、按键 DXE；已移除 `UKEDBG` / `UKEHEAP` 等调试打印 |
| `UniXNU-core.patch` | `https://github.com/TongHuaQWQ/UniXNU` | `daafee36c6f16d3d0734cf403170e074755ea6cb` | 构建脚本修正（Adreno 头文件目录、LTO 符号列表、v4 boot 签名大小清理等） |

## 应用方法（推荐目录布局）

把四个仓库放在同一个工作目录下，例如：

```text
workspace/
├── UniXNU/          # 或 UniXNU-m，按上游构建文档选择对应核心树
├── UniXNU-m/        # Allenwdk/UniXNU，提供 UniXNUPkg 与 DarwinBootPkg
├── UniXNU-uke/      # 板级仓库
└── uefi-uke/        # UEFI 固件仓库
```

```bash
git clone https://github.com/TongHuaQWQ/UniXNU.git UniXNU
git -C UniXNU checkout daafee36c6f16d3d0734cf403170e074755ea6cb
git -C UniXNU apply /path/to/UniXNU-uke-macos/patches/UniXNU-core.patch

git clone https://github.com/Allenwdk/UniXNU.git UniXNU-m
git -C UniXNU-m checkout 60e666ab5a4f4a7eba4510e2f93a6452bb5dab1f
git -C UniXNU-m apply /path/to/UniXNU-uke-macos/patches/UniXNU-m-uefi.patch

git clone https://github.com/Allenwdk/UniXNU-uke.git UniXNU-uke
git -C UniXNU-uke checkout 84197ad85a0c9a952d012ae9fafd451cd2c437e1
git -C UniXNU-uke apply /path/to/UniXNU-uke-macos/patches/UniXNU-uke.patch

git clone https://github.com/Allenwdk/uefi-uke.git uefi-uke
git -C uefi-uke checkout 8044f8f1de532e00c96e29141e563f7d5020700d
git -C uefi-uke apply /path/to/UniXNU-uke-macos/patches/uefi-uke.patch
```

`uefi-uke` 构建时，`Platforms/Xiaomi/UniXNUPkg` 与 `Platforms/Xiaomi/DarwinBootPkg` 需要指向 `UniXNU-m` 对应目录。补丁不包含开发机上的绝对路径符号链接，请自行创建相对链接：

```bash
ln -s ../../../UniXNU-m/package/UniXNUPkg uefi-uke/Platforms/Xiaomi/UniXNUPkg
ln -s ../../../UniXNU-m/drivers/DarwinBoot/DarwinBootPkg uefi-uke/Platforms/Xiaomi/DarwinBootPkg
```

## 说明

- `UniXNU-core.patch` 不包含针对某台开发机 Python 路径的临时修改（例如写死的 `/usr/local/bin/python3`）；请按本机环境设置 `PYTHON_COMMAND` 与 `PATH`。
- `uefi-uke` 的 `Resources/DTBs/uke.dtb`、`Binaries/`、`Mu_Basecore/`、`OpensslLib/openssl` 子模块等不属于本补丁；按上游 [uefi-uke](https://github.com/Allenwdk/uefi-uke) / [UniXNU](https://unixnu.com) 文档初始化。
- 构建镜像还需要外部输入（Apple IPSW 解密镜像、设备 unique chip id、运行时生成的 owner trust bundle / GPU addon、原厂 `vendor_boot.img` 等）；它们不应提交到仓库，也不在本仓库中。
- `UniXNU-uke.patch` 中新增的 XNU 补丁文件是 `patches/xnu-12377/macos-owner-data-rootdata.patch`，用于让直接挂载的 Data 卷带上 `MNTK_SYSTEMDATA` 并设置 `MNT_DONTBROWSE`；补丁中保留了原有署名行，不影响补丁内容。
- 如果只需要刷入预构建镜像，无需从补丁重新构建；直接按根目录 README 安装。完整构建步骤见 [`../docs/source-build.md`](../docs/source-build.md)。