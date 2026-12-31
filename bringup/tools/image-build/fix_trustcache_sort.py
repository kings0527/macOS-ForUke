import sys, struct, hashlib, shutil, subprocess
from pathlib import Path
sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS
ROOT=Path(r'D:\mipad'); OUT=ROOT/'build'/'images-clean'
OLD=ROOT/'build'/'images-16k-ufslog'/'macos-27.3-uke'/'uke-macos'/'payload'/'payload.img'
NEWHASH=bytes.fromhex('7154334a38019f7e422f31c5af1e600f26690c34'); OLDHASH=bytes.fromhex('bcb527c1b45a5f9a31745023f369f315403936d7')
def fat(img,path):
    fs=PyFatFS(str(img),read_only=True); d=fs.readbytes(path); fs.close(); return d
old_tc=fat(OLD,'/EFI/UniXNU/Payloads/kernel.macho.trustcache')
def parse_tc(tc):
    count=struct.unpack_from('<I',tc,0)[0]; offs=list(struct.unpack_from('<%dI'%count,tc,4))
    segs=[]
    for i,st in enumerate(offs):
        en=offs[i+1] if i+1<count else len(tc)
        segs.append((st,en))
    return count,offs,segs
def valid_tc(tc):
    try:
        count,offs,segs=parse_tc(tc)
        if count==0 or count>128: return False,'count'
        for st,en in segs:
            if st<4+count*4 or st&3 or en>len(tc) or en<st or en-st<24 or struct.unpack_from('<I',tc,st)[0]!=2: return False,'seg header %s'%((st,en),)
            entries=struct.unpack_from('<I',tc,st+20)[0]
            if entries>(en-st-24)//24 or en-st!=24+entries*24: return False,'entries'
            prev=None
            for e in range(entries):
                h=tc[st+24+e*24:st+24+e*24+20]; fl=tc[st+24+e*24+20]
                if fl<1 or fl>4: return False,'flag'
                if prev is not None and not (prev<h): return False,'order at seg %d entry %d'%(st,e)
                prev=h
        return True,'ok'
    except Exception as ex: return False,repr(ex)
print('old valid',valid_tc(old_tc))
count,offs,segs=parse_tc(old_tc)
target=None
for i,(st,en) in enumerate(segs):
    entries=struct.unpack_from('<I',old_tc,st+20)[0]
    for e in range(entries):
        h=old_tc[st+24+e*24:st+24+e*24+20]
        if h==OLDHASH: target=(i,st,en,e,entries)
print('target segment',target[:3] if target else None,'entry',target[3] if target else None,'entries',target[4] if target else None)
assert target and target[4]==11
i,st,en,_,entries=target
# rebuild target segment entries: replace old hash with new, sort strictly ascending
ents=[]
for e in range(entries):
    rec=bytearray(old_tc[st+24+e*24:st+24+e*24+24])
    h=bytes(rec[:20])
    if h==OLDHASH: rec[:20]=NEWHASH
    ents.append(bytes(rec))
ents.sort(key=lambda r:r[:20])
# ensure unique hashes
assert len({e[:20] for e in ents})==entries
new_seg=old_tc[st:st+24]+b''.join(ents)
assert len(new_seg)==en-st
new_tc=old_tc[:st]+new_seg+old_tc[en:]
print('new valid',valid_tc(new_tc),'oldhash count',new_tc.count(OLDHASH),'newhash count',new_tc.count(NEWHASH))
assert valid_tc(new_tc)[0]
# write into payload-clean-addon-7035.img (replace trustcache)
payload=OUT/'payload-clean-addon-7035.img'
fs=PyFatFS(str(payload),read_only=False); p='/EFI/UniXNU/Payloads/kernel.macho.trustcache'; fs.remove(p); fs.writebytes(p,new_tc); fs.close()
fs=PyFatFS(str(payload),read_only=True); rb=fs.readbytes(p); fs.close(); assert rb==new_tc
print('payload trustcache fixed',len(rb),hashlib.sha256(rb).hexdigest()[:16])
vb=OUT/'vendor_boot-clean-addon-7035.img'
subprocess.run([sys.executable,str(ROOT/'tools'/'make_vendor_boot.py'),r'D:\uke-dump\stock\vendor_boot_a.img',str(payload),str(vb)],check=True)
print('vb sha',hashlib.sha256(vb.read_bytes()).hexdigest()[:16], 'payload sha',hashlib.sha256(payload.read_bytes()).hexdigest()[:16])
