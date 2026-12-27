#!/usr/bin/env python3
"""Sequential native Blood <-> Python C SQLite handoff. Fresh private temp dirs only."""
import os,pathlib,sqlite3,subprocess,sys,tempfile
BINARY=str(pathlib.Path(sys.argv[1]).resolve())
MARKER="CAVE_SQLITE_INTEROP_V1:\n"
OLD=([(1,1,1,"old")],[(1,80),(2,90)],[])
NEW=([(1,2,2,"new")],[(1,81),(2,91)],[("A",2)])
count=0
def clean(d):
    assert not any((d/("fixture.sqlite"+x)).exists() or (d/("fixture.sqlite"+x)).is_symlink() for x in ("-wal","-shm","-journal"))
def connect(d,create=False):
    p=d/"fixture.sqlite"
    assert not p.is_symlink() and (not p.exists() if create else p.is_file())
    c=sqlite3.connect(p.as_uri()+("?mode=rwc" if create else "?mode=rw"),uri=True,isolation_level=None,timeout=0)
    if create:
        assert c.execute("PRAGMA journal_mode=WAL").fetchone()[0]=="wal"
    else:
        assert c.execute("PRAGMA journal_mode").fetchone()[0]=="wal"
    c.execute("PRAGMA synchronous=FULL")
    c.execute("PRAGMA foreign_keys=ON")
    assert c.execute("PRAGMA synchronous").fetchone()==(2,)
    assert c.execute("PRAGMA foreign_keys").fetchone()==(1,)
    return c
def state(c):
    assert c.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
    assert c.execute("PRAGMA foreign_key_check").fetchall()==[]
    return tuple(c.execute(sql).fetchall() for sql in ("SELECT id,rev,fence,digest FROM checkpoint ORDER BY id","SELECT ch,seq FROM cursors ORDER BY ch","SELECT attempt,rev FROM receipts ORDER BY attempt"))
def close(c,d):
    status=c.execute("PRAGMA wal_checkpoint(FULL)").fetchone()
    assert status[0]==0 and status[1]==status[2],status
    c.close()
    clean(d)
def create_c(d):
    c=connect(d,True)
    c.executescript("BEGIN IMMEDIATE;CREATE TABLE checkpoint(id INTEGER PRIMARY KEY, rev INTEGER NOT NULL, fence INTEGER NOT NULL,digest TEXT NOT NULL);INSERT INTO checkpoint VALUES(1,1,1,'old');CREATE TABLE cursors(ch INTEGER PRIMARY KEY,seq INTEGER NOT NULL);INSERT INTO cursors VALUES(1,80),(2,90);CREATE TABLE receipts(attempt TEXT PRIMARY KEY,rev INTEGER NOT NULL);COMMIT;")
    assert state(c)==OLD
    close(c,d)
def read_c(d,want):
    c=connect(d)
    assert state(c)==want,(state(c),want)
    close(c,d)
def cas_c(d):
    c=connect(d)
    c.execute("BEGIN IMMEDIATE")
    assert state(c)==OLD
    assert c.execute("UPDATE checkpoint SET rev=2,fence=2,digest='new' WHERE id=1 AND rev=1 AND fence=1 AND digest='old'").rowcount==1
    assert c.execute("UPDATE cursors SET seq=81 WHERE ch=1 AND seq=80").rowcount==1
    assert c.execute("UPDATE cursors SET seq=91 WHERE ch=2 AND seq=90").rowcount==1
    assert c.execute("INSERT INTO receipts VALUES('A',2)").rowcount==1
    c.execute("COMMIT")
    assert state(c)==NEW
    close(c,d)
def invoke(d,args,success):
    global count
    p=subprocess.run([BINARY]+args,cwd=d,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=10)
    if success:
        assert p.returncode==0 and p.stdout=="SUCCESS\n",(args,p.returncode,p.stdout,p.stderr)
        clean(d)
    else:
        assert p.returncode!=0 and p.stdout=="",(args,p.returncode,p.stdout,p.stderr)
    count+=1
def marker(d,value=MARKER):
    p=d/"fixture.marker"
    p.write_text(value)
    p.chmod(0o600)
old_umask=os.umask(0o077)
try:
    with tempfile.TemporaryDirectory(prefix="cave-blood-interop-") as x:
        d=pathlib.Path(x);marker(d);invoke(d,["CREATE"],True);read_c(d,OLD);cas_c(d);invoke(d,["CHECK"],True);read_c(d,NEW)
        invoke(d,["CREATE"],False);read_c(d,NEW);invoke(d,["CAS"],False);read_c(d,NEW)
    with tempfile.TemporaryDirectory(prefix="cave-blood-interop-") as x:
        d=pathlib.Path(x);marker(d);create_c(d);invoke(d,["CHECK"],False);read_c(d,OLD);invoke(d,["CAS"],True);read_c(d,NEW);invoke(d,["CHECK"],True)
    with tempfile.TemporaryDirectory(prefix="cave-blood-interop-") as x:
        d=pathlib.Path(x);invoke(d,["CREATE"],False);assert not (d/"fixture.sqlite").exists()
        marker(d,"wrong\n");invoke(d,["CREATE"],False);assert not (d/"fixture.sqlite").exists()
        marker(d);invoke(d,["CREATE","extra"],False);assert not (d/"fixture.sqlite").exists()
        invoke(d,["CAS"],False);assert not (d/"fixture.sqlite").exists()
        invoke(d,["bad"],False);assert not (d/"fixture.sqlite").exists()
    with tempfile.TemporaryDirectory(prefix="cave-blood-interop-") as x:
        d=pathlib.Path(x);(d/"real.marker").write_text(MARKER);(d/"fixture.marker").symlink_to("real.marker");invoke(d,["CREATE"],False);assert not (d/"fixture.sqlite").exists()
    with tempfile.TemporaryDirectory(prefix="cave-blood-interop-") as x:
        d=pathlib.Path(x);marker(d);(d/"other").write_bytes(b"synthetic invalid");(d/"other").chmod(0o600);(d/"fixture.sqlite").symlink_to("other");invoke(d,["CAS"],False);assert (d/"other").read_bytes()==b"synthetic invalid"
    with tempfile.TemporaryDirectory(prefix="cave-blood-interop-") as x:
        d=pathlib.Path(x);marker(d);create_c(d);c=connect(d);c.execute("UPDATE cursors SET seq=79 WHERE ch=1");close(c,d)
        invoke(d,["CAS"],False);read_c(d,([(1,1,1,"old")],[(1,79),(2,90)],[]))
finally:
    os.umask(old_umask)
print(f"Blood/C SQLite sequential clean-close interoperability: {count} actual native process cases PASS, C SQLite {sqlite3.sqlite_version}")
