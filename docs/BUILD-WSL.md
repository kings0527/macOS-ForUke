# Windows WSL2 (Ubuntu) 本地构建方案

> **重要建议**：如果你只是想为小米平板 7 (`uke`) 出包或更新，**请优先使用 [`docs/BUILD-GITHUB-ACTIONS.md`](BUILD-GITHUB-ACTIONS.md)（纯 Linux 云端 8 分钟零排队，零环境踩坑）**。
> 仅当你需要在 Windows 电脑本地修改内核代码、离线调试或自建 `kernel.macho` 时，再使用本 WSL2 方案。
>
> **⚠️ 能力边界（AI 必须先告知用户）**：
> - WSL2 可以完成：**高通固件流式提取、16K XNU 内核交叉编译、重包 `vendor_boot.img`**。
> - WSL2 **不能**直接生成 macOS `data.dbr`（需 `hdiutil`，请用 GitHub Actions `build-data-seed.yml`），也**不能**替代平板侧用户态组件安装！

---

## ⛔ Gate 0：强制拉取最新代码（禁止跳过！）

> **未执行拉取最新代码前，AI 严禁开始编译或排错！** 绝大多数编译报错和驱动问题都已在最新 `main` 中修复。

### 0.1 WSL2 基础要求
- 推荐使用 **WSL2 + Ubuntu 24.04 LTS**，至少 **40 GB 可用磁盘**（必须放在 WSL Linux 原生文件系统 `~/` 下，**严禁放在 `/mnt/c/`**，否则 IO 极慢且权限/大小写出错）、建议 **16 GB+ 内存**（或 `.wslconfig` 配足 swap）。

### 0.2 拉取或强制更新全部 4 个同级仓库
```sh
mkdir -p ~/unixnu-work && cd ~/unixnu-work

# 1. 设备仓（必须拉到最新 main）
if [ -d UniXNU-uke-macOS/.git ]; then
  git -C UniXNU-uke-macOS fetch origin && git -C UniXNU-uke-macOS pull --ff-only origin main
else
  git clone https://github.com/TongHuaQWQ/UniXNU-uke-macOS.git
fi

# 2. UniXNU 核心构建框架（macos 分支）
if [ -d UniXNU/.git ]; then
  git -C UniXNU fetch origin && git -C UniXNU pull --ff-only origin macos
else
  git clone -b macos --recurse-submodules https://github.com/TongHuaQWQ/UniXNU.git
fi

# 3. SM7675 共享 SoC 层（严格锁定到 feeds.toml 指定 commit）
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

# 4. Linux XNU 交叉工具链（必须带 macos27 arm64e 修复分支）
if [ -d xnu-linux-toolchain/.git ]; then
  git -C xnu-linux-toolchain fetch origin && git -C xnu-linux-toolchain pull --ff-only origin feat/macos27-arm64e-vtable-and-toolchain-fixes
else
  git clone -b feat/macos27-arm64e-vtable-and-toolchain-fixes https://github.com/TongHuaQWQ/xnu-linux-toolchain.git
fi

# Gate 0 验收：输出最新 commit 供核对
echo "UniXNU-uke-macOS: $(git -C UniXNU-uke-macOS rev-parse --short HEAD)"
echo "UniXNU (macos):   $(git -C UniXNU rev-parse --short HEAD)"
echo "sm7675-common:    $(git -C UniXNU-sm7675-common rev-parse --short HEAD)"
```

---

## Step 1：安装 WSL2 依赖与 `xnu-linux-toolchain`（含必打 `iig.cpp` PAC 补丁）

```sh
sudo apt-get update
sudo apt-get install -y \
  clang lld llvm llvm-dev libclang-dev cmake ninja-build unifdef \
  mtools device-tree-compiler bison flex python3 python3-pip git \
  erofs-utils e2fsprogs zstd curl pkg-config libblocksruntime-dev
```

安装 `xnu-linux-toolchain` 并编译带 **KERNEL `OSMemberFunctionCast` PAC 重签补丁** 的 `iig-real`（**照搬 `build-kernel-linux.yml`，缺少该补丁开机必触发 36 处 `IOService::_Dispatch` FPAC 崩溃**）：

