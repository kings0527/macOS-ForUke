# Prebuilt userland binaries (OTA source)

These are the exact arm64 Mach-O binaries referenced by `ota-changelog.json`
`userland_updates` (raw.githubusercontent.com). They are installed hot by
UniXNU Updater's 「其他可用更新」 — no GitHub Release and no reboot needed.

| file | install path | sha256 | notes |
|---|---|---|---|
| `uke-rotationsync` | `/usr/local/bin/uke-rotationsync` | `5a0e3a88…264fe6` | 16K-signed, no private entitlement |
| `uke-sep-tool` | `/usr/local/bin/uke-sep-tool` | `62da22ab…59d065` | no private entitlement |
| `uke-vmm` | `/usr/local/bin/uke-vmm` | `a15d9b86…a7d675` | compiled with `-Ipackage` (16K Gunyah ABI) |
| `uke-island-setup` | `/private/var/ngpu/npu/bin/uke-island-setup` | `c72ec9ca…fbbf43` | no private entitlement |
| `uke-bind-mount` | `/private/var/ngpu/npu/bin/uke-bind-mount` | `9656c2e9…d3beaf` | **CDHash `181683a7fbc26a77e24c1034a867243a8915e032`**; carries `com.apple.private.bindfs-allow`, so it must stay this exact binary (already in the r24 trustcache). Replacing it with a fresh build requires adding the new CDHash to the trustcache. |

After changing any file here (or the referenced plist/script), re-run from the
repo root:

```sh
python3 scripts/publish-userland-ota.py --key <ota-ed25519.priv> --version userland-N
python3 scripts/sign-ota.py verify-manifest \
  --pub "uxed1:OFOJ+ojENDiloQq3O85USdsTTs6trosqfiEyZw2JllE=" \
  --in ota-changelog.json --sig ota-changelog.json.sig
git add prebuilt/userland ota-changelog.json ota-changelog.json.sig
```

The generator recomputes SHA-256 + Ed25519 (`ed25519_sig`) for every item and
re-signs `ota-changelog.json.sig`; never edit `ota-changelog.json` by hand.
