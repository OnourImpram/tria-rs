#!/usr/bin/env python3
"""Pin all exact native crate bytes and selected immutable proof inputs, before/after."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
C="aa6745582393a57601a5a215efc0b27f58df373a"
T="81a3644cbd13ceb0e0b00961fcdef7059f8646f3"
M="e5ab42d05b891e39f356ba754d6b190f7b034cad"
MT="692c4c20b5714f2a889e74ec76c55338cfce6603"
D=Path("scripts/r88-gpu-old")
def need(x,m):
    if not x:raise AssertionError(m)
def row(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def git(*a):return subprocess.check_output(["git",*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def header(rev):
    return git("cat-file","-p",rev).split(b"\n\n",1)[0].decode().splitlines()
need(len(sys.argv)==2,"only output path")
head=git("rev-parse","HEAD").decode().strip()
need(os.environ.get("GITHUB_SHA")==head,"actual exact helper checkout")
h=header(head);need([s[7:]for s in h if s.startswith("parent ")]==[C],"helper sole canonical")
c=header(C);need(c[0]=="tree "+T and [s[7:]for s in c if s.startswith("parent ")]==[M],"canonical exact base")
need(header(M)[0]=="tree "+MT,"accepted main exact tree")
need(not git("status","--porcelain","--untracked-files=no"),"tracked clean before/after")
b=(D/"source-pins.json").read_bytes();need(row(b)==dict(bytes=193337,sha256="4918b6d07075531b0f71c975bbd14f2bca09914f5d6d52978fadbe1577df9c1c"),"frozen owner source map")
pins=json.loads(b);need(len(pins)==940 and sum(v["bytes"]for v in pins.values())==12897390,"exact owner source count and bytes")
required=["Cargo.toml","Cargo.lock","rust-toolchain.toml","rustfmt.toml",".gitattributes","scripts/r88-gpu-depth-resolve/verify.py","scripts/r86-gpu-depth-capture/verify-depth.py"]
entries=git("ls-tree","-r","-z",C,"crates").split(b"\0")[:-1]
for n in required:entries+=git("ls-tree","-r","-z",C,n).split(b"\0")[:-1]
observed={}
for line in entries:
    t,n=line.split(b"\t",1);mode,kind,blob=t.decode().split();n=n.decode()
    need(kind=="blob" and n not in observed and mode in ("100644","100755"),"exact ordinary source mode")
    p=Path(n);need(p.is_file() and not p.is_symlink(),"direct regular source "+n)
    data=p.read_bytes();need(data==git("show",C+":"+n)==git("show",head+":"+n),"canonical and actual helper source literal "+n)
    observed[n]={**row(data),"blob":blob,"mode":mode}
need(pins==observed,"every direct exact Git/catalog and disk source")
need(row((D/"prior-r86-receipt.json").read_bytes())==dict(bytes=33413,sha256="6c61f34c862ab5071b836dd99cc77360345dccc8b55ebd5b1c0aedf50a2c912c"),"exact prior actual receipt")
need(row((D/"prior-r86-origin.json").read_bytes())==dict(bytes=1765,sha256="88bf5e7d7d17abf8071b28fc4bbb33a22ca56ec13b9ee4fb675a30dd9e075e19"),"exact prior original receipt origin")
out=dict(schema="tria-r88-old-gpu-source-v1",helper=head,helperTree=h[0].removeprefix("tree "),canonical=C,canonicalTree=T,main=M,mainTree=MT,sourceMap=row(b),paths=len(observed),sourceBytes=sum(v["bytes"]for v in observed.values()),allLiteral=True,trackedClean=True)
Path(sys.argv[1]).write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print("R88 exact native source closure PASS",out["paths"],out["sourceBytes"])
