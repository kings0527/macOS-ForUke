# displayplacer (third-party, MIT) for HiDPI mode switching

The board's WindowServer exposes 33 display modes, but CGDisplayCopyAllDisplayModes by
default lists only the 18 1x modes; the HiDPI 2x modes need the option used by
displayplacer. CGDisplaySetDisplayMode is also transient on this port and is reverted
by WindowServer within ~1 s, so a config-transaction tool is required to persist a mode.

We use displayplacer v1.4.0 (https://github.com/jakehilborn/displayplacer, MIT),
asset displayplacer-apple-v140:

- URL: https://github.com/jakehilborn/displayplacer/releases/download/v1.4.0/displayplacer-apple-v140
- SHA256: 0572c3d2918e47c7e0b9d7723907864e2ea2b53b9d3b02379769fffcf44f7ea0
- It is not vendored in this repository. Download it, scp it to the device as
  /tmp/displayplacer, chmod +x, then run emote_set_hidpi_persist.sh.

To restore the default crisp 1600x1068 @2x mode:

    /tmp/displayplacer "id:CF7AD4CF-923E-5E1A-AE67-D5BA91F478E6 res:1600x1068 hz:144 color_depth:4 scaling:on origin:(0,0) degree:0 enabled:true"

For larger text with HiDPI, 1024x684 @2x (2048x1368 backing) is the largest supported
2x mode below the default. 960x641 @2x and 800x534 @2x are also supported; their
logical resolution is smaller, so UI text is larger still.
