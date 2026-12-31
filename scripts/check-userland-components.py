#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check the on-device userland component registry (userland-components.json).

Run this on the tablet (macOS 27.3 / uke) after first boot and after every
kernel/OTA update. Missing components are reported with repair commands from
the registry so an AI agent or human can bring the device back to a complete
state.

Examples:
  python3 scripts/check-userland-components.py
  python3 scripts/check-userland-components.py --strict
  python3 scripts/check-userland-components.py --json
  python3 scripts/check-userland-components.py --component rotation
"""
import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / "userland-components.json"


def load_manifest(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("components"), list):
        raise SystemExit(f"{path}: missing 'components' array")
    return data


def check_service(label: str):
    """Return True if the launchd job is loaded; None if it cannot be checked."""
    if platform.system() != "Darwin":
        return None
    for args in (["launchctl", "print", f"system/{label}"], ["launchctl", "list"]):
        try:
            proc = subprocess.run(args, capture_output=True, text=True, timeout=8)
        except (OSError, subprocess.SubprocessError):
            continue
        if args[0] == "launchctl" and args[1] == "print":
            if proc.returncode == 0:
                return True
            if proc.returncode in (113, 114):  # not found
                return False
        else:
            if proc.returncode == 0:
                labels = set()
                for line in proc.stdout.splitlines():
                    parts = line.split()
                    if parts:
                        labels.add(parts[-1])
                return label in labels
    return None


def check_component(comp: dict, root: str, check_services: bool) -> dict:
    files = [str(f) for f in comp.get("files", [])]
    present, missing = [], []
    for path in files:
        target = path if root == "/" else os.path.join(root, path.lstrip("/"))
        if os.path.lexists(target):
            present.append(path)
        else:
            missing.append(path)

    service_results = {}
    missing_services = []
    any_unknown = False
    if check_services:
        for label in comp.get("services", []) or []:
            res = check_service(label)
            service_results[label] = res
            if res is False:
                missing_services.append(label)
            elif res is None:
                any_unknown = True

    if not files:
        status = "missing"
    elif not missing and not missing_services:
        status = "ok" if not any_unknown else "ok"
    elif len(present) == 0:
        status = "missing"
    else:
        status = "partial"

    return {
        "id": comp.get("id"),
        "name": comp.get("name"),
        "category": comp.get("category"),
        "tier": comp.get("tier", "optional"),
        "status": status,
        "files": files,
        "present_files": present,
        "missing_files": missing,
        "services": comp.get("services", []) or [],
        "missing_services": missing_services,
        "service_check": "skipped" if not check_services else
                         ("unknown" if any_unknown and not missing_services else "checked"),
        "source": comp.get("source"),
        "source_status": comp.get("source_status"),
        "repair": comp.get("repair", ""),
        "verify": comp.get("verify", ""),
        "notes": comp.get("notes", ""),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Check UniXNU-uke-macOS userland components")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--root", default="/", help="filesystem root to inspect (default /)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--component", action="append", help="only check the given component id")
    ap.add_argument("--no-services", action="store_true", help="skip launchctl checks")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 when a required/recommended component is missing")
    ap.add_argument("--verbose", action="store_true",
                    help="also print repair commands for optional components")
    args = ap.parse_args()

    manifest = load_manifest(Path(args.manifest))
    comps = manifest["components"]
    if args.component:
        wanted = set(args.component)
        comps = [c for c in comps if c.get("id") in wanted]
        if not comps:
            raise SystemExit(f"no matching component: {', '.join(sorted(wanted))}")

    check_services = (not args.no_services) and (args.root == "/")
    results = [check_component(c, args.root, check_services) for c in comps]

    required_bad = [r for r in results
                    if r["status"] != "ok" and r["tier"] in ("required", "recommended")]
    if args.json:
        print(json.dumps({
            "manifest": str(Path(args.manifest).resolve()),
            "root": args.root,
            "summary": {
                "total": len(results),
                "ok": sum(1 for r in results if r["status"] == "ok"),
                "partial": sum(1 for r in results if r["status"] == "partial"),
                "missing": sum(1 for r in results if r["status"] == "missing"),
                "required_or_recommended_missing": len(required_bad),
            },
            "components": results,
        }, ensure_ascii=False, indent=2))
    else:
        tag = {"ok": "OK     ", "partial": "PARTIAL", "missing": "MISSING"}
        print(f"UniXNU userland components ({platform.system()} {platform.release()})")
        print(f"manifest: {Path(args.manifest).resolve()}")
        for r in results:
            print(f"[{tag.get(r['status'], r['status'])}] {r['id']:<18} "
                  f"({r['tier']}) {r['name']}")
            if r["missing_files"]:
                print("   缺失文件: " + ", ".join(r["missing_files"]))
            if r["missing_services"]:
                print("   未加载服务: " + ", ".join(r["missing_services"]))
            if r["status"] != "ok":
                if r["tier"] in ("required", "recommended") or args.verbose:
                    if r["repair"]:
                        print("   修复: " + r["repair"].replace("\n", "\n         "))
                    if r["verify"]:
                        print("   验证: " + r["verify"])
                    if r["notes"]:
                        print("   说明: " + r["notes"])
                else:
                    print("   (optional；--verbose 查看修复命令)")
        done = sum(1 for r in results if r["status"] == "ok")
        print(f"\nSummary: {done}/{len(results)} ok; "
              f"{len(required_bad)} required/recommended need attention.")
        if check_services:
            print("services: launchctl system/ checks enabled")
        else:
            print("services: skipped (non-Darwin host or --root != /)")
    return 1 if (args.strict and required_bad) else 0


if __name__ == "__main__":
    sys.exit(main())
