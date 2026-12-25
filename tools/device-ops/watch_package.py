#!/usr/bin/env python3
"""Watch/retry the uke-macos-build 'package' workflow until a build succeeds.

State machine over active package runs (adopted from the API at start):
  * any run in_progress -> just watch; cancel other queued racers (they are duplicates)
  * all runs queued and the oldest has waited RACE_AFTER seconds -> dispatch the other label as a racer
  * no active runs:
       - if the last completed run succeeded -> log SUCCESS and exit 0
       - if it was cancelled/failed without ever getting a runner or steps -> dispatch again (alternating label)
       - if it failed after executing steps -> wait for D:\\mipad\\retry-package.flag (consumed) before retrying
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = "kings0527/uke-macos-build"
LOG = Path(r"D:\mipad\package-watch.log")
FLAG = Path(r"D:\mipad\retry-package.flag")
POLL = int(os.environ.get("POLL", "30"))
RACE_AFTER = int(os.environ.get("RACE_AFTER", "420"))
MAX_HOURS = float(os.environ.get("MAX_HOURS", "5"))
SEED_RUN = os.environ.get("SEED_RUN", "51750741869")
SEED_GIB = os.environ.get("SEED_GIB", "87")
ADDON_RUN = os.environ.get("ADDON_RUN", "51749566437")
KARGS = os.environ.get("KARGS", "gpu-metal=2 native-ufs-mcq=0 bluetooth=0 -v -uketextconsole data-reset=1")
ACTIVE = ("in_progress", "queued", "waiting", "requested", "pending")

TOKEN = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


def log(msg):
    line = f"{datetime.now().strftime('%H:%M:%S')} {msg}"
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def api(method, path, body=None):
    url = "https://api.github.com" + path
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "uke-package-watch"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    last = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            last = f"HTTP {exc.code}: {detail}"
            if exc.code in (401, 403, 404, 422):
                break
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)
        time.sleep(2 + attempt * 2)
    return {"__error__": last}


def dispatch(label):
    body = {"ref": "main", "inputs": {"runner": label, "os": "macos-27.3-uke", "seed_run": SEED_RUN,
                                      "seed_gib": SEED_GIB, "addon_run": ADDON_RUN, "kernel_args_extra": KARGS}}
    return api("POST", f"/repos/{REPO}/actions/workflows/package.yml/dispatches", body)


def parse_ts(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def active_runs():
    res = api("GET", f"/repos/{REPO}/actions/workflows/package.yml/runs?per_page=6")
    if "__error__" in res:
        return None
    runs = []
    for r in res.get("workflow_runs", []):
        if r["status"] in ACTIVE:
            label = "?"
            jobs = api("GET", f"/repos/{REPO}/actions/runs/{r['id']}/jobs")
            if "__error__" not in jobs and jobs.get("jobs"):
                labels = jobs["jobs"][0].get("labels") or []
                if labels:
                    label = labels[0]
            runs.append({"id": r["id"], "label": label, "status": r["status"], "created": parse_ts(r["created_at"])})
    return runs


def last_completed():
    res = api("GET", f"/repos/{REPO}/actions/workflows/package.yml/runs?per_page=3")
    if "__error__" in res:
        return None, None
    done = [r for r in res.get("workflow_runs", []) if r["status"] not in ACTIVE]
    if not done:
        return None, None
    return done[0], done  # newest first


def main():
    LOG.write_text("", encoding="utf-8")
    log("package watch started (v2)")
    start = time.time()
    last_note = {}
    next_label = "macos-26"
    while (time.time() - start) / 3600 < MAX_HOURS:
        active = active_runs()
        if active is None:
            time.sleep(POLL)
            continue
        for a in active:
            note = f"run {a['id']} [{a['label']}] {a['status']}"
            if last_note.get(a["id"]) != note:
                log(note)
                last_note[a["id"]] = note
        running = [a for a in active if a["status"] == "in_progress"]
        if running:
            for a in active:
                if a["status"] != "in_progress":
                    api("POST", f"/repos/{REPO}/actions/runs/{a['id']}/cancel", None)
                    log(f"cancelled queued duplicate {a['id']} [{a['label']}] (another attempt is running)")
            time.sleep(POLL)
            continue
        if active:
            # all queued: race the other label if the oldest has waited long enough and we are alone
            oldest = min(active, key=lambda a: a["created"])
            if len(active) == 1 and time.time() - oldest["created"] > RACE_AFTER:
                other = "macos-15" if oldest["label"] == "macos-26" else "macos-26"
                res = dispatch(other)
                log(f"run {oldest['id']} [{oldest['label']}] queued > {RACE_AFTER}s; raced {other}: {'ok' if res is not None else res}")
                time.sleep(8)
            time.sleep(POLL)
            continue
        # no active runs: look at the newest completed run
        latest, done = last_completed()
        if latest is None:
            log("no package runs at all; dispatching")
            dispatch(next_label)
            time.sleep(8)
            continue
        rid, concl = latest["id"], latest.get("conclusion")
        note = f"latest completed run {rid} conclusion={concl}"
        if last_note.get(rid) != note:
            log(note)
            last_note[rid] = note
        if concl == "success":
            log(f"SUCCESS run {rid}")
            return 0
        jobs = api("GET", f"/repos/{REPO}/actions/runs/{rid}/jobs")
        runner, steps = "", 0
        if "__error__" not in jobs and jobs.get("jobs"):
            runner = jobs["jobs"][0].get("runner_name") or ""
            steps = len(jobs["jobs"][0].get("steps") or [])
        never_ran = (not runner) or steps == 0
        if never_ran:
            log(f"run {rid} never ran (runner={runner!r}, steps={steps}); dispatching {next_label}")
            dispatch(next_label)
            next_label = "macos-15" if next_label == "macos-26" else "macos-26"
            time.sleep(10)
            continue
        if FLAG.exists():
            FLAG.unlink()
            log(f"retry flag consumed after failed run {rid}; dispatching {next_label}")
            dispatch(next_label)
            time.sleep(10)
            continue
        log(f"run {rid} failed after {steps} steps (runner={runner!r}); waiting for fix — create retry-package.flag to retry")
        time.sleep(POLL * 2)
    log("watch timeout")
    return 1


if __name__ == "__main__":
    sys.exit(main())