```sh
export XNU_LINUX_PREFIX="$HOME/.local/xnu-linux"
cd ~/unixnu-work/xnu-linux-toolchain
./bootstrap.sh --prefix "$XNU_LINUX_PREFIX" --jobs "$(nproc)"

PREFIX="$XNU_LINUX_PREFIX"
CLT="$PREFIX/CommandLineTools/usr"
XTC="$PREFIX/XcodeDefault.xctoolchain/usr"
mkdir -p "$CLT/bin" "$CLT/libexec" "$XTC/bin" "$PREFIX/lib" "$PREFIX/llvm/bin"
for t in clang clang++ llvm-ar llvm-nm llvm-objcopy llvm-strip ld.lld; do
  p=$(command -v "$t" || true); [ -n "$p" ] && ln -sf "$p" "$XTC/bin/$t"
done
ln -sf "$(command -v clang)" "$PREFIX/llvm/bin/clang"
ln -sf "$(command -v clang++)" "$PREFIX/llvm/bin/clang++"
ln -sf "$PREFIX/bin/ld" "$CLT/bin/ld"
ln -sf "$PREFIX/bin/host-clang" "$CLT/bin/xnu-host-cc"
ln -sf "$PREFIX/bin/migcom" "$CLT/libexec/migcom"

# 编译 arm64e libcc_kext stub
cat <<'EOF' > /tmp/cc_kext_stub.c
int __cxa_atexit(void (*f)(void *), void *a, void *d) { (void)f; (void)a; (void)d; return 0; }
unsigned long long __llvm_profile_get_size_for_buffer_internal(const void *a, const void *b, const void *c, const void *d, const void *e, const void *f) { (void)a;(void)b;(void)c;(void)d;(void)e;(void)f; return 0; }
int __llvm_profile_write_buffer_internal(char *buf, const void *a, const void *b, const void *c, const void *d, const void *e, const void *f) { (void)buf;(void)a;(void)b;(void)c;(void)d;(void)e;(void)f; return 0; }
EOF
clang -target arm64e-apple-ios17.0 -c /tmp/cc_kext_stub.c -o /tmp/cc_kext_stub.o
llvm-ar rcs "$PREFIX/lib/libcc_kext_arm64e.a" /tmp/cc_kext_stub.o

# 编译打过 PAC 补丁的 iig-real（保留 iig.py.bak 供 HIDDriverKit 使用）
cp -f "$PREFIX/bin/iig" "$PREFIX/bin/iig.py.bak"
chmod +x "$PREFIX/bin/iig.py.bak"
IIG_COMMIT=$(python3 -c "import re; print(re.search(r\"IIG_PORT_COMMIT = '([0-9a-f]+)'\", open('$HOME/unixnu-work/UniXNU/scripts/linux/setup-toolchain.py').read()).group(1))")
rm -rf /tmp/iig-port && git init -q /tmp/iig-port
git -C /tmp/iig-port fetch -q --depth 1 https://github.com/Nyktis/iig-port "$IIG_COMMIT"
git -C /tmp/iig-port checkout -q FETCH_HEAD
patch -d /tmp/iig-port -p1 --batch --forward -i "$HOME/unixnu-work/UniXNU/scripts/linux/iig-port-darwin-target.patch"
python3 - /tmp/iig-port/iig.cpp <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
s = p.read_text()
if '#elif defined(KERNEL)' not in s:
    old = '<< "#else\\n"\n\t    << "#define SimpleMemberFunctionCast(cfnty, self, func) ({ union { typeof(func) memfun; cfnty cfun; } pair; pair.memfun = func; pair.cfun; })\\n"'
    new = (
        '<< "#elif defined(KERNEL)\\n"\n'
        '\t    << "#define SimpleMemberFunctionCast(cfnty, self, func) OSMemberFunctionCast(cfnty, &(self), func)\\n"\n'
        '\t    << "#else\\n"\n'
        '\t    << "#define SimpleMemberFunctionCast(cfnty, self, func) ({ union { typeof(func) memfun; cfnty cfun; } pair; pair.memfun = func; pair.cfun; })\\n"'
    )
    assert old in s, 'SimpleMemberFunctionCast #else block not found'
    p.write_text(s.replace(old, new, 1))
PY
LLVM_CONFIG=$(command -v llvm-config || command -v llvm-config-18 || command -v llvm-config-19)
LLVM_BINDIR=$($LLVM_CONFIG --bindir); LLVM_LIBDIR=$($LLVM_CONFIG --libdir)
IIG_RES=$("$LLVM_BINDIR/clang" -print-resource-dir)
"$LLVM_BINDIR/clang++" $($LLVM_CONFIG --cxxflags --ldflags) -std=c++17 \
  -DUNIXNU_CLANG_RESOURCE_DIR="\"$IIG_RES\"" \
  /tmp/iig-port/iig.cpp -Wl,-rpath,"$LLVM_LIBDIR" -lclang -ldl -o "$PREFIX/bin/iig-real"
ln -sf iig-real "$PREFIX/bin/iig"
ln -sf "$PREFIX/bin/iig" "$XTC/bin/iig"
export PATH="$XNU_LINUX_PREFIX/bin:$PATH"
```

---

## ⛔ Step 2：本地高通驱动与固件提取（完整照搬 Actions 方法，严禁 AI 自己乱拼！）

> **常见踩坑警示**：
> 1. **必须使用国行 CN ROM（`--rom cn`，`OS2.0.8.0.VOZCNXM`）**：国际版 ROM 缺少磁吸键盘的 `nanosic/MCU_Upgrade.bin`（`82,740 B`）与国行 `devauth` TA（`147,544 B`），会导致键盘 60 秒断连。
> 2. **严禁手动跳过或随便删改 `proprietary-files.txt`**，否则 GPU/VPU/Wi-Fi/蓝牙/触控固件缺失。
> 3. 提取后**绝对不要** `git add .cache/firmware`。

