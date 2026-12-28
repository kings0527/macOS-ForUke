from pathlib import Path
src = Path(r'D:\mipad\build\images-final\macos-27.3-uke\uke-macos\payload\payload.img')
dst = Path(r'D:\mipad\build\images-final\payload-autoboot.img')
d = src.read_bytes()
old = b'timeout = 3'
new = b'timeout = 0'
assert d.count(old) == 1, d.count(old)
d = d.replace(old, new, 1)
assert d.count(b'default = "xnu"') == 1 and d.count(b'data-reset=1') == 1
dst.write_bytes(d)
print('wrote', dst, len(d), 'timeout=0 default=xnu data-reset=1')
