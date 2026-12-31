# scalectl (third-party) — native extra HiDPI resolutions

`cdivitotawela/osx-scaling` v0.0.1 adds an undocumented native display override so macOS
generates extra HiDPI modes without a virtual display, kernel change or BetterDisplay.
The repository exposes no SPDX license via the GitHub API, so the binary is **not**
vendored here; use the upstream release and verify the checksum.

- Release: https://github.com/cdivitotawela/osx-scaling/releases/tag/v0.0.1
- Asset: `scalectl-v0.0.1-macos-arm64.tar.gz`
- SHA256: `014cc12335159e41bd308c812cbe94a87c0eb0c6fb5e6f9163ca8bcede4c9195`
- Extracted binary SHA256: `5e1112860b8d6fd984f78278629bd55c170769ecdcb9e3134b475d3c7ca3af78`

## What was installed on the tablet

    scp scalectl uke@192.168.0.76:/tmp/scalectl
    sudo /tmp/scalectl add --display CF7AD4CF-923E-5E1A-AE67-D5BA91F478E6 \
         --sizes 1344x898 --apply
    # reboot

This writes
`/Library/Displays/Contents/Resources/Overrides/DisplayVendorID-610/DisplayProductID-756b`
(also copied here as `DisplayProductID-756b.scalectl-1344x898.plist`).  It adds a
2688x1796 HiDPI request; after reboot macOS exposes `1344x898` rendering at
`2688x1796` (displayplacer mode 14, scalectl mode ID 14).  The original file did not
exist; scalectl's backup is `/Library/Application Support/ScaleCLI/610-756b.plist`.

The override affects every display with vendor 610 / product 756b.  Restore with:

    sudo /tmp/scalectl restore --vendor 610 --product 756b --apply
    # reboot

## Select the mode

Use displayplacer (MIT, v1.4.0, not vendored; see `displayplacer.md`):

    /tmp/displayplacer "id:CF7AD4CF-923E-5E1A-AE67-D5BA91F478E6 res:1344x898 hz:144 color_depth:4 scaling:on origin:(0,0) degree:0 enabled:true"

`CGDisplaySetDisplayMode` alone is reverted by WindowServer within ~1 s on this port;
that is why the persistent selection uses displayplacer.  After reboot macOS may still
select the old 1344x898 LoDPI mode (15) if the saved preference did not carry over:
run the command above again.  `scalectl set --display UUID --mode MODE_ID` is an
alternative with a 15 s confirmation window.
