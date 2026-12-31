import socket, concurrent.futures
def check(ip):
    s=socket.socket(); s.settimeout(1.0)
    try:
        if s.connect_ex((ip,22))==0:
            try:
                s.settimeout(1.0); banner=s.recv(80).decode('latin1','replace').strip()
            except Exception: banner=''
            return (ip,banner)
    except Exception: pass
    finally: s.close()
    return None
ips=['192.168.0.%d'%i for i in range(1,255)]
with concurrent.futures.ThreadPoolExecutor(max_workers=128) as ex:
    res=[x for x in ex.map(check,ips) if x]
for ip,b in res: print(ip,'|',b)
