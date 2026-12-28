#!/usr/bin/env python3
"""Exact normalized corrected source. Bind only to actual formatter/output and root helper."""
import hashlib,json,os,subprocess
from pathlib import Path
BASE="e5ab42d05b891e39f356ba754d6b190f7b034cad"
BT="692c4c20b5714f2a889e74ec76c55338cfce6603"
CANON="aa6745582393a57601a5a215efc0b27f58df373a"
CT="81a3644cbd13ceb0e0b00961fcdef7059f8646f3"
OLD="246c56639c9040018415219f203e41f2070e6739"
OT="ce868c86fcd32ed695943a3c137b6db44cd3f564"
CC="8973931060e66f2ab0b95d0a00552d02863a542f"
CCT="8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396"
PRE="443f782bd8916db18040f0a954d09109964c7ca3"
PT="bb9eb109124b4a6fb9ab6a4dd3a0c11419b1b5bb"
NORM="e2c06144ba5352bed430f815bce0973006345aa9"
NT="36abc6cbb59cd410586a1f6a809098649fa220cb"
FOCUS=["Cargo.toml","Cargo.lock","rust-toolchain.toml","crates/tria-math","crates/tria-geometry","crates/tria/Cargo.toml","crates/tria/src/lib.rs"]
FIXTURE="crates/tria/tests/r88_homogeneous_point.rs"
MAT="crates/tria-math/src/mat4.rs"
def git(*a):return subprocess.check_output(["git",*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def commit(c,t,parent=None):
 b=git("cat-file","commit",c)
 assert hashlib.sha1(b"commit "+str(len(b)).encode()+b"\0"+b).hexdigest()==c
 h=b.split(b"\n\n",1)[0].splitlines()
 assert h[0]==b"tree "+t.encode()
 if parent:assert [x for x in h if x.startswith(b"parent ")]==[b"parent "+parent.encode()]
for c,t,p in [(BASE,BT,None),(CANON,CT,BASE),(OLD,OT,CANON),(CC,CCT,CANON),(PRE,PT,CC),(NORM,NT,PRE)]:commit(c,t,p)
assert git("ls-tree","-r","-z",CANON,"--",*FOCUS)==git("ls-tree","-r","-z",CC,"--",*FOCUS)
assert git("show",CANON+":"+FIXTURE)==git("show",CC+":"+FIXTURE)==git("show",PRE+":"+FIXTURE)
head=git("rev-parse","HEAD").decode().strip()
ht=git("rev-parse","HEAD^{tree}").decode().strip()
assert head==os.environ.get("GITHUB_SHA")
commit(head,ht,NORM)
assert not git("status","--porcelain","--untracked-files=no")
closure=git("ls-tree","-r","-z",NORM,"--",*FOCUS)
assert info(closure)==dict(bytes=int("9036"),sha256="4b2a6bd0994e6a6a7b6e6e6c67f4a399e664cde19932c292d1fafc83ca9df35c")
assert closure==git("ls-tree","-r","-z",head,"--",*FOCUS)
records=closure.rstrip(b"\0").split(b"\0");assert len(records)==int("92")
files={}
for line in records:
 hdr,n=line.split(b"\t",1);mode,kind,blob=hdr.split();p=n.decode()
 assert kind==b"blob" and mode in [b"100644",b"100755"]
 b=Path(p).read_bytes();assert not Path(p).is_symlink()and hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==blob.decode()
 files[p]=info(b)
assert info(git("show",CANON+":"+FIXTURE))==dict(bytes=12453,sha256="36e161a935131fd15b4f3ef050639b375a9573fec72109620a0952b09f3dc550")
assert info(git("show",PRE+":"+MAT))==dict(bytes=19097,sha256="fd4f31e43da7c8a6b772ea9debd10127c4f9aefb531fd28f27232ebd8c8451f5")
for n,size,sha in [(FIXTURE,int("12285"),"8ec6eed57bbf6a9a6e4e6b61306ea7ebd8ccc59ca789601b35a97315f6633231"),(MAT,int("19097"),"fd4f31e43da7c8a6b772ea9debd10127c4f9aefb531fd28f27232ebd8c8451f5")]:
 b=Path(n).read_bytes();assert b==git("show",NORM+":"+n)==git("show",head+":"+n)and info(b)==dict(bytes=size,sha256=sha)
for n,sha in [("crates/tria-geometry/src/aabb.rs","9d2f4a615f0237c1b33664c342ad305f71606f53711fbcbc409a2e6561cc93f2"),("crates/tria-math/tests/numerics.rs","ebfd3fa7d1ec538785b61eddd599d38a85c25f2172854d211bec1a880a26ec7f")]:
 assert hashlib.sha256(Path(n).read_bytes()).hexdigest()==sha
print(json.dumps(dict(classification="corrected_normalized_owner_exact_source",base=BASE,canonical=CANON,canonicalTree=CT,oldHelper=OLD,oldHelperTree=OT,correctedCanonical=CC,correctedCanonicalTree=CCT,preformat=PRE,preformatTree=PT,normalized=NORM,normalizedTree=NT,helper=head,helperTree=ht,focusedClosure=info(closure),focusedFiles=files,fixture=info(Path(FIXTURE).read_bytes()),mat4=info(Path(MAT).read_bytes()),formatter={"run":"52374930912","artifact":"18083916416","originalSha256":"8ffaa962eeb8c821480aa3ff415383ec9c3f72ca79c8743cf6805ca06dfd9983","receiptSha256":"8c517f18448ad1e6f39c02637ff15e47ab3f917ea3ad78ef15ac55018be9165d"}),sort_keys=True,indent=2))
