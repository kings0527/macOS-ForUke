# device-ops tools (2026-12-25)

Helper scripts used while getting the macOS 27.3 build for this 128 GB uke unit through GitHub Actions.
They are kept here as a record / for reuse; none of them is called by the build workflows.

| file | what it does |
| --- | --- |
| `flash-macos.ps1` | Flashes `boot_a`, `vendor_boot_a` and `userdata` (17.6 GB raw SHNGROOT image) from Windows fastboot. Never runs `oem lock`. |
| `make_vendor_boot.py` | Repacks the stock `vendor_boot_a.img` with `payload.img` as the vendor ramdisk (same algorithm as `unixnu/vendor_boot.py`; first checks that the stock image reproduces byte for byte from its own ramdisk). |
| `watch_package.py` | GitHub REST watcher for the `package` workflow: adopts active runs, races the other runner label when a queued attempt waits too long, re-dispatches attempts that were cancelled before getting a runner, waits for `retry-package.flag` after a real build failure. |
| `ci_retry.py` / `ci-retry.ps1` | Earlier versions of the same idea (watch package + data-seed + gpu-addon); superseded by `watch_package.py` for package. |
| `gh_get.py` | Small urllib GitHub REST helper (GET / artifact download) used because `gh` occasionally hit EOFs on this network. |

## What was done on 2026-12-25

See `docs/WORKLOG-2026-12-25.md` (full timeline) and `worklog/logs/` (CI logs of the failed runs).

