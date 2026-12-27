import json, re, datetime as dt
UTC=dt.timezone.utc
ID=re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
TTL=30
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError("duplicate")
        out[k]=v
    return out
def native_result(raw):
    if not isinstance(raw,bytes) or len(raw)>1024: raise ValueError("size")
    obj=json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant")))
    if not isinstance(obj,dict): raise ValueError("schema")
    bright=obj.get("brightness_usable")
    keys={"reported_power_class","brightness_usable","mode"} | ({"brightness_bp"} if bright is True else set())
    if set(obj)!=keys: raise ValueError("schema")
    n=obj["reported_power_class"]
    if type(n) is not int or n not in (0,1,2) or type(obj["brightness_usable"]) is not bool or obj["mode"]!="read_only": raise ValueError("type")
    if bright is True and (n==0 or type(obj["brightness_bp"]) is not int or not 0<=obj["brightness_bp"]<=10000): raise ValueError("brightness")
    return n
def stamp(x):
    return x.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
def snapshot(*,site,room,cap_id,snapshot_id,raw,begin,end,now,authenticated,exit_ok):
    # Caller must independently authorize request; no auth or network implementation here.
    if authenticated is not True: raise PermissionError()
    if any(type(x) is not str or not ID.fullmatch(x) for x in (site,room,cap_id,snapshot_id)): raise ValueError("scope")
    if any(x.tzinfo is None or x.utcoffset() is None for x in (begin,end,now)) or not begin<=end<=now: raise ValueError("time")
    # Conservative whole-second timestamps; strictly before TTL, including rounding.
    elapsed=(now-begin.replace(microsecond=0)).total_seconds()
    reason="native_unavailable"
    power=0
    if exit_ok is True and (end-begin).total_seconds()<=5 and elapsed<TTL:
        try: power=native_result(raw)
        except (ValueError,TypeError,UnicodeError,RecursionError): reason="native_invalid"
    elif elapsed>=TTL: reason="expired"
    cap={"id":cap_id,"capability":"light","availability":"missing","value_type":"boolean","unit":"1","reason":reason}
    if power in (1,2):
        cap.update(availability="measured",reason=None,value=power==2)
    return {"api_version":"cave-client-contract-v1","snapshot_id":snapshot_id,"site_id":site,"mode":"room","room_id":room,"observed_at":stamp(begin),"captured_at":stamp(end),"ttl_seconds":TTL,"source":"live","cache_state":"fresh","read_only":True,"write_policy":"deny_all","authorization":{"server_asserted":True},"capabilities":[cap]}
