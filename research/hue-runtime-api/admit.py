import hmac,re
MAX_HEADER=8192
MAX_LINE=1024
TOKEN=re.compile(rb"[0-9a-f]{64}")
HEADER=re.compile(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
def admit_http(raw,*,expected_host,service_token):
    # Synthetic HTTP request admission only. Actual HTTP server/TLS must preserve
    # raw request framing, enforce same bounds and reject pipelining/smuggling.
    if not isinstance(service_token,bytes) or not TOKEN.fullmatch(service_token): return 503
    if not isinstance(expected_host,bytes) or not re.fullmatch(rb"[a-z0-9.-]{1,128}",expected_host): return 503
    if not isinstance(raw,bytes) or len(raw)>MAX_HEADER: return 431
    if not raw.endswith(b"\r\n\r\n"): return 400
    lines=raw[:-4].split(b"\r\n")
    if len(lines)>33 or any(len(l)>MAX_LINE or any(b<0x20 or b>0x7e for b in l) for l in lines):return 400
    req=lines[0].split(b" ")
    if len(req)!=3 or req[2]!=b"HTTP/1.1":return 400
    headers={}
    for l in lines[1:]:
        k,sep,v=l.partition(b":")
        if not sep or not HEADER.fullmatch(k) or not v.startswith(b" "):return 400
        k=k.lower();v=v[1:]
        if not v or v!=v.strip() or k in headers:return 400
        headers[k]=v
    if headers.get(b"host")!=expected_host:return 400
    if b"transfer-encoding" in headers or b"expect" in headers or b"upgrade" in headers or b"trailer" in headers or (b"connection" in headers and headers[b"connection"].lower()!=b"close") or b"keep-alive" in headers or b"te" in headers or b"http2-settings" in headers or b"via" in headers:return 400
    if headers.get(b"content-length",b"0")!=b"0":return 400
    if b"proxy-authorization" in headers:return 400
    auth=headers.get(b"authorization",b"")
    prefix=b"Bearer "
    candidate=auth[len(prefix):] if auth.startswith(prefix) else b""
    valid=bool(TOKEN.fullmatch(candidate))
    equal=hmac.compare_digest(candidate if valid else b"0"*64,service_token)
    if not(valid and equal):return 401
    if req[0]!=b"GET":return 405
    if req[1]!=b"/v1/room-snapshot":return 404
    return 200
