import socket,ssl,threading,subprocess,datetime as dt,json,uuid,time
from admit import admit_http,MAX_HEADER
from envelope import snapshot
HOST=b"synthetic.test";TOKEN=b"a"*64
def configure(ctx):
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    def sni(sock,name,context):
        if name!=HOST.decode():return ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME
    ctx.sni_callback=sni
def reply(conn,status,payload=b"{}"):
    reason={200:"OK",400:"Bad Request",401:"Unauthorized",404:"Not Found",405:"Method Not Allowed",431:"Request Header Fields Too Large",503:"Service Unavailable"}[status]
    conn.settimeout(0.5)
    conn.sendall(f"HTTP/1.1 {status} {reason}\r\nContent-Type: application/json\r\nContent-Length: {len(payload)}\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n".encode()+payload)
def serve_once(listener,sslctx,child,config,launcher,metric):
    with listener.accept()[0] as raw:
        raw.settimeout(2)
        try:
            with sslctx.wrap_socket(raw,server_side=True) as conn:
                start=time.monotonic();data=b""
                while b"\r\n\r\n" not in data:
                    remaining=1-(time.monotonic()-start)
                    if remaining<=0:raise TimeoutError()
                    if len(data)>=MAX_HEADER:
                        return reply(conn,431)
                    conn.settimeout(remaining)
                    block=conn.recv(min(1024,MAX_HEADER-len(data)))
                    if not block:return
                    data+=block
                if data.find(b"\r\n\r\n")+4!=len(data):
                    return reply(conn,400)
                status=admit_http(data,expected_host=HOST,service_token=TOKEN)
                payload=b"{}"
                if status==200:
                    metric["spawn"]+=1
                    begin=dt.datetime.now(dt.timezone.utc)
                    try:
                        # Fixture only. Exact trusted launcher bounds child stdout,
                        # suppresses child stderr and kills its process group.
                        result=subprocess.run([launcher,child,config],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=7,env={"PATH":"/usr/bin:/bin","LANG":"C"})
                    except (OSError,subprocess.TimeoutExpired):
                        return reply(conn,503)
                    end=dt.datetime.now(dt.timezone.utc)
                    p=snapshot(site="synthetic-site",room="synthetic-room",cap_id="synthetic-light",snapshot_id="synthetic-"+uuid.uuid4().hex,raw=result.stdout,begin=begin,end=end,now=end,authenticated=True,exit_ok=result.returncode==0)
                    payload=json.dumps(p,separators=(",",":")).encode()
                    if len(payload)>4096:return reply(conn,503)
                reply(conn,status,payload)
        except (OSError,ValueError):return
