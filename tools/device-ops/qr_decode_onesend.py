import cv2, struct, zlib, time
from pathlib import Path
from pyzbar import pyzbar

VIDEO = r'D:\mipad\qrlog\VID20261228172702.mp4'
OUT = Path(r'D:\mipad\qrlog')
BLOCKS = OUT / 'blocks'
BLOCKS.mkdir(exist_ok=True)
LOG = open(OUT / 'decode_scan.log', 'a', encoding='utf-8')
def P(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()

def recover_frame(data: bytes):
    cands = []
    try:
        cands.append(data.decode('utf-8').encode('latin-1'))
    except Exception:
        pass
    cands.append(data)
    for raw in cands:
        if len(raw) >= 752 and raw[:2] == b'OS':
            seq = struct.unpack_from('<I', raw, 8)[0]; bcount = struct.unpack_from('<I', raw, 12)[0]
            if seq < 100000 and 1 <= bcount <= 1000:
                return raw
    return None

cap = cv2.VideoCapture(VIDEO)
n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); fps = cap.get(cv2.CAP_PROP_FPS)
blocks = {int(p.stem): p.read_bytes() for p in BLOCKS.glob('*.bin')}
meta = {}
P('multi-scale scan start; existing blocks', len(blocks))
i = 0; t0 = time.time(); hits = 0
while True:
    ok, frame = cap.read()
    if not ok: break
    if i >= 200 and i % 2 == 0:
        found = []
        for sc in (0.35, 0.5, 0.75, 1.0):
            im = cv2.resize(frame, None, fx=sc, fy=sc) if sc != 1.0 else frame
            rs = pyzbar.decode(im)
            if rs:
                found = rs; break
        for r in found:
            raw = recover_frame(r.data)
            if raw is None: continue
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
                P(f't={i/fps:5.2f}s frame {i:4d} seq={seq} bad crc')
        if i % 200 == 0:
            P(f'... progress frame {i}/{n} t={i/fps:.1f}s hits={hits} blocks={len(blocks)} elapsed={time.time()-t0:.0f}s')
    i += 1
cap.release()
P('multi-scale scan done frames', i, 'hits', hits, 'blocks', len(blocks), 'time', round(time.time()-t0, 1))
missing = [k for k in range(57) if k not in blocks]
P('missing blocks', missing)
# dump raw concatenation for later
d = bytearray()
for k in range(57): d += blocks.get(k, b'\x00' * 720)
(OUT / 'frames_raw.bin').write_bytes(bytes(d))
