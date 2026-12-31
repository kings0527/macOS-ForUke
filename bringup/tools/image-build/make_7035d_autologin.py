"""Build payload-clean-addon-7035d.img: 7035c (r16 UEFI + clean kernel + seed 0x296d02a0
+ GPU addon V2 7035cd1 + gpu-bundle-system=0) but with the 12-25 87 GiB data seed that
skips Setup Assistant and auto-logs in user uke (uke:uke1234)."""
import hashlib, shutil, struct, subprocess, sys, tomllib
from pathlib import Path
sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS
ROOT=Path(r'D:\mipad'); OUT=ROOT/'build'/'images-clean'
src=OUT/'payload-clean-addon-7035c.img'; dst=OUT/'payload-clean-addon-7035d.img'
seed=ROOT/'artifacts'/'seed'/'data.dbr'
seed_b=seed.read_bytes(); print('seed',len(seed_b),hashlib.sha256(seed_b).hexdigest()[:16],seed_b[:8])
assert hashlib.sha256(seed_b).hexdigest()=='6d75b124f1c3508ee5e47b77f33a0f104709c1a5f7861b1200582773e457de45'
shutil.copyfile(src,dst)
fs=PyFatFS(str(dst),read_only=False)
fs.remove('/EFI/UniXNU/Payloads/scratch-data.img')
fs.writebytes('/EFI/UniXNU/Payloads/scratch-data.img',seed_b)
fs.close()
fs=PyFatFS(str(dst),read_only=True)
s=fs.readbytes('/EFI/UniXNU/Payloads/scratch-data.img')
t=fs.readbytes('/EFI/UniXNU/unixnu.toml').decode(); d=tomllib.loads(t)
adt=fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt'); tc=fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache'); add=fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon'); fs.close()
args=d['entry'][0]['args']
print('payload',dst.stat().st_size,'scratch sha',hashlib.sha256(s).hexdigest()[:16],'len',len(s))
print('args len',len(args),'gpu-bundle-system=0' in args,'data-reset=1' in args,'data-fua=1' in args,'gpu-addon=1' in args)
print('adt GpuAddon',adt.find(b'GpuAddon\0'),'memmap',struct.unpack_from('<I',adt,13044)[0],'addon count',struct.unpack_from('<I',add,8)[0],'tc has cfa6',bytes.fromhex('cfa6cee8131cd73177f6440c4d02823182e6243f') in tc)
assert hashlib.sha256(s).hexdigest()=='6d75b124f1c3508ee5e47b77f33a0f104709c1a5f7861b1200582773e457de45'
assert 'gpu-bundle-system=0' in args and 'data-reset=1' in args and 'gpu-addon=1' in args
assert adt.find(b'GpuAddon\0')==13256 and struct.unpack_from('<I',add,8)[0]==30
vb=OUT/'vendor_boot-clean-addon-7035d.img'
subprocess.run([sys.executable,str(ROOT/'tools'/'make_vendor_boot.py'),r'D:\uke-dump\stock\vendor_boot_a.img',str(dst),str(vb)],check=True)
print('payload sha',hashlib.sha256(dst.read_bytes()).hexdigest())
print('vendor_boot sha',hashlib.sha256(vb.read_bytes()).hexdigest())

