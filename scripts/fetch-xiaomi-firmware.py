#!/usr/bin/env python3
"""Fetch Xiaomi Pad 7 (uke) firmware blobs directly from Xiaomi CDN Recovery ROMs.

Streams only the required A/B payload.bin partitions (bluetooth, modem, vendor, odm)
over HTTP Range requests from an official Xiaomi Recovery ROM (.zip) — avoiding a full
6-8 GB download — extracts the needed firmware files into .cache/firmware/ without root,
and deletes every temporary partition image immediately after extraction.
"""
from __future__ import annotations

import argparse
import bz2
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import lzma
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]

ROM_PRESETS = {
    "global": (
        "https://cdnorg.d.miui.com/OS2.0.201.0.VOZMIXM/"
        "uke_global-ota_full-OS2.0.201.0.VOZMIXM-user-15.0-b8194aff89.zip"
    ),
    "cn": (
        "https://cdnorg.d.miui.com/OS2.0.8.0.VOZCNXM/"
        "uke-ota_full-OS2.0.8.0.VOZCNXM-user-15.0-c20facf95e.zip"
    ),
}

# Target destination subpaths under --out (.cache/firmware).
EXACT_TARGETS = {
    "gen71100_gmu.bin": "uke-gpu/gen71100_gmu.bin",
    "gen71100_sqe.fw": "uke-gpu/gen71100_sqe.fw",
    "gen71100_zap.mbn": "uke-gpu/gen71100_zap.mbn",
    "vpu30_2v.mbn": "uke-video-4.0.4/vpu30_2v.mbn",
    "novatek_nt36532_o82_fw_csot.bin": "novatek/novatek_nt36532_o82_fw_csot.bin",
    "novatek_nt36532_o82_fw_tm.bin": "novatek/novatek_nt36532_o82_fw_tm.bin",
    "msbtfw12.mbn": "qca/msbtfw12.mbn",
    "msbtfw12.tlv": "qca/msbtfw12.tlv",
    "msnv12.bin": "qca/msnv12.bin",
    "amss.bin": "wcn6750/amss.bin",
    "m3.bin": "wcn6750/m3.bin",
    "board-2.bin": "wcn6750/board-2.bin",
    "MCU_Upgrade.bin": "nanosic/MCU_Upgrade.bin",
}

DEVAUTH_RE = re.compile(r"^devauth\.(mdt|b[0-9]{2})$")


def target_relpath(filename: str) -> str | None:
    if filename in EXACT_TARGETS:
        return EXACT_TARGETS[filename]
    if DEVAUTH_RE.match(filename):
        return f"devauth/{filename}"
    return None


def http_head_size(url: str) -> int:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "curl/8.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        length = resp.headers.get("Content-Length")
        if not length:
            raise SystemExit(f"CDN response missing Content-Length for {url}")
        return int(length)


def http_range(url: str, start: int, end: int, retries: int = 4) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            headers={"Range": f"bytes={start}-{end}", "User-Agent": "curl/8.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
                expected = end - start + 1
                if len(data) != expected:
                    raise IOError(f"short range read: got {len(data)}, expected {expected}")
                return data
        except (urllib.error.URLError, TimeoutError, IOError) as exc:
            last_err = exc
            time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"HTTP Range {start}-{end} failed after {retries} tries: {last_err}")


def read_source_range(source: str | Path, start: int, end: int) -> bytes:
    if isinstance(source, Path):
        with open(source, "rb") as f:
            f.seek(start)
            return f.read(end - start + 1)
    return http_range(source, start, end)


def source_total_size(source: str | Path) -> int:
    if isinstance(source, Path):
        return source.stat().st_size
    return http_head_size(source)


