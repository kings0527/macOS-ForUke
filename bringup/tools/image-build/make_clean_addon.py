import sys, shutil, struct, hashlib
from pathlib import Path
sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS
ROOT=Path(r'D:\mipad'); OUT=ROOT/'build'/'images-clean'
src=OUT/'payload-clean-seeded.img'; dst=OUT/'payload-clean-addon.img'
shutil.copyfile(src,dst)
oldfs=PyFatFS(str(ROOT/'build'/'images-16k-ufslog'/'macos-27.3-uke'/'uke-macos'/'payload'/'payload.img'), read_only=True)
old_adt=oldfs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt')
old_addon=oldfs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
old_tc=oldfs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
oldfs.close()
fs=PyFatFS(str(dst), read_only=True); adt=fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt'); fs.close()
# sanity: clean ADT seed already patched
assert struct.pack('<Q',0x296d02a0) in adt
# locate memory-map node: clean ADT at 13044, props=4, ends 13256
props, children = struct.unpack_from('<II', adt, 13044)
assert props==4 and children==0, (props,children)
# GpuAddon property bytes from old ADT: locate it
idx=old_adt.find(b'GpuAddon\0')
assert idx>0
# property layout: name[32] at start, u32 length at +32, value at +36; total = 36+16 = 52
prop_off = idx
assert prop_off == 13204, prop_off
prop = old_adt[prop_off:prop_off+52]
assert prop[:8]==b'GpuAddon' and struct.unpack_from('<I',prop,32)[0]==16 and prop[36:]==bytes(16), prop.hex()
print('GpuAddon prop at', prop_off, 'len', len(prop))
assert old_adt[13044:13052]==struct.pack('<II',5,0) and old_adt[13052:13060]==b'name\0\0\0\0'
# insert prop at end of clean memory-map node (13256), bump props count
assert adt[13264:13268] == b'name' and struct.unpack_from('<II', adt, 13256) == (1, 0)
adt2 = adt[:13044] + struct.pack('<I', 5) + adt[13048:13256] + prop + adt[13256:]
assert len(adt2)==len(adt)+52==19924, len(adt2)
# verify structure of new ADT: copy of clean parse earlier; check GpuAddon offset
gi=adt2.find(b'GpuAddon\0'); print('new ADT len', len(adt2), 'GpuAddon at', gi, 'seed count', adt2.count(struct.pack('<Q',0x296d02a0)), 'old seed count', adt2.count(struct.pack('<Q',0xf1a11b72)))
assert gi>0 and struct.unpack_from('<I', adt2, 13044)[0]==5
# write into payload: add addon, replace adt and trustcache
fs=PyFatFS(str(dst), read_only=False)
for p in ['/EFI/UniXNU/Payloads/kernel.macho.gpuaddon','/EFI/UniXNU/Payloads/kernel.macho.adt','/EFI/UniXNU/Payloads/kernel.macho.trustcache']:
    if fs.exists(p):
        fs.remove(p); print('removed existing', p)
fs.writebytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon', old_addon); print('wrote addon', len(old_addon))
fs.writebytes('/EFI/UniXNU/Payloads/kernel.macho.adt', adt2); print('wrote adt', len(adt2))
fs.writebytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache', old_tc); print('wrote trustcache', len(old_tc))
fs.close()
# verify
fs=PyFatFS(str(dst), read_only=True)
files=fs.listdir('/EFI/UniXNU/Payloads'); print('files', files)
for n,exp in [('kernel.macho.gpuaddon',old_addon),('kernel.macho.adt',adt2),('kernel.macho.trustcache',old_tc)]:
    got=fs.readbytes('/EFI/UniXNU/Payloads/'+n)
    print(n, len(got), 'match', got==exp, 'sha', hashlib.sha256(got).hexdigest()[:16])
print('toml sha', hashlib.sha256(fs.readbytes('/EFI/UniXNU/unixnu.toml')).hexdigest()[:16])
fs.close()
print('payload sha', hashlib.sha256(dst.read_bytes()).hexdigest()[:16], 'size', dst.stat().st_size)
