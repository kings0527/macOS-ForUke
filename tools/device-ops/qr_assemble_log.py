import re, sys, zlib
from pathlib import Path
B = Path(r'D:\mipad\qrlog\blocks')
OUT = Path(r'D:\mipad\qrlog')
n = 57
missing = [k for k in range(n) if not (B / f'{k:03d}.bin').exists()]
raw = b''.join((B / f'{k:03d}.bin').read_bytes() if (B / f'{k:03d}.bin').exists() else b'\x00' * 720 for k in range(n))
# strip zeros for readability, but keep block markers
parts = []
for k in range(n):
    p = B / f'{k:03d}.bin'
    if p.exists():
        parts.append(p.read_bytes())
    else:
        parts.append(b'\n<<<MISSING BLOCK %d>>>\n' % k)
text = b''.join(parts).decode('utf-8', 'replace')
(OUT / 'partial_raw_text.txt').write_text(text, encoding='utf-8')
lines = [l.strip() for l in text.split('\n') if l.strip()]
print('missing', missing)
print('total chars', len(text), 'lines', len(lines))
# print log lines (with timestamps) tail
ts = [l for l in lines if re.match(r'^\d\d:\d\d:\d\d', l)]
print('timestamped lines', len(ts))
for l in ts[-80:]:
    print(l[:180])
