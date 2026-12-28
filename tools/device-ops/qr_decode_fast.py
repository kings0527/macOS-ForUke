import cv2, struct, zlib, time, sys, re
from pathlib import Path
from pyzbar import pyzbar

VIDEO = sys.argv[1]; OUT = Path(sys.argv[2]); START = int(sys.argv[3]) if len(sys.argv) > 3 else 0
OUT.mkdir(parents=True, exist_ok=True)
BLOCKS = OUT / 'blocks'; BLOCKS.mkdir(exist_ok=True)
LOG = open(OUT / 'decode.log', 'a', encoding='utf-8')
def P(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()

def recover_frame(data: bytes):
    cands = []
    try: cands.append(data.decode('utf-8').encode('latin-1'))
    except Exception: pass
    cands.append(data)
    for raw in cands:
        if len(raw) >= 752 and raw[:2] == b'OS':
            seq = struct.unpack_from('<I', raw, 8)[0]; bcount = struct.unpack_from('<I', raw, 12)[0]
            if seq < 100000 and 1 <= bcount <= 1000:
                return raw
    return None

cap = cv2.VideoCapture(VIDEO)
n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); fps = cap.get(cv2.CAP_PROP_FPS)
cap.set(cv2.CAP_PROP_POS_FRAMES, START)
blocks = {int(p.stem): p.read_bytes() for p in BLOCKS.glob('*.bin')}
meta = {}
P('decode_fast start frame', START, 'of', n, 'existing', len(blocks))
i = START; t0 = time.time(); hits = 0
while True:
    ok, frame = cap.read()
    if not ok: break
    if (i - START) % 2 == 0:
        found = []
        for sc in (0.35, 0.5, 0.75):
            im = cv2.resize(frame, None, fx=sc, fy=sc) if sc != 1.0 else frame
            rs = pyzbar.decode(im)
            if rs: found = rs; break
        for r in found:
            raw = recover_frame(r.data)
            if raw is None:
                P(f'frame {i} QR non-onesend len={len(r.data)} head={r.data[:30]!r}'); continue
            hits += 1
            magic, ver, flags_, sess, seq, bcount, blen, rsv, plen, psum = struct.unpack_from('<2sBBIIIHHII', raw, 0)
            crc = struct.unpack_from('<I', raw, 748)[0]; payload = raw[28:748]
            calc = zlib.crc32(payload, zlib.crc32(raw[:28])) & 0xffffffff
            bidx = seq - seq // 5
            if crc == calc and bidx not in blocks:
                blocks[bidx] = payload; (BLOCKS / f'{bidx:03d}.bin').write_bytes(payload)
                meta[bidx] = dict(seq=seq, bcount=bcount, plen=plen, psum=psum, session=sess)
                P(f't={i/fps:5.2f}s frame {i:4d} HIT seq={seq} block={bidx}/{bcount} plen={plen} new={len(blocks)}')
            elif crc != calc and bidx not in blocks:
                P(f't={i/fps:5.2f}s frame {i} seq={seq} bad crc')
        if i % 200 == 0:
            P(f'... frame {i}/{n} t={i/fps:.1f}s hits={hits} blocks={len(blocks)} elapsed={time.time()-t0:.0f}s')
    i += 1
cap.release()
bcount = max(meta.values(), key=lambda m: m['bcount'])['bcount'] if meta else 57
plen = max(meta.values(), key=lambda m: m['plen'])['plen'] if meta else 40426
P('decode_fast done frames', i, 'hits', hits, 'blocks', len(blocks), 'bcount', bcount, 'missing', [k for k in range(bcount) if k not in blocks])
d = bytearray()
for k in range(bcount): d += blocks.get(k, b'\x00' * 720)
raw = bytes(d[:plen])
(OUT / 'envelope_raw.bin').write_bytes(raw)
txt = b''.join((blocks[k] if k in blocks else (b'\n<<<MISSING BLOCK %d>>>\n' % k)) for k in range(bcount)).decode('utf-8', 'replace')
(OUT / 'text.txt').write_text(txt, encoding='utf-8')
if raw[:4] == b'LMS1':
    name_len, mime_len, log_len, log_crc, log_len2, log_crc2 = struct.unpack_from('<HHIIII', raw, 6)
    logd = raw[26 + name_len + mime_len:26 + name_len + mime_len + log_len]
    (OUT / 'unixnu_log.txt').write_bytes(logd)
    P('envelope logLen', log_len, 'got', len(logd), 'crc', hex(zlib.crc32(logd) & 0xffffffff), 'expected', hex(log_crc))
    t = logd.decode('utf-8', 'replace')
    for pat in ('last panic', 'UKEP:', 'UKELASTLOG', 'UKE LAST PRAM', 'pram slot 0x37F', 'pram find', 'DarwinBoot:', 'handoff', 'xnu:', 'No loader', 'no loader', 'boot refused', 'LoadImage', 'menu:'):
        for m in re.finditer(re.escape(pat), t, re.I):
            s = max(0, m.start() - 80); e = min(len(t), m.end() + 200)
            print('  HIT', pat, '->', repr(t[s:e][:280]))
