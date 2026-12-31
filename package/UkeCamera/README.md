# UkeCamera — SM7675 (uke) OV13B10 bring-up, Stage 1

Opt-in XNU/IOKit bring-up for the Xiaomi Pad 7 rear camera (OmniVision OV13B10,
CSI1 → CSID-Lite0/IFE-Lite0).  This is an in-tree port of the MIT-licensed
hardware layer from [MuxYang/uke-woa-repository](https://github.com/MuxYang/uke-woa-repository)
`drivers/uke-camera/src` at commit `30ce0502f44b1696e6def405505431a1a4a1e750`:

- `uke_camera_hw.c/.h` — power rails, clocks, TLMM/GPIO, CCI0 chip-ID read,
  CSIPHY1/CSID/IFE-Lite0 RAW10 capture, clean unwind
- `uke_camera_model.c/.h` — SM7675/uke register bases and power model
- `uke_camera_stage1_tables.h` — OV13B10 Mode-2 and CSIPHY v2.2.1 tables

The files above are unmodified WOA sources (MIT).  The Darwin glue is ours:

- `UkeCameraProbe.cpp` — `ml_io_map_unmappable` MMIO mappings, timing,
  `IOBufferMemoryDescriptor` physically-contiguous 40-bit DMA fallback, and
  the `uke_camera_run()` entry point.
- `UkeCameraSysctl.c` — opt-in `kern.unixnu_cam_run`, `kern.unixnu_cam_stats`
  and root-only `kern.unixnu_cam_raw`.

## Why the `Ops` callbacks are mostly NULL

WOA's hardware layer has host-mode fallbacks (no `UKE_KERNEL_BUILD` / `_KERNEL_MODE`):

- `WriteGpio == NULL` → direct TLMM pinmux/GPIO writes;
- `VoteVrm/Arc/Bcm == NULL` → APPS RSC direct AMC batches;
- `FrontWrite8/FrontRead8 == NULL` → QUPv3_1 SE0 direct GENI I2C (front only).

Only timers, DMA allocation and `OsMappedCapture` are supplied by this port.
`OsMappedCapture = 0` asks WOA to configure `apps_smmu` for the IFE (`SID 0x800`,
mask `0x20`) and QUP SIDs.  The IFE consumes the 40-bit physical address from
`IOBufferMemoryDescriptor`; XNU's RAM starts above 4 GiB on this board, so a
32-bit DMA allocation cannot work and is not attempted.

## Use (root)

```sh
sudo sysctl -w kern.unixnu_cam_run=1     # OV13B10 power + CCI chip-ID probe, then unwind
sysctl -n kern.unixnu_cam_stats          # probe counters (expect sens=0x560d42, match=1)

sudo sysctl -w kern.unixnu_cam_run=2     # one Mode-2 (2104x1184 RAW10) capture, then unwind
sysctl -n kern.unixnu_cam_stats          # capture counters, SMMU/IRQ state, first words
sudo sysctl -b kern.unixnu_cam_raw > /tmp/ov13b10-2104x1184.raw
```

The raw dump is IFE-Lite0 WM0 output: 2640-byte stride (2104 useful RAW10
pixels) × 1184 lines = 3,125,760 bytes, MIPI-packed RAW10 in RGGB order as
emitted by the IFE.  Demosaic/ISP and the AVFoundation/Virtual-UVC path are
later stages.

## Safety

Nothing is powered or mapped until a root sysctl write.  The WOA capture path
unwinds clocks, pins and dedicated rails after the frame.  If a stage fails,
`kern.unixnu_cam_stats` carries `err`/`step`, the SMMU slot/bank and the IRQ
registers; no kernel panic is expected from a camera failure.
