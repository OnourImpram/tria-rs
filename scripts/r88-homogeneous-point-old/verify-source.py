#!/usr/bin/env python3
import hashlib,json,pathlib,subprocess
from pathlib import Path
BASE="e5ab42d05b891e39f356ba754d6b190f7b034cad"
BASE_TREE="692c4c20b5714f2a889e74ec76c55338cfce6603"
CANONICAL="aa6745582393a57601a5a215efc0b27f58df373a"
TREE="81a3644cbd13ceb0e0b00961fcdef7059f8646f3"
FOCUS=["Cargo.toml","Cargo.lock","rust-toolchain.toml","crates/tria-math","crates/tria-geometry","crates/tria/Cargo.toml","crates/tria/src/lib.rs"]
FIXTURE="crates/tria/tests/r88_homogeneous_point.rs"
def git(*a):return subprocess.check_output(["git",*a])
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def commit(c,t,parent=None):
 b=git("cat-file","commit",c)
 assert hashlib.sha1(b"commit "+str(len(b)).encode()+b"\0"+b).hexdigest()==c
 h=b.split(b"\n\n",1)[0].splitlines()
 assert h[0]==b"tree "+t.encode()
 if parent: assert [x for x in h if x.startswith(b"parent ")]==[b"parent "+parent.encode()]
commit(BASE,BASE_TREE)
commit(CANONICAL,TREE,BASE)
head=git("rev-parse","HEAD").decode().strip()
assert subprocess.run(["git","merge-base","--is-ancestor",CANONICAL,head]).returncode==0
assert not git("status","--porcelain","--untracked-files=no")
rows=git("ls-tree","-r","-z",BASE,"--",*FOCUS)
assert info(rows)==dict(bytes=9036,sha256="3bbeb88eca8d6bf4b589414d1a3e20b873dffc8e80f262b1111275811bac731d")
assert rows==git("ls-tree","-r","-z",CANONICAL,"--",*FOCUS)==git("ls-tree","-r","-z",head,"--",*FOCUS)
assert len(rows.rstrip(b"\0").split(b"\0"))==92
tracked={}
for line in rows.rstrip(b"\0").split(b"\0"):
 hdr,n=line.split(b"\t",1);mode,kind,blob=hdr.split();p=n.decode()
 assert kind==b"blob" and mode in [b"100644",b"100755"]
 b=Path(p).read_bytes()
 assert not Path(p).is_symlink()
 assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==blob.decode()
 tracked[p]=info(b)
b=Path(FIXTURE).read_bytes()
assert not Path(FIXTURE).is_symlink() and b==git("show",CANONICAL+":"+FIXTURE)==git("show",head+":"+FIXTURE)
assert info(b)==dict(bytes=12453,sha256="36e161a935131fd15b4f3ef050639b375a9573fec72109620a0952b09f3dc550")
print(json.dumps(dict(classification="old_canonical_owner_exact_source",base=BASE,baseTree=BASE_TREE,canonical=CANONICAL,canonicalTree=TREE,helper=head,focusedClosure=info(rows),focusedFiles=tracked,fixture={FIXTURE:info(b)},fixtureIsOnlyOwnerAddition=True),sort_keys=True,indent=2))
