#!/usr/bin/env python3
"""Keep GitHub-hosted macOS builds queueing until each workflow succeeds.

Uses the GitHub REST API directly (the gh CLI hit EOFs). Rules per workflow:
  - latest run queued/in_progress  -> wait
  - latest run success             -> done
  - latest run cancelled/failed without ever getting a runner -> dispatch on the alternate label
  - latest run failed after running steps:
      - seed/addon: retry up to 4 consecutive real failures, then wait for a code fix
      - package: only retry if D:\\mipad\\retry-package.flag exists (flag is consumed)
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
LOG = Path(r"D:\mipad\ci-retry.log")
FLAG = Path(r"D:\mipad\retry-package.flag")
POLL = 40
MAX_MINUTES = int(os.environ.get("MAX_MINUTES", "300"))
LABELS = ["macos-15", "macos-26"]
WORKFLOWS = {
    "package.yml": "package",
    "build-data-seed.yml": "seed",
    "build-macos27-gpu-addon.yml": "addon",
}
META = "a4f768f65f08cd7c1b1e33588a1d600774641049"


def token():
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


TOKEN = token()


def log(msg):
    line = f"{datetime.now().strftime('%H:%M:%S')} {msg}"
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def api(method, path, body=None):
    url = "https://api.github.com" + path
    data = json.dumps(body).encode() if body is not None else None
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ci-retry",
    }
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
    log(f"api {method} {path} failed: {last}")
    return None


def inputs_for(wf, label, *, seed_run="", addon_run="", seed_gib="87"):
    if wf == "package.yml":
        d = {"runner": label, "os": "macos-27.3-uke"}
        if seed_run:
            d.update({"seed_run": seed_run, "seed_gib": seed_gib})
        if addon_run:
            d["addon_run"] = addon_run
        return d
    if wf == "build-data-seed.yml":
        return {"runner": label, "data_gib": "87", "skip_setup": "true", "user": "uke:uke1234", "auto_login": "true"}
    return {"runner": label, "xcode": "26.6" if label == "macos-26" else "16.4", "metal_commit": META}


def dispatch(wf, label, **kw):
    res = api("POST", f"/repos/{REPO}/actions/workflows/{wf}/dispatches", {"ref": "main", "inputs": inputs_for(wf, label, **kw)})
    return res is not None


def main():
    idx = {wf: (1 if wf.endswith("gpu-addon.yml") else 0) for wf in WORKFLOWS}
    fails = {wf: 0 for wf in WORKFLOWS}
    dispatched_key = {}
    last_note = {}
    start = time.time()
    LOG.write_text("", encoding="utf-8")
    log("ci_retry started")
    pending_inputs = {"seed_run": "", "addon_run": ""}
    # Discover already-successful artifacts so package can use them.
    while (time.time() - start) / 60 < MAX_MINUTES:
        all_done = True
        for wf, short in WORKFLOWS.items():
            runs = api("GET", f"/repos/{REPO}/actions/workflows/{wf}/runs?per_page=8")
            if not runs:
                all_done = False
                continue
            wf_runs = runs.get("workflow_runs", [])
            if not wf_runs:
                log(f"{short}: no runs; dispatching first")
                dispatch(wf, LABELS[idx[wf]])
                all_done = False
                time.sleep(6)
                continue
            latest = wf_runs[0]
            rid, status, concl = latest["id"], latest["status"], latest.get("conclusion")
            if status in ("in_progress", "queued", "waiting", "requested", "pending"):
                jobs = api("GET", f"/repos/{REPO}/actions/runs/{rid}/jobs")
                runner = ""
                if jobs and jobs.get("jobs"):
                    runner = jobs["jobs"][0].get("runner_name") or ""
                note = f"{short} run {rid} {status} runner={runner!r} since {latest['created_at']}"
                if last_note.get(wf) != note:
                    log(note)
                    last_note[wf] = note
                all_done = False
                continue
            if concl == "success":
                note = f"{short} run {rid} SUCCESS"
                if last_note.get(wf) != note:
                    log(note)
                    last_note[wf] = note
                if short == "seed":
                    pending_inputs["seed_run"] = str(rid)
                if short == "addon":
                    pending_inputs["addon_run"] = str(rid)
                continue
            jobs = api("GET", f"/repos/{REPO}/actions/runs/{rid}/jobs")
            runner, steps = "", 0
            if jobs and jobs.get("jobs"):
                runner = jobs["jobs"][0].get("runner_name") or ""
                steps = len(jobs["jobs"][0].get("steps") or [])
            never_ran = (not runner) or steps == 0
            if never_ran:
                do_retry = True
            elif short == "package":
                have = bool(pending_inputs["seed_run"] and pending_inputs["addon_run"])
                done_key = pending_inputs["seed_run"] + "+" + pending_inputs["addon_run"]
                if FLAG.exists():
                    FLAG.unlink()
                    fails[wf] = 0
                    do_retry = True
                elif have and dispatched_key.get(wf) != done_key:
                    do_retry = True
                else:
                    note = f"package run {rid} failed after running (runner={runner} steps={steps}) -> waiting for fix (create retry-package.flag)"
                    if last_note.get(wf) != note:
                        log(note)
                        last_note[wf] = note
                    all_done = False
                    continue
            else:
                fails[wf] += 1
                do_retry = fails[wf] <= 4
                if not do_retry:
                    note = f"{short} run {rid} failed {fails[wf]} times after running -> waiting for fix"
                    if last_note.get(wf) != note:
                        log(note)
                        last_note[wf] = note
                    all_done = False
                    continue
            cur = LABELS[idx[wf]]
            nxt = LABELS[1 - idx[wf]]
            idx[wf] = 1 - idx[wf]
            kw = {}
            if wf == "package.yml":
                kw = {"seed_run": pending_inputs["seed_run"], "addon_run": pending_inputs["addon_run"]}
                if ok and kw["seed_run"] and kw["addon_run"]:
                    dispatched_key[wf] = kw["seed_run"] + "+" + kw["addon_run"]
            ok = dispatch(wf, nxt, **kw)
            log(f"{short} run {rid} ended={concl} never_ran={never_ran} -> re-dispatch on {nxt} ok={ok} inputs={kw}")
            all_done = False
            time.sleep(6)
        if all_done:
            log("ALL THREE WORKFLOWS SUCCEEDED")
            break
        time.sleep(POLL)
    log("ci_retry exit")


if __name__ == "__main__":
    main()
