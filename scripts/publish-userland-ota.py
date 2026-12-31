#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate signed `userland_updates` entries in ota-changelog.json.

The artifacts live directly in this repository (no GitHub Release required):
  - prebuilt executables: prebuilt/userland/<name>   (arm64 Mach-O, ad-hoc signed)
  - plists / scripts:     tools/...                  (source in the repo)
They are served over raw.githubusercontent.com and installed hot by
UniXNU Updater's "其他可用更新" (file items, no reboot).

Run on the maintainer machine:
  python3 scripts/publish-userland-ota.py --key /path/to/ota-ed25519.priv \
      --version userland-1
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIGN_OTA = Path(__file__).resolve().parent / "sign-ota.py"


def load_sign_ota():
    spec = importlib.util.spec_from_file_location("sign_ota", SIGN_OTA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# repo-relative path, id, version, tier, display name, install path, mode, restart_service, category, note
# tier: required | recommended | optional (matches userland-components.json; drives Updater missing-component health check)
# Bump a component's individual SemVer (e.g. 0.0.1 -> 0.0.2) whenever its binary/plist changes.
PACKAGES = [
    ("tools/rotationsync/com.uke.rotationsync.plist", "rotation-plist", "0.0.1", "recommended",
     "旋转守护配置 (com.uke.rotationsync)",
     "/Library/LaunchDaemons/com.uke.rotationsync.plist", "0644", "", "rotation",
     "首次安装自动 bootstrap + kickstart 立即生效。"),
    ("prebuilt/userland/uke-rotationsync", "rotation-bin", "0.0.1", "recommended",
     "四向自动旋转 (uke-rotationsync)",
     "/usr/local/bin/uke-rotationsync", "0755", "system/com.uke.rotationsync", "rotation",
     "首次安装自动 bootstrap + kickstart 立即生效。"),
    ("tools/sep/com.uke.sep-sync.plist", "sep-sync-plist", "0.0.1", "required",
     "SEP 同步守护配置 (com.uke.sep-sync)",
     "/Library/LaunchDaemons/com.uke.sep-sync.plist", "0644", "", "sep",
     "acm=3 sep=3 必装，缺失将导致 GUI 管理员密码校验失败。"),
    ("prebuilt/userland/uke-sep-tool", "sep-sync-bin", "0.0.1", "required",
     "MinimalAppleSEP 密码同步 (uke-sep-tool)",
     "/usr/local/bin/uke-sep-tool", "0755", "system/com.uke.sep-sync", "sep",
     "acm=3 sep=3 必装，缺失将导致 GUI 管理员密码校验失败。"),
    ("tools/gunyah/uke-linux", "gunyah-linux", "0.0.1", "optional",
     "Gunyah Linux 启动脚本 (uke-linux)",
     "/usr/local/bin/uke-linux", "0755", "", "gunyah",
     "纯用户态脚本，热更新。"),
    ("prebuilt/userland/uke-vmm", "gunyah-vmm", "0.0.1", "optional",
     "Gunyah EL2 VMM (uke-vmm)",
     "/usr/local/bin/uke-vmm", "0755", "", "gunyah",
     "纯用户态 VMM，热更新。"),
    ("prebuilt/userland/uke-island-setup", "dynamic-island-setup", "0.0.1", "recommended",
     "灵动岛自补丁工具 (uke-island-setup)",
     "/private/var/ngpu/npu/bin/uke-island-setup", "0755", "", "npu",
     "纯用户态工具，热更新。"),
    ("prebuilt/userland/uke-bind-mount", "dynamic-island-bind-mount", "0.0.2", "recommended",
     "灵动岛 bindfs 挂载器 (uke-bind-mount)",
     "/private/var/ngpu/npu/bin/uke-bind-mount", "0755", "", "npu",
     "自动登记 CDHash（181683a7...）至 trust-registry.json 并在 UniXNU Updater >= v0.4.12 中自动重封备用槽 TrustCache，重启生效。"),
    ("tools/dynamic-island/org.unixnu.dynamic-island.plist", "dynamic-island-plist", "0.0.1", "recommended",
     "灵动岛守护配置 (org.unixnu.dynamic-island)",
     "/Library/LaunchDaemons/org.unixnu.dynamic-island.plist", "0644", "", "npu",
     "首次安装自动 bootstrap，配套 TrustCache 生效后由灵动岛守护运行。"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="TongHuaQWQ/UniXNU-uke-macOS")
    ap.add_argument("--ref", default="main")
    ap.add_argument("--version", default="",
                    help="Optional global version override (blank = use per-component SemVer in PACKAGES)")
    ap.add_argument("--changelog", default=str(ROOT / "ota-changelog.json"))
    ap.add_argument("--key-env", default="OTA_SIGNING_KEY")
    ap.add_argument("--key")
    args = ap.parse_args()

    sign_ota = load_sign_ota()
    if args.key:
        priv = sign_ota.load_private_key(args.key, None)
    else:
        priv = sign_ota.load_private_key(None, args.key_env)
    changelog_path = Path(args.changelog)
    data = json.loads(changelog_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("ota-changelog.json is not a JSON object")

    if isinstance(data.get("latest"), dict) and "required_userland" not in data["latest"]:
        data["latest"]["required_userland"] = []

    items = []
    for rel, item_id, comp_ver, tier, name, install_path, mode, svc, category, note in PACKAGES:
        path = ROOT / rel
        if not path.is_file():
            raise SystemExit(f"missing file: {path}")
        sha = sign_ota.sha256_file_hex(path)
        sig = sign_ota.format_sig(priv.sign(sign_ota.file_message(path)))
        url = f"https://raw.githubusercontent.com/{args.repo}/{args.ref}/{rel}"
        ver = args.version or comp_ver
        item = {
            "id": item_id,
            "name": name,
            "version": ver,
            "tier": tier,
            "kind": "file",
            "category": category,
            "url": url,
            "sha256": sha,
            "size_bytes": path.stat().st_size,
            "install_path": install_path,
            "mode": mode,
            "ed25519_sig": sig,
            "notes": (note + " 用户态组件热更新（SHA-256 + Ed25519 已签名）。").strip(),
        }
        if svc:
            item["restart_service"] = svc
        items.append(item)
        print(f"[ota] {item_id:<26} v{ver:<8} {sha[:12]}… {rel}")

    data["userland_updates"] = items
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    changelog_path.write_bytes(raw)
    sig_path = changelog_path.with_name(changelog_path.name + ".sig")
    sig_str = sign_ota.format_sig(priv.sign(sign_ota.MANIFEST_DOMAIN + raw))
    sig_path.write_text(sig_str + "\n", encoding="utf-8")
    print(f"[ota] wrote {len(items)} userland_updates -> {changelog_path}")
    print(f"[ota] signed -> {sig_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
