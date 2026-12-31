from pathlib import Path
import re
for label,p in [('clean',r'D:\mipad\artifacts\uke128-clean\extracted\kernel.macho'),('old',r'D:\mipad\build\images-16k-ufslog\payload-kernel-patched.macho')]:
    b=Path(p).read_bytes()
    print('==',label)
    i=0
    while True:
        i=b.find(b'wifi-net:', i)
        if i<0: break
        s=i
        while s>0 and 32<=b[s-1]<127: s-=1
        e=i
        while e<len(b) and 32<=b[e]<127: e+=1
        print('  ', b[s:e].decode('latin1')[:150]); i+=8
log=Path(r'D:\mipad\logs\clean-boot-union.log').read_text(encoding='utf-8',errors='replace')
print('--- log lines with WIFI NET ---')
for ln in log.splitlines():
    if 'WIFI NET' in ln or 'wifi-net' in ln:
        print(ln[:180])
