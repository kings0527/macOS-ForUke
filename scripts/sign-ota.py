#!/usr/bin/env python3
"""Ed25519 detached signing and verification utility for UniXNU Updater.

Domain-separated formats:
  - Public key string : uxed1:<base64(32B raw Ed25519 public key)>  (also accepts 64-char hex)
  - Private key string: uxedpriv1:<base64(32B raw Ed25519 seed)>   (also accepts 64-char hex)
  - Signature file    : uxsig1:<base64(64B raw Ed25519 signature)>

Signed messages:
  - file mode     : b"UX-ED25519-FILE-v1\n"     + sha256_hex_lowercase.encode("ascii") + b"\n"
  - manifest mode : b"UX-ED25519-MANIFEST-v1\n" + exact_raw_bytes
"""
import argparse
import base64
import hashlib
import os
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

FILE_DOMAIN = b"UX-ED25519-FILE-v1\n"
MANIFEST_DOMAIN = b"UX-ED25519-MANIFEST-v1\n"


def format_pub(raw32: bytes) -> str:
    if len(raw32) != 32:
        raise ValueError("Ed25519 public key must be 32 bytes")
    return "uxed1:" + base64.b64encode(raw32).decode("ascii")


def format_priv(seed32: bytes) -> str:
    if len(seed32) != 32:
        raise ValueError("Ed25519 private seed must be 32 bytes")
    return "uxedpriv1:" + base64.b64encode(seed32).decode("ascii")


def format_sig(sig64: bytes) -> str:
    if len(sig64) != 64:
        raise ValueError("Ed25519 signature must be 64 bytes")
    return "uxsig1:" + base64.b64encode(sig64).decode("ascii")


def parse_fixed_b64_or_hex(s: str, prefix: str, want_len: int) -> bytes:
    t = s.strip()
    if t.startswith(prefix):
        raw = base64.b64decode(t[len(prefix):].strip(), validate=True)
    elif len(t) == want_len * 2:
        raw = bytes.fromhex(t)
    else:
        raise ValueError(f"Expected {prefix}<base64> or {want_len * 2}-char hex")
    if len(raw) != want_len:
        raise ValueError(f"Decoded length {len(raw)} != expected {want_len}")
    return raw


def load_private_key(key_file: str | None, key_env: str | None) -> Ed25519PrivateKey:
    if key_env:
        val = os.environ.get(key_env, "").strip()
        if not val:
            raise SystemExit(f"Environment variable {key_env} is empty or unset")
    elif key_file:
        val = Path(key_file).read_text(encoding="utf-8").strip()
    else:
        raise SystemExit("Provide either --key or --key-env")
    seed = parse_fixed_b64_or_hex(val, "uxedpriv1:", 32)
    return Ed25519PrivateKey.from_private_bytes(seed)


def load_public_key(pub_str: str) -> Ed25519PublicKey:
    raw = parse_fixed_b64_or_hex(pub_str, "uxed1:", 32)
    return Ed25519PublicKey.from_public_bytes(raw)


