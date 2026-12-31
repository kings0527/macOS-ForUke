# Dynamic Island (26C5035r)

On-demand Dynamic Island for Xiaomi Pad 7 (`uke`) macOS 27.3 (`26C5035r`).
The setup tool patches the **installed** `/System/Library/CoreServices/MenuBarAgent.app`
copy in volatile storage (no proprietary Apple binary is shipped), ad-hoc signs it,
and uses `uke-bind-mount` to bind-mount the staged patched app over the original.

## Build & install (on device, as root)

```sh
mkdir -p /private/var/ngpu/npu/bin /Library/LaunchDaemons
clang -O2 -Wall -Wextra /path/to/uke_island_setup.c -o /private/var/ngpu/npu/bin/uke-island-setup
codesign --force --sign - --timestamp=none --pagesize 16384 /private/var/ngpu/npu/bin/uke-island-setup

# NOTE: uke-bind-mount carries the private com.apple.private.bindfs-allow
# entitlement. A freshly compiled binary whose CDHash is not in the kernel
# trustcache is killed by AMFI (Killed: 9). Reuse a trustcache-registered
# binary, or add the new CDHash to the trustcache first.
clang -O2 -Wall -Wextra -arch arm64 /path/to/uke_bind_mount.c -o /private/var/ngpu/npu/bin/uke-bind-mount
codesign --force --sign - --timestamp=none \
  --entitlements /path/to/uke-bind-mount.entitlements /private/var/ngpu/npu/bin/uke-bind-mount

install -m 644 -o root -g wheel /path/to/org.unixnu.dynamic-island.plist \
  /Library/LaunchDaemons/org.unixnu.dynamic-island.plist
launchctl bootout system/org.unixnu.dynamic-island 2>/dev/null || true
launchctl bootstrap system /Library/LaunchDaemons/org.unixnu.dynamic-island.plist
```

## Requirements

- Kernel with bindfs enabled and the `bindfs` path support patch applied.
- Exact 26C5035r `MenuBarAgent` binary (size 15,876,048 bytes). Other builds
  are rejected by the setup tool (`unsupported MenuBarAgent build`).
- `uke-island-setup` must run as root (the LaunchDaemon does this at boot).
- Disable: `touch /private/var/db/uke-dynamic-island-disabled` then
  `killall -9 MenuBarAgent`.
- Verify: `stat -f '%N %T' /System/Library/CoreServices/MenuBarAgent.app` shows
  `bindfs`.
- **TrustCache**: the known-good binary from the r24 vendor_boot has CDHash
  `181683a7fbc26a77e24c1034a867243a8915e032`. `uke_island_setup` (no private
  entitlement) compiles and runs on its own; only `uke-bind-mount` needs its
  CDHash in the trustcache. Until a prebuilt signed binary is delivered via
  OTA, public users may need to register the new CDHash in
  `/Library/Application Support/UniXNUUpdater/trust-registry.json` and repack
  the trustcache before the bind mount succeeds. Our own build of
  `uke_bind_mount.c` was verified to compile and be rejected by AMFI
  (`Killed: 9`) when not in the trustcache (2026-12-30, tablet); the existing
  in-trustcache binary mounted successfully.
