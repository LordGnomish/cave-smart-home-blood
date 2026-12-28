"""Test-only local TLS client API -> native loopback reader fixture; no physical device."""
import json,os,pathlib,socket,ssl,subprocess,sys,tempfile,threading,time,hashlib
if not __debug__:
    raise SystemExit("fixture assertions must be enabled")
if len(sys.argv)!=3:
    raise SystemExit("usage: test_native_api.py FIXTURE_BINARY LAUNCHER_BINARY")
BIN=str(pathlib.Path(sys.argv[1]).resolve(strict=True))
LAUNCHER=str(pathlib.Path(sys.argv[2]).resolve(strict=True))
from server import serve_once,configure,TOKEN
HOST='bridge.fixture.test'
ids=['11111111-1111-1111-1111-111111111111','22222222-2222-2222-2222-222222222222','33333333-3333-3333-3333-333333333333']
kinds=['light','device','zigbee_connectivity']
paths=[f'GET /clip/v2/resource/{kind}/{uid} HTTP/1.1'.encode() for kind,uid in zip(kinds,ids)]
def openssl(*args):subprocess.run(['openssl',*map(str,args)],check=True,capture_output=True,timeout=20)
def setup(d):
    openssl('req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=Synthetic Chain CA','-addext','basicConstraints=critical,CA:TRUE','-addext','keyUsage=critical,keyCertSign,cRLSign','-addext','subjectKeyIdentifier=hash','-keyout',d/'ca.key','-out',d/'ca.pem')
    openssl('req','-newkey','rsa:2048','-nodes','-subj',f'/CN={HOST}','-keyout',d/'server.key','-out',d/'server.csr')
    (d/'ext').write_text(f'subjectAltName=DNS:{HOST}\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid,issuer\nsubjectKeyIdentifier=hash\n')
    openssl('x509','-req','-in',d/'server.csr','-CA',d/'ca.pem','-CAkey',d/'ca.key','-CAcreateserial','-days','1','-extfile',d/'ext','-out',d/'server.pem')
    (d/'empty-ca').mkdir()
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(d/'server.pem',d/'server.key')
    return ctx
def envelope(v):return json.dumps({'errors':[],'data':[v]},separators=(',',':')).encode()
def docs(on):
    return [
      envelope({'id':ids[0],'type':'light','owner':{'rid':ids[1],'rtype':'device'},'on':{'on':on},'dimming':{'brightness':73.31}}),
      envelope({'id':ids[1],'type':'device','services':[{'rid':ids[0],'rtype':'light'},{'rid':ids[2],'rtype':'zigbee_connectivity'}]}),
      envelope({'id':ids[2],'type':'zigbee_connectivity','owner':{'rid':ids[1],'rtype':'device'},'status':'connected'})]
def run(d,ctx,server_ctx,client_ctx,name,bodies,expected,requests_expected=3,token=TOKEN,host=HOST):
    listener=socket.socket();listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);listener.bind(("127.0.0.1",18443));listener.listen(4);listener.settimeout(.1)
    done=threading.Event();requests=[];errors=[]
    def bridge():
        try:
            while not done.is_set():
                try:raw,_=listener.accept()
                except socket.timeout:continue
                with raw:
                    raw.settimeout(2)
                    try:
                        with ctx.wrap_socket(raw,server_side=True) as conn:
                            req=b""
                            while b"\r\n\r\n" not in req and len(req)<8192:
                                x=conn.recv(1024)
                                if not x:break
                                req+=x
                            if not req:continue
                            idx=len(requests);requests.append(req)
                            if idx>=3 or req.split(b"\r\n")[0]!=paths[idx] or b"\r\nhue-application-key: synthetic-key\r\n" not in req.lower():
                                errors.append("wrong path/key");continue
                            body=bodies[idx]
                            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+str(len(body)).encode()+b"\r\nConnection: close\r\n\r\n"+body)
                    except (OSError,ssl.SSLError):
                        if requests_expected!=0:errors.append("unexpected bridge TLS failure")
        finally:listener.close()
    binding=d/"binding.json";binding.write_text(json.dumps({"ip":"10.2.3.4","prefix":24,"hostname":host,"light_id":ids[0],"device_id":ids[1],"zigbee_id":ids[2]},separators=(",",":")));binding.chmod(0o600)
    bridge_thread=threading.Thread(target=bridge);bridge_thread.start()
    metric={"spawn":0}
    try:
        with socket.socket() as service:
            service.bind(("127.0.0.1",0));service.listen(1);port=service.getsockname()[1]
            gateway_thread=threading.Thread(target=serve_once,args=(service,server_ctx,BIN,str(d),LAUNCHER,metric));gateway_thread.start()
            with socket.create_connection(("127.0.0.1",port),timeout=2) as raw:
                with client_ctx.wrap_socket(raw,server_hostname="synthetic.test") as s:
                    s.settimeout(8);s.sendall(b"GET /v1/room-snapshot HTTP/1.1\r\nHost: synthetic.test\r\nAuthorization: Bearer "+token+b"\r\nConnection: close\r\n\r\n")
                    response=b""
                    while True:
                        block=s.recv(4096)
                        if not block:break
                        response+=block
            gateway_thread.join(8)
            assert not gateway_thread.is_alive()
        if token!=TOKEN:
            assert response.startswith(b"HTTP/1.1 401") and metric["spawn"]==0
        else:
            assert response.startswith(b"HTTP/1.1 200") and metric["spawn"]==1,response
            doc=json.loads(response.split(b"\r\n\r\n",1)[1]);cap=doc["capabilities"][0]
            assert doc["read_only"] is True and doc["write_policy"]=="deny_all"
            if expected is None:assert cap["availability"]=="missing" and "value" not in cap,cap
            else:assert cap["availability"]=="measured" and cap["value"] is expected,cap
    finally:
        done.set();bridge_thread.join(3)
    assert not bridge_thread.is_alive() and not errors and len(requests)==requests_expected,(name,errors,len(requests))
    print("PASS",name)
with tempfile.TemporaryDirectory() as tmp:
    d=pathlib.Path(tmp);ctx=setup(d)
    ca=d/"ca.pem";ca.chmod(0o600);(d/"empty-ca").chmod(0o700)
    pin=d/"ca.sha256";pin.write_text(hashlib.sha256(subprocess.check_output(["openssl","x509","-in",str(ca),"-outform","DER"])).hexdigest());pin.chmod(0o600)
    key=d/"app.key";key.write_bytes(b"synthetic-key");key.chmod(0o600)
    openssl("req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=synthetic.test","-addext","subjectAltName=DNS:synthetic.test","-keyout",d/"api.key","-out",d/"api.pem")
    service_ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);service_ctx.load_cert_chain(d/"api.pem",d/"api.key");configure(service_ctx)
    client_ctx=ssl.create_default_context(cafile=str(d/"api.pem"))
    run(d,ctx,service_ctx,client_ctx,"native on plus brightness",docs(True),True)
    run(d,ctx,service_ctx,client_ctx,"native off plus brightness",docs(False),False)
    malformed=docs(True);malformed[2]=b"{"
    run(d,ctx,service_ctx,client_ctx,"native malformed third resource",malformed,None)
    run(d,ctx,service_ctx,client_ctx,"wrong client token never starts native",docs(True),None,0,b"b"*64)
    run(d,ctx,service_ctx,client_ctx,"wrong bridge identity before device header",docs(True),None,0,host="wrong.fixture.test")
print("5/5 native reader to client API TLS fixture")
