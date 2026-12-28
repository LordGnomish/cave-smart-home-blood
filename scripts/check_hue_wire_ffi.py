import json,subprocess,sys
probe,policy=sys.argv[1:]
r=subprocess.run([probe],capture_output=True,text=True,timeout=10)
if r.returncode or len(r.stdout.splitlines())!=8:raise SystemExit(f"FFI probe failed: {r.returncode} {r.stdout!r} {r.stderr!r}")
packed=[int(x) for x in r.stdout.splitlines()]
expected=[1876791,63,15,2560051,23,0,0,0]
if packed!=expected:raise SystemExit(f"ABI mismatch: {packed!r}")
for i,x in enumerate(packed):
    valid=x&1
    conn=(x>>1)&1
    onp=(x>>2)&1
    on=(x>>3)&1
    dim=(x>>4)&1
    bp=(x>>5)&1
    level=x>>8
    for synthetic in (False,True):
        trust=int(synthetic and bool(valid))
        args=[trust,conn,trust,trust,onp,on,dim,bp,level]
        q=subprocess.run([policy,"hue",*map(str,args)],capture_output=True,text=True,timeout=5)
        power=(2 if on else 1) if trust and conn and onp else 0
        bright=bool(power and dim and bp and level<=10000)
        want={"reported_power_class":power,"brightness_usable":bright,"mode":"shadow_only"}
        if q.returncode or json.loads(q.stdout)!=want:raise SystemExit(f"gate mismatch {i} {synthetic}: {q.returncode} {q.stdout!r}")
    print(f"PASS raw FFI, synthetic and untrusted native gate {i}")
print("8 Blood native FFI fixture values, 16 actual native gate processes passed; no physical access")
