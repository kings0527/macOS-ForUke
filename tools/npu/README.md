# Hexagon NPU / ANE userland (SM7675 `uke`)

Userland half of the NPU / Apple Neural Engine bridge. These binaries live in
`/private/var/ngpu/npu/` and are started by the three LaunchDaemons in this
directory.

## Installed paths (what `scripts/check-userland-components.py` checks)

```text
/private/var/ngpu/npu/bin/x1e-aned
/private/var/ngpu/npu/bin/x1e-npud
/private/var/ngpu/npu/bin/x1e-ane-stat
/private/var/ngpu/npu/bin/x1e-npu-bench
/private/var/ngpu/npu/bin/uke-bind-mount
/private/var/ngpu/npu/bin/uke-island-setup
/private/var/ngpu/npu/npu-bootstrap.sh
/private/var/ngpu/npu/lib/libcdsprpc.dylib
/private/var/ngpu/npu/lib/libX1EAneBridge.dylib
/private/var/ngpu/npu/dsp/libx1e_npu_skel.so
/Library/LaunchDaemons/com.x1e.aned.plist
/Library/LaunchDaemons/org.unixnu.npu-bootstrap.plist
```

`npu-bootstrap.sh` symlinks `uke-island-setup`, `uke-bind-mount`, `x1e-*` into
`/usr/local/bin` (and `x1e-aned` into `/usr/local/libexec`), brings up the CDSP
PAS (`debug.x1e_cdsp_pas=11`), enables the coherent fast path, then execs
`x1e-npud`.

## Source & build

The userland sources are not vendored here; they live in the upstream reference
tree **`sqlsec/Snapdragon-Hackintosh`**, pinned at:

```text
https://github.com/sqlsec/Snapdragon-Hackintosh
commit c0d3d9870e02ab16f64d8cd9a497426002b2ec89
```

Files used: `tools/cdsp-npu/` (`libcdsprpc.c`, `npud/x1e_npud.c`, `npu_skel.c`,
`ane_system/x1e_aned.mm`, `ane_bridge/X1EAneBridge.mm`, `ane_bridge/x1e_ane_stat.c`,
`x1e_npu_bench.c`, `build.sh`) plus headers from
`tools/stage1-kc/native-cdsp/` and `tools/stage1-kc/native-display/`.
Those files are BSD-2-Clause-Patent; see the upstream tree for the full license.

```sh
# On the tablet (or any macOS host), fetch the pinned sources:
sh tools/npu/fetch-x1e-sources.sh /private/var/ngpu/npu-src

# Build the host binaries on an arm64 Mac (see upstream tools/cdsp-npu/build.sh):
cd /private/var/ngpu/npu-src/tools/cdsp-npu
cp ../../tools/npu/x1e-aned.entitlements ane_system/x1e-aned.entitlements
sh build.sh
```

`build.sh` produces `libcdsprpc.dylib`, `x1e-npud`, `x1e-aned`, `x1e-ane-stat`
and the Hexagon skeleton `libx1e_npu_skel.so`. Copy the files into the
`/private/var/ngpu/npu/` layout above (`libX1EAneBridge.dylib` and
`x1e-npu-bench` are built from the same source tree; both are required by the
bootstrap/telemetry flow). `libX1EAneBridge.dylib` must be ad-hoc signed and
`x1e-aned` must be signed with `x1e-aned.entitlements`.

Then install the daemons:

```sh
install -d /private/var/ngpu/npu/bin /private/var/ngpu/npu/lib /private/var/ngpu/npu/dsp
install -m 755 npu-bootstrap.sh /private/var/ngpu/npu/npu-bootstrap.sh
install -m 644 com.x1e.aned.plist /Library/LaunchDaemons/com.x1e.aned.plist
install -m 644 org.unixnu.npu-bootstrap.plist /Library/LaunchDaemons/org.unixnu.npu-bootstrap.plist
launchctl bootout system/org.unixnu.npu-bootstrap 2>/dev/null || true
launchctl bootstrap system /Library/LaunchDaemons/org.unixnu.npu-bootstrap.plist
launchctl kickstart -k system/org.unixnu.npu-bootstrap
```

## Prerequisites / current status

- **Kernel prerequisite**: this userland needs the SM7675 CDSP remoteproc and
  `X1ECdsp` / `ANEDriver` / `H11ANEIn` kernel support. That kernel driver is
  present in the maintainer tree but **is not yet part of this public device
  repository**, so on a stock public build the NPU/ANE daemons will not attach
  until the driver is upstreamed. The detector still reports the userland state
  so agents can see what is missing once the kernel side lands.
- **Proprietary firmware**: `npu-bootstrap.sh` expects
  `/usr/local/lib/dsp/fastrpc_shell_unsigned_3` from the device's
  `vendor/dsp/cdsp` dump (see `proprietary-files.txt`); never commit it.
- Disable flags: `/private/var/db/x1e-npu-disabled`,
  `/private/var/db/x1e-ane-disabled`.
- The Dynamic Island patcher (`tools/dynamic-island/`) does **not** need the
  NPU daemon; it only needs bindfs plus the exact 26C5035r `MenuBarAgent`.
