# Device firmware dump (this 128 GB uke unit, 2026-12-25)

Raw tar archives pulled from the rooted stock Android 16 (HyperOS 3.0.306.0.WOZCNXM) install, before
any macOS flashing. Extracted with `tar -xf` next to this file (paths are `firmware/...`).

| archive | bytes | source |
| --- | --- | --- |
| `fw_vendor.tar` | 7,912,448 | `/vendor/firmware` (gen71100_gmu.bin, gen71100_sqe.fw, wlan, ...) |
| `fw_odm.tar` | 37,557,248 | `/odm/firmware` (gen71100_zap.mbn, Novatek NT36532 touch firmware for CSOT and Tianma, ...) |

Key files (see `SHA256SUMS` for the archives):

| file | bytes | sha256 |
| --- | --- | --- |
| gen71100_gmu.bin | 80,680 | 435c7bac9a328b8a100df930b84b65b4d579e42be44785d0e60e3729291bb864 |
| gen71100_sqe.fw | 66,036 | b6df660d109504dbea5a266910b037a33d893a11c6de52f524a5fd112008c401 |
| gen71100_zap.mbn | 12,088 | 1294992888e8c7c7fcd8a6d0a672cc666eff3c95e666ce5840db7e03edcc500d |
| novatek_nt36532_o82_fw_csot.bin | 245,760 | a4f949fb89c7eaad9da85a5885cd2dcc1fffbf08bc1e7ffe9f0bb97c1769b310 |
| novatek_nt36532_o82_fw_tm.bin | 245,760 | 12ce2693b965a35e3469984fd95afebb4c0a740ca908159b0a5e6bdad5968619 |

Panel of this unit (root dmesg): `[NVT-ts] nvt_parse_dt: lcd_id_value = 1, this panel is CSOT` ->
`novatek_nt36532_o82_fw_csot.bin`. The GPU triplet and the CSOT/TM Novatek files are also staged
under `firmware/uke-gpu/` and `firmware/novatek/` because the package workflow copies them to
`device/.cache/firmware/`.

Bluetooth WCN6750 firmware: `firmware/bluetooth/qca/` holds the three files listed in
`firmware/bluetooth/manifest.json` (msbtfw12.mbn, msbtfw12.tlv, msnv12.bin); they were extracted from
the unlocker factory image `Xiaomipad7/images/BTFM.bin` (1,716,224 B, sha256
6e1aad77e68b647377881303836dd42d8828632d96d5a832458f34bdbc381844). The stock ROM `BTFM.bin`
(also 1,716,224 B) extracts to a newer 109,248 B `msbtfw12.mbn` build that does not match the manifest
pins; the manifest-pinned older files are the ones used by the build.