def locate_payload_in_zip(source: str | Path) -> tuple[int, int]:
    """Locate uncompressed payload.bin (offset, size) inside a remote or local Recovery ROM .zip."""
    total = source_total_size(source)
    tail_len = min(65536, total)
    tail = read_source_range(source, total - tail_len, total - 1)
    eocd = tail.rfind(b"PK\x05\x06")
    if eocd < 0:
        raise SystemExit("ZIP End-of-Central-Directory not found (not a Recovery ROM .zip?)")

    cd_size, cd_off = struct.unpack_from("<II", tail, eocd + 12)
    z64_loc = tail.rfind(b"PK\x06\x07", 0, eocd)
    if z64_loc >= 0:
        z64_off = struct.unpack_from("<Q", tail, z64_loc + 8)[0]
        z64 = read_source_range(source, z64_off, z64_off + 55)
        if z64[:4] != b"PK\x06\x06":
            raise SystemExit("Invalid ZIP64 EOCD record")
        cd_size, cd_off = struct.unpack_from("<QQ", z64, 40)

    cd = read_source_range(source, cd_off, cd_off + cd_size - 1)
    pos = 0
    while pos + 46 <= len(cd):
        if cd[pos : pos + 4] != b"PK\x01\x02":
            break
        comp, = struct.unpack_from("<H", cd, pos + 10)
        csize, usize, nlen, elen, clen = struct.unpack_from("<IIHHH", cd, pos + 20)
        lhoff, = struct.unpack_from("<I", cd, pos + 42)
        name = cd[pos + 46 : pos + 46 + nlen].decode("utf-8", "replace")
        extra = cd[pos + 46 + nlen : pos + 46 + nlen + elen]
        if csize == 0xFFFFFFFF or usize == 0xFFFFFFFF or lhoff == 0xFFFFFFFF:
            ep = 0
            while ep + 4 <= len(extra):
                hid, hsz = struct.unpack_from("<HH", extra, ep)
                if hid == 1:
                    fp = ep + 4
                    if usize == 0xFFFFFFFF:
                        usize, = struct.unpack_from("<Q", extra, fp)
                        fp += 8
                    if csize == 0xFFFFFFFF:
                        csize, = struct.unpack_from("<Q", extra, fp)
                        fp += 8
                    if lhoff == 0xFFFFFFFF:
                        lhoff, = struct.unpack_from("<Q", extra, fp)
                        fp += 8
                ep += 4 + hsz
        if name == "payload.bin":
            if comp != 0:
                raise SystemExit(f"payload.bin is compressed (method={comp}); expected ZIP_STORED")
            lh = read_source_range(source, lhoff, lhoff + 63)
            ln, le = struct.unpack_from("<HH", lh, 26)
            return lhoff + 30 + ln + le, csize
        pos += 46 + nlen + elen + clen

    raise SystemExit("payload.bin not found inside Recovery ROM .zip")


def _read_varint(buf: bytes, i: int) -> tuple[int, int]:
    val = shift = 0
    while True:
        b = buf[i]
        i += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, i
        shift += 7


def _iter_pb(buf: bytes):
    i = 0
    n = len(buf)
    while i < n:
        tag, i = _read_varint(buf, i)
        fnum, wtype = tag >> 3, tag & 7
        if wtype == 0:
            v, i = _read_varint(buf, i)
            yield fnum, wtype, v
        elif wtype == 2:
            ln, i = _read_varint(buf, i)
            yield fnum, wtype, buf[i : i + ln]
            i += ln
        elif wtype == 1:
            yield fnum, wtype, buf[i : i + 8]
            i += 8
        elif wtype == 5:
            yield fnum, wtype, buf[i : i + 4]
            i += 4
        else:
            raise SystemExit(f"Unsupported protobuf wire type {wtype}")


