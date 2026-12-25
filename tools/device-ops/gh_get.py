#!/usr/bin/env python3
"""Small resilient helper around the GitHub REST API for this workspace.

usage:
  gh_get.py get <path> [outfile]        GET raw JSON or bytes; prints or saves
  gh_get.py dl <path> <outfile>         GET with redirects, save to file
  gh_get.py artifact <repo> <name> <dir> download a named artifact (latest, not expired) and unzip it
"""
import io
import json
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


def request(url, accept="application/vnd.github+json", method="GET", data=None, timeout=60):
    headers = {"Authorization": f"Bearer {TOKEN}", "Accept": accept, "User-Agent": "mipad-tools", "X-GitHub-Api-Version": "2022-11-28"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    last = None
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, headers=headers, method=method, data=data)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read(), resp.geturl()
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)
            time.sleep(2 + attempt * 2)
    raise SystemExit(f"GET {url} failed: {last}")


def api(path):
    body, _ = request("https://api.github.com" + path)
    return json.loads(body)


def main():
    cmd = sys.argv[1]
    if cmd == "get":
        body, _ = request("https://api.github.com" + sys.argv[2])
        if len(sys.argv) > 3:
            Path(sys.argv[3]).write_bytes(body)
            print(f"saved {len(body)} bytes -> {sys.argv[3]}")
        else:
            print(body.decode("utf-8", "replace"))
    elif cmd == "dl":
        body, final = request(sys.argv[2], accept="application/octet-stream", timeout=600)
        Path(sys.argv[3]).write_bytes(body)
        print(f"saved {len(body)} bytes -> {sys.argv[3]} (from {final[:100]})")
    elif cmd == "artifact":
        repo, name, outdir = sys.argv[2], sys.argv[3], Path(sys.argv[4])
        arts = api(f"/repos/{repo}/actions/artifacts?per_page=100")["artifacts"]
        match = [a for a in arts if a["name"] == name and not a["expired"]]
        if not match:
            raise SystemExit(f"no unexpired artifact named {name}")
        art = sorted(match, key=lambda a: a["created_at"])[-1]
        print(f"artifact {name}: id={art['id']} size={art['size_in_bytes']} created={art['created_at']} run={art['workflow_run']['id']}")
        body, _ = request(art["archive_download_url"], accept="application/vnd.github+json", timeout=900)
        print(f"downloaded {len(body)} bytes")
        outdir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(body)) as zf:
            for info in zf.infolist():
                zf.extract(info, outdir)
                print("  ", info.filename, info.file_size)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
