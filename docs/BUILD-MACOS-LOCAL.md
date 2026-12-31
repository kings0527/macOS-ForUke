# macOS (Xcode) 本地构建方案

> **重要建议**：如果你只是想为小米平板 7 (`uke`) 出包或日常更新，**请优先使用 [`docs/BUILD-GITHUB-ACTIONS.md`](BUILD-GITHUB-ACTIONS.md)（纯 Linux 云端 8 分钟零排队）**。
> 仅当你拥有 Apple Silicon / Intel Mac 且需要在本地构建 **16K 内核**、**`NativeAdrenoMetalV2.bundle`** 或 **本地 APFS Data Seed (`data.dbr`)** 时，再使用本方案。
>
> *(注：旧版 `docs/MACOS-BUILD.md` 是早期 4 KiB `uke_defconfig` 历史笔记，已废弃，请一律以本文档为准。)*

---

## ⛔ Gate 0：强制拉取最新代码（禁止跳过！）

> **未执行拉取最新代码前，AI Agent 严禁开始编译或排错！** 绝大多数编译失败（Apple `ld64` 弱符号、Mesa `meson`、8+128 GB 兼容、Apple ID 登录等）都已在最新 `main` 中修复。

```sh
mkdir -p ~/unixnu-work && cd ~/unixnu-work

# 1. 设备仓（强制拉取最新 main）
if [ -d UniXNU-uke-macOS/.git ]; then
  git -C UniXNU-uke-macOS fetch origin && git -C UniXNU-uke-macOS pull --ff-only origin main
else
  git clone https://github.com/TongHuaQWQ/UniXNU-uke-macOS.git
fi

# 2. UniXNU 核心仓（macos 分支）
if [ -d UniXNU/.git ]; then
  git -C UniXNU fetch origin && git -C UniXNU pull --ff-only origin macos
else
  git clone -b macos --recurse-submodules https://github.com/TongHuaQWQ/UniXNU.git
fi

# 3. SM7675 共享 SoC 层（锁定 feeds.toml 指定 commit）
python3 - <<'PY' > /tmp/sm7675.txt
import tomllib
d = tomllib.load(open("UniXNU-uke-macOS/feeds.toml", "rb"))
s = next(x for x in d["source"] if x["name"] == "sm7675")
print(s["git"]); print(s["commit"])
PY
SM_URL=$(sed -n 1p /tmp/sm7675.txt)
SM_SHA=$(sed -n 2p /tmp/sm7675.txt)
if [ ! -d UniXNU-sm7675-common/.git ]; then
  git clone "$SM_URL" UniXNU-sm7675-common
fi
git -C UniXNU-sm7675-common fetch origin "$SM_SHA" || git -C UniXNU-sm7675-common fetch origin
git -C UniXNU-sm7675-common checkout "$SM_SHA"

# Gate 0 验收：必须向用户确认最新 commit hash
echo "UniXNU-uke-macOS: $(git -C UniXNU-uke-macOS rev-parse --short HEAD)"
echo "UniXNU (macos):   $(git -C UniXNU rev-parse --short HEAD)"
echo "sm7675-common:    $(git -C UniXNU-sm7675-common rev-parse --short HEAD)"
```

---

## Step 1：安装 macOS 宿主机依赖

1. 安装完整版 **Xcode**（并同意许可）：
   ```sh
   sudo xcode-select -s /Applications/Xcode.app/Contents/Developer
   sudo xcodebuild -license accept
   xcodebuild -version
   ```
2. 通过 Homebrew 安装必备工具（含高通分区流式提取与 Mesa 构建工具）：
   ```sh
   brew install python@3.12 llvm lld dtc mtools cmake ninja unifdef \
                erofs-utils e2fsprogs zstd pkg-config bison flex glslang openssl@3 ipsw
   export PATH="$(brew --prefix)/opt/python@3.12/bin:$(brew --prefix)/opt/llvm/bin:$PATH"
   ```

---

## ⛔ Step 2：本地高通驱动与固件提取（完整照搬 Actions 方法，严禁 AI 乱拼！）

> **必看警示**：
> - **必须使用国行 CN ROM（`--rom cn`，`OS2.0.8.0.VOZCNXM`）**，否则缺少 `nanosic/MCU_Upgrade.bin`（`82,740 B`）与国行 `devauth` TA（`147,544 B`），磁吸键盘将 60 秒断连。
> - 如果 macOS 上 `erofs-utils` 的 `dump.erofs` 不可用，可改用 GitHub Actions `fetch-xiaomi-firmware.yml` 或 WSL/Linux 提取后把 `.cache/firmware` 目录整包拷回 Mac。
> - **绝不可**将 `.cache/firmware/` 提交到 Git。

