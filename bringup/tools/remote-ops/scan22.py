import socket, concurrent.futures
def check(ip):
    s=socket.socket(); s.settimeout(0.35)
    try:
        if s.connect_ex((ip,22))==0: return ip
    except Exception: pass
    finally: s.close()
    return None
ips=['192.168.0.%d'%i for i in range(1,255)]
with concurrent.futures.ThreadPoolExecutor(max_workers=128) as ex:
    open_ips=[x for x in ex.map(check,ips) if x]
print('port22 open:',open_ips)