def sha256_file_hex(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            buf = f.read(262144)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def file_message(path: Path) -> bytes:
    return FILE_DOMAIN + sha256_file_hex(path).encode("ascii") + b"\n"


def manifest_message(path: Path) -> bytes:
    return MANIFEST_DOMAIN + path.read_bytes()


def self_test() -> None:
    import tempfile

    priv = Ed25519PrivateKey.generate()
    seed = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    pub_str = format_pub(pub_raw)
    priv_str = format_priv(seed)

    with tempfile.TemporaryDirectory(prefix="uxed-test-") as td:
        td_p = Path(td)
        f = td_p / "artifact.zip"
        f.write_bytes(b"unixnu-test-payload-" * 100)
        sig_f = format_sig(priv.sign(file_message(f)))
        raw_sig_f = parse_fixed_b64_or_hex(sig_f, "uxsig1:", 64)
        load_public_key(pub_str).verify(raw_sig_f, file_message(f))

        # Tamper must fail
        f.write_bytes(b"unixnu-test-payload-" * 99 + b"X")
        try:
            load_public_key(pub_str).verify(raw_sig_f, file_message(f))
            raise AssertionError("Tampered file accepted")
        except InvalidSignature:
            pass

        # Manifest round-trip + domain separation check
        m = td_p / "manifest.json"
        m.write_text('{"version":"0.3.6"}\n', encoding="utf-8")
        sig_m = format_sig(priv.sign(manifest_message(m)))
        raw_sig_m = parse_fixed_b64_or_hex(sig_m, "uxsig1:", 64)
        load_public_key(pub_str).verify(raw_sig_m, manifest_message(m))
        try:
            # File domain sig must NOT verify under manifest domain
            load_public_key(pub_str).verify(raw_sig_m, file_message(m))
            raise AssertionError("Cross-domain signature replay accepted")
        except InvalidSignature:
            pass

    print(f"[PASS] Ed25519 sign-ota.py self-test OK (pub={pub_str[:22]}..., priv_len={len(priv_str)})")


def main() -> None:
    ap = argparse.ArgumentParser(description="Ed25519 detached signer/verifier for UniXNU Updater")
    sub = ap.add_subparsers(dest="cmd")

    p_kg = sub.add_parser("keygen", help="Generate a new Ed25519 signing keypair")
    p_kg.add_argument("--priv-out", required=True, help="Output file for private key (chmod 0600)")
    p_kg.add_argument("--pub-out", help="Optional output file for public key")

    for name in ("sign-file", "sign-manifest"):
        ps = sub.add_parser(name)
        ps.add_argument("--key", help="Private key file path")
        ps.add_argument("--key-env", help="Environment variable containing private key")
        ps.add_argument("--in", dest="in_file", required=True)
        ps.add_argument("--out", dest="out_file", required=True)

    for name in ("verify-file", "verify-manifest"):
        pv = sub.add_parser(name)
        pv.add_argument("--pub", required=True, help="Public key (uxed1:... or 64-char hex)")
        pv.add_argument("--in", dest="in_file", required=True)
        pv.add_argument("--sig", required=True, help="Detached .sig file")

    sub.add_parser("self-test")

    args = ap.parse_args()
    if args.cmd == "self-test" or args.cmd is None:
        self_test()
        return

    if args.cmd == "keygen":
        priv = Ed25519PrivateKey.generate()
        seed = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        priv_str = format_priv(seed) + "\n"
        pub_str = format_pub(pub_raw)
        priv_p = Path(args.priv_out)
        if priv_p.exists():
            raise SystemExit(f"Refusing to overwrite existing key file: {priv_p}")
        fd = os.open(priv_p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(priv_str)
        if args.pub_out:
            Path(args.pub_out).write_text(pub_str + "\n", encoding="utf-8")
        print(f"[ED25519] Private key saved (0600): {priv_p}")
        print(f"[ED25519] Public key (uxed1) : {pub_str}")
        print(f"[ED25519] Public key (hex)   : {pub_raw.hex()}")
        return

    if args.cmd in ("sign-file", "sign-manifest"):
        priv = load_private_key(args.key, args.key_env)
        in_p = Path(args.in_file)
        msg = file_message(in_p) if args.cmd == "sign-file" else manifest_message(in_p)
        sig_str = format_sig(priv.sign(msg))
        Path(args.out_file).write_text(sig_str + "\n", encoding="utf-8")
        print(f"[ED25519] Signed {in_p.name} -> {args.out_file}")
        return

    if args.cmd in ("verify-file", "verify-manifest"):
        pub = load_public_key(args.pub)
        in_p = Path(args.in_file)
        msg = file_message(in_p) if args.cmd == "verify-file" else manifest_message(in_p)
        sig_txt = Path(args.sig).read_text(encoding="utf-8").strip()
        sig_raw = parse_fixed_b64_or_hex(sig_txt, "uxsig1:", 64)
        try:
            pub.verify(sig_raw, msg)
        except InvalidSignature:
            print("[FAIL] Ed25519 signature INVALID", file=sys.stderr)
            sys.exit(2)
        print(f"[PASS] Ed25519 signature VALID for {in_p.name}")
        return


if __name__ == "__main__":
    main()