### 2.1 一键流式从小米官方 CDN 提取（与 `fetch-xiaomi-firmware.yml` 完全一致，无需下载整个 7 GB 卡刷包）
```sh
cd ~/unixnu-work/UniXNU-uke-macOS

# 流式提取 bluetooth, modem, vendor, odm 分区中的全部高通固件到 .cache/firmware/
python3 scripts/fetch-xiaomi-firmware.py \
  --rom cn \
  --partitions bluetooth,modem,vendor,odm \
  --out .cache/firmware

# 若本地已有下载好的国行卡刷包 .zip，也可直接指定本地文件/镜像 URL：
# python3 scripts/fetch-xiaomi-firmware.py --url /path/to/uke-ota_full-OS2.0.8.0.VOZCNXM.zip --partitions bluetooth,modem,vendor,odm --out .cache/firmware

# 必须同步 Adreno 732 GPU 固件到核心仓库路径
mkdir -p ../UniXNU/.cache/firmware
cp -a .cache/firmware/uke-gpu ../UniXNU/.cache/firmware/

# 必须拉取锁定的 Linux Wi-Fi (ath11k) 与视频硬解 (Iris) 开源驱动源码
python3 drivers/Ath12kWifi/tools/fetch-sources.py
python3 drivers/QcomIris/tools/fetch-sources.py

# 固件验收（确认关键文件全部就位）
ls -lh .cache/firmware/uke-gpu/gen71100_sqe.fw \
       .cache/firmware/uke-video-4.0.4/vpu30_2v.mbn \
       .cache/firmware/wcn6750/amss.bin \
       .cache/firmware/qca/msbtfw12.mbn \
       .cache/firmware/nanosic/MCU_Upgrade.bin \
       .cache/firmware/devauth/devauth.mdt
```

---

## Step 3：双阶段编译原生 16K 内核并合入 `vendor_boot.img`

```sh
export XNU_LINUX_PREFIX="$HOME/.local/xnu-linux"
export PATH="$XNU_LINUX_PREFIX/bin:$PATH"
cd ~/unixnu-work/UniXNU

# 1. 拉取 XNU 及组件源码与 IPSW 依赖
./unixnu fetch xnu libplatform libdispatch AvailabilityVersions libpthread corecrypto-2023 IOStorageFamily -D ../UniXNU-uke-macOS
./unixnu ipsw fetch -D ../UniXNU-uke-macOS

# 2. Pass 1: Bootstrap
./unixnu defconfig bootstrap_defconfig -D ../UniXNU-uke-macOS
./unixnu build kernel --skip-prelink -D ../UniXNU-uke-macOS

# 3. Pass 2: 正式 16K 内核构建（8 GB 主力 + 12 GB 自动兼容）
./unixnu defconfig uke-macos_defconfig -D ../UniXNU-uke-macOS
./unixnu tree -D ../UniXNU-uke-macOS
./unixnu build kernel -D ../UniXNU-uke-macOS

# 产物位置：
ls -lh out/uke/macos-27.3-uke/uke-macos_defconfig/kernel/kernel.macho
```

### 将 `kernel.macho` 合入现有 `vendor_boot.img` 并在 Windows 下刷入备用槽
1. 使用 `AGENTS.md §5.4 Option 2` 的 Python 重包脚本，把 `kernel.macho` 打进你平板导出的一份健康 `vendor_boot_base.img` → 生成 `vendor_boot_new.img`（自动重算 `__fips_hmacs` + LZMA 压缩，保留你的 `adt`/`vroot`/`gpuaddon`/`trustcache`）。
2. **WSL2 刷机防踩坑**：不要在 WSL2 里折腾 `usbipd` 透传 Fastboot，直接把 `vendor_boot_new.img` 拷到 Windows 目录（例如 `cp vendor_boot_new.img /mnt/c/uke-flash/`），在 **Windows PowerShell / CMD** 下刷入**备用槽**（如当前是 A 槽就刷 B 槽）：
   ```powershell
   fastboot flash vendor_boot_b C:\uke-flash\vendor_boot_new.img
   fastboot --set-active=b
   fastboot reboot
   ```

---

## ⛔ Step 4：刷入后必做（跳过欢迎页 + 询问地区/时间/管理员密码 + 强制补齐用户态组件）

> **⚠️ 防用户态补丁丢失铁律**：本地编译内核并重包 `vendor_boot.img` **完全不包含用户态组件**！
> 无论你是首次装机还是本地编译更新，进系统后**必须**完成：
> 1. **跳过 Setup Assistant 欢迎页面直进桌面**，且 AI **必须先向用户询问管理员密码、时区与地区语言**，再执行 [`docs/BUILD-GITHUB-ACTIONS.md` Step 3](BUILD-GITHUB-ACTIONS.md#-step-3首次进系统跳过欢迎页面直进桌面--询问地区时间管理员密码ai-必做)。
> 2. **强制补齐并体检用户态组件**（旋转、SEP 密码同步、灵动岛、Gunyah、`UniXNU Updater.app`）：
>    ```sh
>    sudo python3 scripts/install-userland-components.py --apply
>    python3 scripts/check-userland-components.py --strict
>    ```
>    直到 `--strict` 退出码为 `0` 才算装机/更新完成！