```sh
cd ~/unixnu-work/UniXNU-uke-macOS

# 1. 参考 Actions fetch-xiaomi-firmware.yml，直接流式从小米官方 CDN 提取国行固件
python3 scripts/fetch-xiaomi-firmware.py \
  --rom cn \
  --partitions bluetooth,modem,vendor,odm \
  --out .cache/firmware

# 若本地已下载国行卡刷包 .zip，也可直接指定路径：
# python3 scripts/fetch-xiaomi-firmware.py --url /path/to/uke-ota_full-OS2.0.8.0.VOZCNXM.zip --partitions bluetooth,modem,vendor,odm --out .cache/firmware

# 2. 同步 Adreno 732 GPU 固件到 UniXNU 核心仓路径
mkdir -p ../UniXNU/.cache/firmware
cp -a .cache/firmware/uke-gpu ../UniXNU/.cache/firmware/

# 3. 拉取锁定的 Wi-Fi (ath11k) 与视频硬解 (QcomIris) 源码
python3 drivers/Ath12kWifi/tools/fetch-sources.py
python3 drivers/QcomIris/tools/fetch-sources.py

# 4. 固件验收（确认关键文件均存在且非空）
ls -lh .cache/firmware/uke-gpu/gen71100_sqe.fw \
       .cache/firmware/uke-video-4.0.4/vpu30_2v.mbn \
       .cache/firmware/wcn6750/amss.bin \
       .cache/firmware/qca/msbtfw12.mbn \
       .cache/firmware/nanosic/MCU_Upgrade.bin \
       .cache/firmware/devauth/devauth.mdt
```

---

## Step 3：本地构建 16K 内核、GPU 插件与 Data Seed

### 3.1 构建原生 16K 内核（8 GB 主力 + 12 GB 自动兼容）
```sh
cd ~/unixnu-work/UniXNU
./unixnu fetch xnu libplatform libdispatch AvailabilityVersions libpthread corecrypto-2023 IOStorageFamily -D ../UniXNU-uke-macOS
./unixnu ipsw fetch -D ../UniXNU-uke-macOS

# Pass 1: Bootstrap
./unixnu defconfig bootstrap_defconfig -D ../UniXNU-uke-macOS
./unixnu build kernel --skip-prelink -D ../UniXNU-uke-macOS

# Pass 2: 正式 16K 内核
./unixnu defconfig uke-macos_defconfig -D ../UniXNU-uke-macOS
./unixnu tree -D ../UniXNU-uke-macOS
./unixnu build kernel -D ../UniXNU-uke-macOS
# 产物：out/uke/macos-27.3-uke/uke-macos_defconfig/kernel/kernel.macho
```

### 3.2 （可选）本地构建 `NativeAdrenoMetalV2.bundle`（Adreno 732 V3b + PR #102）
仅在改动 GPU 驱动时需要（不改 GPU 无需重编，也不需随内核重编）：
```sh
python3 ~/unixnu-work/UniXNU-uke-macOS/scripts/build-nativemetal-v2.py \
  --source /path/to/NativeMetal \
  --mesa /path/to/mesa \
  --mesa-build /tmp/build-mesa \
  --output /tmp/out-nmv2
```

### 3.3 （仅首次装机需要）本地构建 APFS Data Seed (`data.dbr`)
先确认平板存储容量（**8+128 GB 必须用 `--gib 80`，绝不能用 192**）：
```sh
cd ~/unixnu-work/UniXNU
# 256 GB -> --gib 192 | 128 GB -> --gib 80 | 512 GB -> --gib 400
sudo python3 scripts/make-macos-data-seed.py "$OS_IMAGE" build/macos-data-seed/data.dbr \
  --gib 192 \
  --volume-uuid BB2462E2-040E-4F82-9C69-CACB7A872551
```

### 3.4 合并 `kernel.macho` 到 `vendor_boot.img` 并刷入备用槽
参考 `AGENTS.md §5.4 Option 2` 重包 `vendor_boot_new.img`，刷入备用 A/B 槽（永不直接覆盖当前健康槽）：
```sh
fastboot flash vendor_boot_b /path/to/vendor_boot_new.img
fastboot --set-active=b
fastboot reboot
```

---

## ⛔ Step 4：首次进系统必做（跳过欢迎页 + 询问地区/时间/管理员密码 + 强制补齐用户态组件）

> **⚠️ 防用户态补丁丢失铁律**：本地编译刷完内核后，用户态组件不会自动落盘！
> 1. **跳过 Setup Assistant 欢迎页面直进桌面**：AI **必须先主动询问用户管理员密码、时区与地区语言**，再执行 [`docs/BUILD-GITHUB-ACTIONS.md` Step 3](BUILD-GITHUB-ACTIONS.md#-step-3首次进系统跳过欢迎页面直进桌面--询问地区时间管理员密码ai-必做)。
> 2. **强制补齐并体检全部用户态组件**（自动旋转、SEP 密码同步、灵动岛、Gunyah、`UniXNU Updater.app`）：
>    ```sh
>    sudo python3 scripts/install-userland-components.py --apply
>    python3 scripts/check-userland-components.py --strict
>    ```
>    全部通过后，打开 `/Applications/UniXNU Updater.app` 安装 **Apple ID / App Store / iCloud 套件**，后续即可脱离电脑无线 OTA 更新。
