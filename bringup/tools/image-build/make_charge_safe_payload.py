#!/usr/bin/env python3
"""Build a charge-safe payload.img from the final payload:
   - UniXNU menu timeout stays 3 s
   - the DEFAULT entry becomes the built-in 'shutdown' action (instead of 'xnu')
   - the xnu args get data-reset=0 (so even an accidental xnu boot never resets Data)
   - xnu entry kept intact otherwise
All edits are same-length in-place byte replacements (FAT file size unchanged).
"""
from pathlib import Path
import sys, tomllib

SRC = Path(r'D:\mipad\build\images-final\macos-27.3-uke\uke-macos\payload\payload.img')
DST = Path(r'D:\mipad\build\images-final\payload-charge.img')

src_bytes = SRC.read_bytes()
d = src_bytes

def rep(data: bytes, old: bytes, new: bytes):
    n = data.count(old)
    assert n == 1, (old, n)
    return data.replace(old, new, 1)

# lengths: 'timeout = 3' (11) -> 'timeout=3' (9)   : -2
# 'default = "xnu"' (15) -> 'default="shutdown"' (18): +3
# 'autoload = false' (16) -> 'autoload=false' (14)  : -2
# total -1: to keep the file length identical, grow something by 1: the 'kits' header line 'version = 1' (11) -> 'version = 10'?? no.
d = rep(d, b'timeout = 3', b'timeout=3')
d = rep(d, b'default = "xnu"', b'default="shutdown"')
d = rep(d, b'autoload = false', b'autoload=false')
# total delta currently -1; add one byte by padding the config with one space at the end of [boot] block:
# 'kits]\nautoload=false' -> insert a space after '[kits]' line? TOML allows trailing spaces on a line.
d = d.replace(b'[kits]\nautoload=false', b'[kits] \nautoload=false', 1)
assert len(d) == len(src_bytes), (len(d), len(src_bytes))

# data-reset=1 -> 0 inside the args string (same length)
assert d.count(b'data-reset=1') == 1
d = d.replace(b'data-reset=1', b'data-reset=0', 1)

# validate TOML slice
i = d.find(b'version = 1')
j = d.find(b'[[entry]]', i)
toml = d[i:j].decode()
print(toml)
cfg = tomllib.loads(toml)
assert cfg['boot']['timeout'] == 3
assert cfg['boot']['default'] == 'shutdown'
print('config parsed OK:', cfg)

DST.write_bytes(d)
print('wrote', DST, len(d))