def parse_manifest(manifest_bytes: bytes) -> tuple[int, dict[str, dict]]:
    """Parse CrAU v2 DeltaArchiveManifest without external protobuf dependencies."""
    block_size = 4096
    partitions: dict[str, dict] = {}
    for fnum, wtype, val in _iter_pb(manifest_bytes):
        if fnum == 3 and wtype == 0:
            block_size = val
        elif fnum == 13 and wtype == 2:
            name = ""
            raw_size = 0
            ops = []
            for pf, pw, pv in _iter_pb(val):
                if pf == 1 and pw == 2:
                    name = pv.decode("utf-8", "replace")
                elif pf == 7 and pw == 2:
                    for nf, nw, nv in _iter_pb(pv):
                        if nf == 1 and nw == 0:
                            raw_size = nv
                elif pf == 8 and pw == 2:
                    op_type = 0
                    data_off = 0
                    data_len = 0
                    dst_extents = []
                    for of, ow, ov in _iter_pb(pv):
                        if of == 1 and ow == 0:
                            op_type = ov
                        elif of == 2 and ow == 0:
                            data_off = ov
                        elif of == 3 and ow == 0:
                            data_len = ov
                        elif of == 6 and ow == 2:
                            sb = nb = 0
                            for ef, ew, ev in _iter_pb(ov):
                                if ef == 1 and ew == 0:
                                    sb = ev
                                elif ef == 2 and ew == 0:
                                    nb = ev
                            dst_extents.append((sb, nb))
                    ops.append((op_type, data_off, data_len, dst_extents))
            if name:
                partitions[name] = {"size": raw_size, "ops": ops}
    return block_size, partitions


def _decompress_op(op_type: int, raw: bytes) -> bytes:
    if op_type == 0:  # REPLACE
        return raw
    if op_type == 1:  # REPLACE_BZ
        return bz2.decompress(raw)
    if op_type == 8:  # REPLACE_XZ
        return lzma.decompress(raw)
    if op_type == 14:  # ZSTD
        proc = subprocess.run(["zstd", "-dc"], input=raw, capture_output=True, check=True)
        return proc.stdout
    raise SystemExit(f"Unsupported CrAU install operation type: {op_type}")


def download_partition(
    source: str | Path,
    data_base: int,
    block_size: int,
    part_name: str,
    part_info: dict,
    out_img: Path,
    workers: int,
) -> None:
    """Download and reconstruct a single partition via coalesced parallel HTTP Range requests."""
    raw_size = part_info["size"]
    ops = part_info["ops"]
    data_ops = [op for op in ops if op[2] > 0]
    total_dl = sum(op[2] for op in data_ops)
    print(
        f"[{part_name}] streaming {total_dl / 1048576:.1f} MiB -> "
        f"{raw_size / 1048576:.1f} MiB ({len(ops)} ops)"
    )

    # Pre-allocate sparse output image.
    with open(out_img, "wb") as f:
        if raw_size > 0:
            f.truncate(raw_size)

    # Coalesce adjacent operations into ~8 MiB HTTP Range batches for CDN throughput.
    data_ops.sort(key=lambda op: op[1])
    batches: list[list[tuple[int, int, int, list[tuple[int, int]]]]] = []
    max_batch = 8 * 1024 * 1024
    cur: list[tuple[int, int, int, list[tuple[int, int]]]] = []
    cur_start = cur_end = 0
    for op in data_ops:
        _, off, ln, _ = op
        if cur and (off != cur_end or (off + ln - cur_start) > max_batch):
            batches.append(cur)
            cur = []
        if not cur:
            cur_start = off
        cur.append(op)
        cur_end = off + ln
    if cur:
        batches.append(cur)

    def fetch_and_decode(batch):
        b_start = batch[0][1]
        b_end = batch[-1][1] + batch[-1][2] - 1
        buf = read_source_range(source, data_base + b_start, data_base + b_end)
        results = []
        for op_type, off, ln, dst_extents in batch:
            rel = off - b_start
            chunk = _decompress_op(op_type, buf[rel : rel + ln])
            results.append((dst_extents, chunk))
        return results

    with open(out_img, "r+b") as f:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(fetch_and_decode, b) for b in batches]
            for fut in as_completed(futures):
                for dst_extents, chunk in fut.result():
                    pos = 0
                    for start_block, num_blocks in dst_extents:
                        nbytes = num_blocks * block_size
                        f.seek(start_block * block_size)
                        f.write(chunk[pos : pos + nbytes])
                        pos += nbytes


