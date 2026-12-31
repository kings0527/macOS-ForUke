#!/usr/bin/env python3
"""Extract Xiaomi Pad 7 (uke) UEFI DXE binaries and RawFiles from the stock `uefi` partition.

Streams only the ~2.8 MB `uefi` partition from an official Xiaomi Recovery ROM (.zip)
on Xiaomi CDN via HTTP Range requests (reusing scripts/fetch-xiaomi-firmware.py), or
reads a local `--uefi-img`, parses the Qualcomm EFI Firmware Volume (`_FVH` + nested
gzip/LZMA FVs), and materializes `Binaries/uke/QcomPkg/Drivers/*` and `RawFiles/*`
without committing any proprietary binaries to git.
"""
from __future__ import annotations

import argparse
import gzip
import importlib.util
import lzma
from pathlib import Path
import struct
import sys
import tempfile
import uuid

SCRIPT_DIR = Path(__file__).resolve().parent

# Open-source EDK2 INF metadata (relative path, BASE_NAME, FILE_GUID, MODULE_TYPE, has_depex)
DRIVERS: list[tuple[str, str, str, str, bool]] = [
    ("QcomPkg/Drivers/ButtonsDxe/ButtonsDxe.inf", "ButtonsDxe", "5BD181DB-0487-4F1A-AE73-820E165611B3", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/ChargerExDxe/ChargerExDxe.inf", "ChargerExDxe", "2E3042F3-2BB9-463F-8866-56D75B7C4AB0", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/ChipInfoDxe/ChipInfoDxe.inf", "ChipInfoDxe", "10E193DF-9966-44E7-B17C-59DD831E20FC", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/ClockDxe/ClockDxe.inf", "ClockDxe", "4DB5DEA6-5302-4D1A-8A82-677A683B0D29", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/CmdDbDxe/CmdDbDxe.inf", "CmdDbDxe", "ABA01FF8-2CCB-4E12-8B2E-CD3F4A742993", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/DALSYSDxe/DALSYSDxe.inf", "DALSYSDxe", "8E9BD160-B184-11DF-94E2-0800200C9A66", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/DDRInfoDxe/DDRInfoDxe.inf", "DDRInfoDxe", "7DB0793A-4402-4BE1-906E-D0FABAD2707E", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/EnvDxe/EnvDxe.inf", "EnvDxe", "90A49AFD-422F-08AE-9611-E788D3804845", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/FeatureEnablerDxe/FeatureEnablerDxe.inf", "FeatureEnablerDxe", "1C04F529-0612-4319-9315-B2E75C16810A", "DXE_DRIVER", False),
    ("QcomPkg/Drivers/GLinkDxe/GLinkDxe.inf", "GLinkDxe", "7942A7EB-B7D5-4E2E-B908-831E4DE55B58", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/GpiDxe/GpiDxe.inf", "GpiDxe", "569EA0DE-B557-4043-84CF-01103FE516E5", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/HALIOMMUDxe/HALIOMMUDxe.inf", "HALIOMMUDxe", "9A00771F-36D4-4DD5-8916-C48ED9B16B86", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/HWIODxe/HWIODxe.inf", "HWIODxe", "AF9763A2-033B-4109-8E17-56A98D380C92", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/I2CDxe/I2CDxe.inf", "I2CDxe", "04DE8591-D2B3-4077-BBBE-B12070094EB6", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/ICBDxe/ICBDxe.inf", "ICBDxe", "5824F9DE-17D2-4B1F-A5FE-5EB77FA53093", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/IPCCDxe/IPCCDxe.inf", "IPCCDxe", "42031F68-1F0B-429B-93F1-0EB0CF89DDBF", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/LimitsDxe/LimitsDxe.inf", "LimitsDxe", "F09AD92E-4E91-490F-AB99-E69939B840B2", "DXE_DRIVER", False),
    ("QcomPkg/Drivers/NpaDxe/NpaDxe.inf", "NpaDxe", "CB29F4D1-7F37-4692-A416-93E82E219711", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/PILDxe/PILDxe.inf", "PILDxe", "1D317734-4083-47C6-83EA-E3A42F2A6BFF", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/PILProxyDxe/PILProxyDxe.inf", "PILProxyDxe", "8CF9C920-D5E6-4DAC-BEF9-6E6A4EEC7ADD", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/PlatformInfoDxe/PlatformInfoDxe.inf", "PlatformInfoDxe", "B105211B-BBBD-4ADD-A3B0-D1CF4A52154C", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/PmicDxe/PmicDxeLa.inf", "PmicDxeLa", "5776232E-082D-4B75-9A0E-FE1D13F7A5D9", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/PmicGlinkDxe/PmicGlinkDxe.inf", "PmicGlinkDxe", "6D4A9CF7-CC0C-42B0-AA89-F6A6A8D99273", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/ProjectInfoDxe/ProjectInfoDxe.inf", "ProjectInfoDxe", "0A8D6360-7EF3-11EA-B20F-B3A524584400", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/PwrUtilsDxe/PwrUtilsDxe.inf", "PwrUtilsDxe", "0401B830-BFF9-44A2-A5F6-95734A33C017", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/QcomChargerDxe/QcomChargerDxeLA.inf", "QcomChargerDxeLA", "4BCE7F36-428E-4393-99E3-7E0844404DBA", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/RNGDxe/RngDxe.inf", "RngDxe", "B0D3689E-11F8-43C6-8ECE-023A29CEC35B", "DXE_DRIVER", False),
    ("QcomPkg/Drivers/RpmhDxe/RpmhDxe.inf", "RpmhDxe", "CB29F4D1-7F37-4692-A416-93E82E219766", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/RscDxe/RscDxe.inf", "RscDxe", "EA888DF7-D431-44AF-844C-7B29390F2758", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/SPIDxe/SPIDxe.inf", "SPIDxe", "7A32BD23-F735-4F57-AA1A-447D2FE3BE0D", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/SPMIDxe/SPMIDxe.inf", "SPMIDxe", "2A7B4BEF-80CD-49E1-B473-374BA4D673FC", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/SPSSDxe/SPSSDxe.inf", "SPSSDxe", "5D787B6C-6254-43F5-A7A8-CB25329CF97E", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/SdccDxe/SdccDxe.inf", "SdccDxe", "F10F76DB-42C1-533F-34A8-69BE24653110", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/ShmBridgeDxe/ShmBridgeDxeLA.inf", "ShmBridgeDxeLA", "41EBB6A6-2C19-4C02-841D-848CE004A282", "DXE_DRIVER", False),
    ("QcomPkg/Drivers/SmemDxe/SmemDxe.inf", "SmemDxe", "F541D663-4A48-40AA-AABF-FF158CCAE34C", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/Smp2pDxe/Smp2pDxe.inf", "Smp2pDxe", "23F4E10E-3050-4073-B94C-B80D7EBC959E", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/TLMMDxe/TLMMDxe.inf", "TLMMDxe", "8681CC5A-0DF6-441E-B4B8-E915C538F067", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/TsensDxe/TsensDxe.inf", "TsensDxe", "F09AD92E-485C-9CDB-3E05-3385C38F94CC", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/TzDxe/ScmDxeCompat.inf", "ScmDxeCompat", "4B4973EE-401B-4F36-A6A9-533DFCCDFC33", "DXE_DRIVER", False),
    ("QcomPkg/Drivers/TzDxe/TzDxeLA.inf", "TzDxeLA", "CF6DFC66-14AB-4E13-84DB-9C02912D1404", "DXE_DRIVER", False),
    ("QcomPkg/Drivers/UCDxe/UCDxe.inf", "UCDxe", "5F0937CD-73F9-445E-B320-BB6FD5D3CBDE", "DXE_DRIVER", False),
    ("QcomPkg/Drivers/UFSDxe/UFSDxe.inf", "UFSDxe", "0D35CD8E-97EA-4F9A-96AF-0F0D89F76567", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/ULogDxe/ULogDxe.inf", "ULogDxe", "E43128A8-8692-42B6-8AFA-676158578D18", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/UsbConfigDxe/UsbConfigDxe.inf", "UsbConfigDxe", "CD823A4D-7DEC-4531-AE5D-4134FA4127B8", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/UsbDeviceDxe/UsbDeviceDxe.inf", "UsbDeviceDxe", "3299A266-15F0-4346-8318-716336736D3E", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/UsbInitDxe/UsbInitDxe.inf", "UsbInitDxe", "0A134F0E-075E-40B3-9C63-3B3906804663", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/UsbMsdDxe/UsbMsdDxe.inf", "UsbMsdDxe", "5AF77F10-90DF-4E7E-8325-A17EC09D5443", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/UsbPwrCtrlDxe/UsbPwrCtrlDxe.inf", "UsbPwrCtrlDxe", "11FAED4C-B21F-4D88-8E48-C4C28A1E50DF", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/UsbfnDwc3Dxe/UsbfnDwc3Dxe.inf", "UsbfnDwc3Dxe", "94F8A6A7-DC34-4101-88C1-99179CCEAE83", "DXE_DRIVER", True),
    ("QcomPkg/Drivers/VcsDxe/VcsDxe.inf", "VcsDxe", "8BD3B475-401A-4B0B-9315-EDEE61A1EAE5", "DXE_DRIVER", True),
]

RAW_FILES = [
    "Panel_O82_42_02_0b_dualdsi_dsc_vid.xml",
    "SecParti.cfg",
]


def fmt_guid(raw: bytes) -> str:
    return str(uuid.UUID(bytes_le=raw)).upper()


def parse_sections(buf: bytes) -> list[tuple[int, bytes, int]]:
    pos = 0
    out: list[tuple[int, bytes, int]] = []
    while pos + 4 <= len(buf):
        sz = buf[pos] | (buf[pos + 1] << 8) | (buf[pos + 2] << 16)
        stype = buf[pos + 3]
        hdr_len = 4
        if sz == 0xFFFFFF and pos + 8 <= len(buf):
            sz = struct.unpack_from("<I", buf, pos + 4)[0]
            hdr_len = 8
        if sz < hdr_len or pos + sz > len(buf):
            break
        out.append((stype, buf[pos + hdr_len : pos + sz], hdr_len))
        pos = (pos + sz + 3) & ~3
    return out


def parse_fv(buf: bytes, off: int = 0) -> list[dict]:
    if buf[off + 0x28 : off + 0x2C] != b"_FVH":
        return []
    fv_len = struct.unpack_from("<Q", buf, off + 0x20)[0]
    hdr_len = struct.unpack_from("<H", buf, off + 0x30)[0]
    ext_off = struct.unpack_from("<H", buf, off + 0x34)[0]
    if ext_off:
        ext_sz = struct.unpack_from("<I", buf, off + ext_off + 16)[0]
        pos = off + ext_off + ext_sz
    else:
        pos = off + hdr_len
    pos = (pos + 7) & ~7
    end = min(len(buf), off + fv_len)
    files: list[dict] = []
    while pos + 24 <= end:
        guid = buf[pos : pos + 16]
        ftype = buf[pos + 18]
        attrs = buf[pos + 19]
        if ftype == 0xFF and guid == b"\xff" * 16:
            break
        sz = buf[pos + 20] | (buf[pos + 21] << 8) | (buf[pos + 22] << 16)
        hdr = 24
        if (attrs & 0x01) and pos + 32 <= end:
            sz = struct.unpack_from("<Q", buf, pos + 24)[0]
            hdr = 32
        if sz < hdr or pos + sz > end:
            break
        if ftype != 0xF0:  # skip FFS_PAD
            secs = parse_sections(buf[pos + hdr : pos + sz])
            ui = pe32 = depex = raw = None
            for stype, sdata, shdr in secs:
                if stype == 0x15:
                    ui = sdata.decode("utf-16-le", "replace").rstrip("\x00")
                elif stype == 0x10:
                    pe32 = sdata
                elif stype == 0x13:
                    depex = sdata
                elif stype == 0x19:
                    raw = sdata
                elif stype == 0x02:  # GUID_DEFINED
                    doff = struct.unpack_from("<H", sdata, 16)[0] - shdr
                    payload = sdata[doff:]
                    dec = gzip.decompress(payload) if payload[:2] == b"\x1f\x8b" else lzma.decompress(payload)
                    for st2, sd2, _ in parse_sections(dec):
                        if st2 == 0x17:
                            files.extend(parse_fv(sd2, 0))
                elif stype == 0x17:
                    files.extend(parse_fv(sdata, 0))
            if ui or pe32 or raw:
                files.append(
                    {
                        "guid": fmt_guid(guid),
                        "ftype": ftype,
                        "ui": ui,
                        "pe32": pe32,
                        "depex": depex,
                        "raw": raw,
                    }
                )
        pos = (pos + sz + 7) & ~7
    return files


def stream_uefi_partition(rom: str, url: str | None) -> bytes:
    spec = importlib.util.spec_from_file_location("fx", SCRIPT_DIR / "fetch-xiaomi-firmware.py")
    fx = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(fx)

    source = url or fx.ROM_PRESETS[rom]
    print(f"Streaming `uefi` partition from {source} ...", flush=True)
    off, _ = fx.locate_payload_in_zip(source)
    hdr = fx.read_source_range(source, off, off + 24 - 1)
    magic, _, mlen, mslen = struct.unpack(">4sQQI", hdr)
    if magic != b"CrAU":
        raise SystemExit(f"Unexpected payload.bin magic: {magic!r}")
    mbytes = fx.read_source_range(source, off + 24, off + 24 + mlen - 1)
    block_size, parts = fx.parse_manifest(mbytes)
    if "uefi" not in parts:
        raise SystemExit("`uefi` partition not found in payload.bin manifest")
    data_base = off + 24 + mlen + mslen
    part = parts["uefi"]
    buf = bytearray(part["size"])
    for op_type, data_off, data_len, dst_extents in part["ops"]:
        if op_type == 6:  # ZERO
            continue
        raw = fx.read_source_range(source, data_base + data_off, data_base + data_off + data_len - 1)
        dec = fx._decompress_op(op_type, raw)
        cursor = 0
        for sb, nb in dst_extents:
            chunk_len = nb * block_size
            dst_off = sb * block_size
            buf[dst_off : dst_off + chunk_len] = dec[cursor : cursor + chunk_len]
            cursor += chunk_len
    print(f"Streamed `uefi` partition: {len(buf)} bytes", flush=True)
    return bytes(buf)


def generate_inf(base_name: str, guid: str, module_type: str, has_depex: bool) -> str:
    bins = []
    if has_depex:
        bins.append(f"  DXE_DEPEX|{base_name}.depex|*")
    bins.append(f"  PE32|{base_name}.efi|*")
    return (
        "[Defines]\n"
        "  INF_VERSION                    = 0x0001001B\n"
        f"  BASE_NAME                      = {base_name}\n"
        f"  FILE_GUID                      = {guid}\n"
        f"  MODULE_TYPE                    = {module_type}\n"
        "  VERSION_STRING                 = 1.0\n"
        "  ENTRY_POINT                    = EfiEntry\n"
        "\n"
        "[Binaries.AARCH64]\n"
        + "\n".join(bins)
        + "\n\n"
        "[Depex]\n"
        "  TRUE\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract uke UEFI Binaries/uke from stock uefi partition")
    ap.add_argument("--rom", choices=["cn", "global"], default="cn")
    ap.add_argument("--url", default=None)
    ap.add_argument("--uefi-img", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    data = args.uefi_img.read_bytes() if args.uefi_img else stream_uefi_partition(args.rom, args.url)
    fvh = data.find(b"_FVH")
    if fvh < 0x28:
        raise SystemExit("EFI _FVH header not found in uefi image")
    files = parse_fv(data, fvh - 0x28)
    by_guid = {f["guid"]: f for f in files}
    by_ui = {f["ui"]: f for f in files if f["ui"]}

    args.out.mkdir(parents=True, exist_ok=True)
    for rel_inf, base_name, guid, module_type, has_depex in DRIVERS:
        f = by_guid.get(guid)
        if not f or not f["pe32"]:
            raise SystemExit(f"Missing DXE binary for {base_name} ({guid})")
        inf_path = args.out / rel_inf
        inf_path.parent.mkdir(parents=True, exist_ok=True)
        inf_path.with_suffix(".efi").write_bytes(f["pe32"])
        if has_depex:
            if not f["depex"]:
                raise SystemExit(f"Missing DXE depex for {base_name} ({guid})")
            inf_path.with_suffix(".depex").write_bytes(f["depex"])
        inf_path.write_text(generate_inf(base_name, guid, module_type, has_depex), encoding="utf-8")

    raw_dir = args.out / "RawFiles"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for rname in RAW_FILES:
        f = by_ui.get(rname)
        if not f or f["raw"] is None:
            raise SystemExit(f"Missing RawFile {rname}")
        (raw_dir / rname).write_bytes(f["raw"])

    print(f"Extracted {len(DRIVERS)} DXE drivers + {len(RAW_FILES)} RawFiles into {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
