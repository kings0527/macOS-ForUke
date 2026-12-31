#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Install/refresh the signed userland OTA items without the Updater app.

Reads `ota-changelog.json` (userland_updates), downloads the raw files in this
repository, verifies SHA-256, installs them at their allowlisted paths and
bootstraps/kickstarts the matching LaunchDaemons. All items are hot userland
components: the vendor_boot is not touched and no reboot is required.

  python3 scripts/install-userland-components.py                 # dry run (default)
  sudo python3 scripts/install-userland-components.py --apply     # install
  sudo python3 scripts/install-userland-components.py --apply --component rotation
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(262144), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(path: str) -> dict:
    if path.startswith("http://") or path.startswith("https://"):
        with urllib.request.urlopen(path, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def service_loaded(label: str) -> bool:
    return run(["launchctl", "print", f"system/{label}"]).returncode == 0


def ensure_service(label: str, plist_path: Path, base_dir: Path, apply: bool):
    loaded = service_loaded(label) if sys.platform == "darwin" else False
    if sys.platform != "darwin":
        print(f"  [skip] launchctl not available on {sys.platform}")
        return
    if not loaded:
        if not plist_path.is_file():
            print(f"  [warn] {label}: plist not found at {plist_path}")
            return
        if not apply:
            print(f"  [dry] launchctl bootout system/{label}; bootstrap {plist_path}")
            return
        run(["launchctl", "bootout", f"system/{label}"])
        r = run(["launchctl", "bootstrap", "system", str(plist_path)])
        if r.returncode != 0:
            print(f"  [warn] bootstrap {label} failed: {r.stderr.strip()}")
            return
    if not apply:
        print(f"  [dry] launchctl kickstart -k system/{label}")
        return
    r = run(["launchctl", "kickstart", "-k", f"system/{label}"])
    if r.returncode != 0:
        print(f"  [warn] kickstart {label} failed: {r.stderr.strip()}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Install signed userland OTA items")
    ap.add_argument("--manifest", default=str(ROOT / "ota-changelog.json"))
    ap.add_argument("--component", action="append",
                    help="item id prefix to install (e.g. rotation, sep-sync, gunyah, dynamic-island)")
    ap.add_argument("--apply", action="store_true", help="actually write files (default: dry run)")
    args = ap.parse_args()

    if args.apply and os.geteuid() != 0:
        raise SystemExit("--apply needs root (run with sudo)")

    data = load_manifest(args.manifest)
    items = data.get("userland_updates") or []
    if args.component:
        prefixes = tuple(args.component)
        items = [it for it in items if str(it.get("id", "")).startswith(prefixes)]
    if not items:
        raise SystemExit("no matching userland_updates items")

    installed, up_to_date = [], []
    for item in items:
        item_id = item.get("id", "?")
        path = Path(item.get("install_path", ""))
        sha = str(item.get("sha256", "")).lower()
        url = item.get("url", "")
        if not path.is_absolute() or not url or len(sha) != 64:
            raise SystemExit(f"invalid manifest item: {item_id}")
        if path.is_symlink():
            raise SystemExit(f"refusing symlink target: {path}")
        if path.is_file() and sha256_file(path) == sha:
            print(f"[OK]   {item_id:<24} {path}")
            up_to_date.append(item)
            continue
        print(f"[{'GET' if args.apply else 'PLAN'}]  {item_id:<24} {path}")
        if not args.apply:
            continue
        with urllib.request.urlopen(url, timeout=60) as resp:
            blob = resp.read()
        got = hashlib.sha256(blob).hexdigest()
        if got != sha:
            raise SystemExit(f"sha256 mismatch for {item_id}: got {got}, want {sha}")
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(blob)
            mode = int(str(item.get("mode", "0755")), 8)
            os.chmod(tmp_name, mode)
            os.chown(tmp_name, 0, 0)
            os.replace(tmp_name, path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        print(f"[DONE] {item_id:<24} {path} ({mode:o})")
        installed.append(item)

    if sys.platform == "darwin":
        seen = set()
        for item in items:
            path = Path(item.get("install_path", ""))
            if str(path.parent) == "/Library/LaunchDaemons" and path.suffix == ".plist":
                label = path.stem
                if label not in seen:
                    seen.add(label)
                    ensure_service(label, path, ROOT, args.apply)
            svc = str(item.get("restart_service", ""))
            if svc.startswith("system/"):
                label = svc[len("system/"):]
                if label not in seen:
                    seen.add(label)
                    ensure_service(label, Path("/Library/LaunchDaemons") / f"{label}.plist", ROOT, args.apply)

    print(f"\nSummary: {len(up_to_date)} up-to-date, {len(installed)} installed"
          + ("" if args.apply else " (dry run; pass --apply to install)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