def _copy_if_wanted(src: Path, out_root: Path, collected: dict[str, Path]) -> None:
    rel = target_relpath(src.name)
    if not rel or rel in collected:
        return
    dst = out_root / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    collected[rel] = dst


def _extract_fat(img: Path, temp_dir: Path, out_root: Path, collected: dict[str, Path]) -> None:
    if not shutil.which("mcopy") or not shutil.which("mdir"):
        raise SystemExit("mtools (mdir/mcopy) is required to extract FAT partitions")
    res = subprocess.run(
        ["mdir", "-i", str(img), "-b", "-/", "::/"],
        capture_output=True,
        text=True,
        check=False,
    )
    for line in res.stdout.splitlines():
        entry = line.strip()
        if not entry.startswith("::/"):
            continue
        name = Path(entry.removeprefix("::/")).name
        if not target_relpath(name):
            continue
        tmp_out = temp_dir / name
        subprocess.run(["mcopy", "-i", str(img), "-o", entry, str(tmp_out)], check=True)
        _copy_if_wanted(tmp_out, out_root, collected)
        tmp_out.unlink(missing_ok=True)


def _extract_erofs(img: Path, temp_dir: Path, out_root: Path, collected: dict[str, Path]) -> None:
    fsck = shutil.which("fsck.erofs")
    if not fsck:
        raise SystemExit("erofs-utils (fsck.erofs) is required to extract EROFS partitions")
    extract_dir = temp_dir / "erofs"
    extract_dir.mkdir(parents=True, exist_ok=True)
    try:
        # Extract only /firmware when possible; fallback to full extract if layout differs.
        proc = subprocess.run(
            [fsck, f"--extract={extract_dir}", "--force", str(img)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 and not any(extract_dir.rglob("*")):
            raise SystemExit(f"fsck.erofs failed on {img.name}: {proc.stderr.strip()}")
        for p in extract_dir.rglob("*"):
            if p.is_file():
                _copy_if_wanted(p, out_root, collected)
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)


def _extract_ext4(img: Path, temp_dir: Path, out_root: Path, collected: dict[str, Path]) -> None:
    debugfs = shutil.which("debugfs")
    if not debugfs:
        raise SystemExit("e2fsprogs (debugfs) is required to extract EXT4 partitions")
    for subdir in ("/firmware", "/firmware/image", "/etc/firmware"):
        ls = subprocess.run(
            [debugfs, "-R", f"ls -p {subdir}", str(img)],
            capture_output=True,
            text=True,
            check=False,
        )
        for line in ls.stdout.splitlines():
            parts = line.split("/")
            if len(parts) < 6:
                continue
            name = parts[5]
            if not target_relpath(name):
                continue
            tmp_out = temp_dir / name
            subprocess.run(
                [debugfs, "-R", f"dump {subdir}/{name} {tmp_out}", str(img)],
                capture_output=True,
                check=False,
            )
            if tmp_out.is_file() and tmp_out.stat().st_size > 0:
                _copy_if_wanted(tmp_out, out_root, collected)
            tmp_out.unlink(missing_ok=True)


def extract_partition_firmware(
    img: Path, temp_dir: Path, out_root: Path, collected: dict[str, Path]
) -> None:
    with open(img, "rb") as f:
        head = f.read(2048)
    if len(head) >= 1028 and struct.unpack_from("<I", head, 1024)[0] == 0xE0F5E1E2:
        _extract_erofs(img, temp_dir, out_root, collected)
    elif len(head) >= 1082 and struct.unpack_from("<H", head, 1080)[0] == 0xEF53:
        _extract_ext4(img, temp_dir, out_root, collected)
    elif len(head) >= 512 and (
        b"FAT" in head[54:90] or head[510:512] == b"\x55\xaa"
    ):
        _extract_fat(img, temp_dir, out_root, collected)
    else:
        print(f"[{img.stem}] unrecognized filesystem magic; skipping", file=sys.stderr)


def verify_gpu_pins(out_root: Path, strict: bool) -> None:
    board_toml = ROOT / "board.toml"
    if not board_toml.is_file():
        return
    board = tomllib.loads(board_toml.read_text())
    pins = board.get("gpu", {}).get("firmware_pins", {})
    mismatches = []
    for name, spec in pins.items():
        p = out_root / "uke-gpu" / name
        if not p.is_file():
            continue
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        ok = digest == spec["sha256"] and p.stat().st_size == spec["bytes"]
        tag = "PIN-MATCH" if ok else "PIN-DIFF"
        print(f"  [{tag}] uke-gpu/{name}: {p.stat().st_size} B sha256={digest}")
        if not ok:
            mismatches.append(name)
    if mismatches and strict:
        raise SystemExit(f"Strict GPU pin mismatch: {mismatches}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--rom",
        choices=sorted(ROM_PRESETS),
        default="cn",
        help="Xiaomi Pad 7 Recovery ROM preset (default: cn)",
    )
    ap.add_argument("--url", default="", help="Override Xiaomi CDN Recovery ROM .zip URL")
    ap.add_argument(
        "--local-zip",
        type=Path,
        default=None,
        help="Read from a local Xiaomi Recovery ROM .zip instead of downloading (the .zip is kept untouched)",
    )
    ap.add_argument(
        "--partitions",
        default="bluetooth,modem,vendor,odm",
        help="Comma-separated payload.bin partitions to stream (default: bluetooth,modem,vendor,odm)",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=ROOT / ".cache/firmware",
        help="Output firmware cache directory (default: .cache/firmware)",
    )
    ap.add_argument("--workers", type=int, default=8, help="Parallel HTTP Range workers")
    ap.add_argument("--strict-gpu-pins", action="store_true", help="Fail if GPU SHA-256 differs from board.toml")
    args = ap.parse_args()

    source: str | Path
    if args.local_zip is not None:
        source = args.local_zip.resolve()
        if not source.is_file():
            raise SystemExit(f"Local Recovery ROM not found: {source}")
    else:
        source = args.url.strip() or ROM_PRESETS[args.rom]
    want_parts = [p.strip() for p in args.partitions.split(",") if p.strip()]
    out_root = args.out.resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    print(f"Source Recovery ROM: {source}")
    payload_off, _payload_size = locate_payload_in_zip(source)
    hdr = read_source_range(source, payload_off, payload_off + 23)
    magic, version, manifest_size, metadata_sig_size = struct.unpack(">4sQQI", hdr)
    if magic != b"CrAU" or version != 2:
        raise SystemExit(f"Unexpected payload header: magic={magic!r} version={version}")

    manifest_bytes = read_source_range(source, payload_off + 24, payload_off + 24 + manifest_size - 1)
    data_base = payload_off + 24 + manifest_size + metadata_sig_size
    block_size, partitions = parse_manifest(manifest_bytes)
    print(f"payload.bin v{version} (block_size={block_size}, {len(partitions)} partitions)")

    collected: dict[str, Path] = {}
    workdir = Path(tempfile.mkdtemp(prefix="uke-xiaomi-fw-"))
    try:
        for part in want_parts:
            if part not in partitions:
                print(f"[{part}] not present in payload.bin; skipping", file=sys.stderr)
                continue
            part_img = workdir / f"{part}.img"
            try:
                download_partition(
                    source, data_base, block_size, part, partitions[part], part_img, args.workers
                )
                extract_partition_firmware(part_img, workdir, out_root, collected)
            finally:
                # Immediately reclaim disk space after each partition.
                part_img.unlink(missing_ok=True)
    finally:
        # Always remove every temporary ROM/partition file.
        shutil.rmtree(workdir, ignore_errors=True)

    print(f"\nExtracted {len(collected)} firmware file(s) into {out_root}:")
    for rel in sorted(collected):
        p = collected[rel]
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        print(f"  {rel:44s} {p.stat().st_size:9d} B  sha256={digest[:16]}...")

    verify_gpu_pins(out_root, strict=args.strict_gpu_pins)
    if not collected:
        raise SystemExit("No firmware files were extracted!")


if __name__ == "__main__":
    main()
