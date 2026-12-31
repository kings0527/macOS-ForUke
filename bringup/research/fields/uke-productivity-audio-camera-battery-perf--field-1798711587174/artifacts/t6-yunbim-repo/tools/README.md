# tools

| 文件 | 说明 |
| --- | --- |
| `pack-vendor-boot.py` | 用原厂 `vendor_boot.img` + 压缩后的 UEFI `payload.uefi` 生成 96 MiB 的 `vendor_boot_uke.img`（用于从源码构建的负载） |
| `repack-payload.py` | 从现有 UKE `vendor_boot` 复用 payload：可配合 `--base-vendor-boot` 使用自备原厂 `vendor_boot.img` 的 DTB/bootconfig/vbmeta，替换 Data 种子、清理诊断启动参数和 Tools 菜单后重新打包 |
| `unixnu/vendor_boot.py`、`unixnu/util.py` | 取自 UniXNU（BSD-2-Clause-Patent）的 Android vendor_boot v4 解析/打包实现，保留原版权 |

## 依赖

- Python 3.10+
- `mtools`（`mcopy` / `mtype`；macOS `brew install mtools`，Linux `apt install mtools`）
- EDK II `TianoCompress`（`uefi-uke/Mu_Basecore/BaseTools/Source/C/bin/TianoCompress` 或自行编译 BaseTools）
- 可选的 `data-seed-generic.dbr` 由 `UniXNU/scripts/make-macos-data-seed.py` 生成（需 macOS root 权限与 IPSW 解密系统卷）

## 常用命令

```bash
# 复用发布版 vendor_boot 中的负载，换通用种子并去掉屏幕诊断参数
python3 tools/repack-payload.py \
  --vendor-boot vendor_boot_uke.img \
  --seed data-seed-generic.dbr \
  --tiano /path/to/TianoCompress \
  --output vendor_boot_uke_clean.img

# 使用自备原厂 vendor_boot.img 的 DTB/bootconfig/vbmeta 作为固件基线
python3 tools/repack-payload.py \
  --vendor-boot vendor_boot_uke.img \
  --base-vendor-boot /path/to/stock/vendor_boot.img \
  --seed data-seed-generic.dbr \
  --tiano /path/to/TianoCompress \
  --output vendor_boot_uke_local.img

# 用原厂 vendor_boot.img + 自行构建的 payload.uefi 生成完整镜像
python3 tools/pack-vendor-boot.py \
  --stock vendor_boot.img \
  --payload payload.uefi \
  --output vendor_boot_uke.img
```

`repack-payload.py` 从 `--vendor-boot` 读取 payload；`--base-vendor-boot` 未指定时等于 `--vendor-boot`，指定后仅替换输出镜像的 DTB、vendor ramdisk table、bootconfig 与 vbmeta 来源。脚本默认会去掉内核参数 `-v`、`-uketextconsole`、`debug=0x14a`，把菜单标题改为 `macOS 27.3`，并删除 `Tools` 菜单；`--no-quiet` 可保留原样。