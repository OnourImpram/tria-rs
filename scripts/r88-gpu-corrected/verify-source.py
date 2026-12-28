#!/usr/bin/env python3
"""Pin normalized product and exact admitted V2 test lineage before/after actual corrected scope."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
V1="aa6745582393a57601a5a215efc0b27f58df373a"
V1T="81a3644cbd13ceb0e0b00961fcdef7059f8646f3"
C="8973931060e66f2ab0b95d0a00552d02863a542f"
T="8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396"
N="e2c06144ba5352bed430f815bce0973006345aa9"
NT="36abc6cbb59cd410586a1f6a809098649fa220cb"
P="443f782bd8916db18040f0a954d09109964c7ca3"
PT="bb9eb109124b4a6fb9ab6a4dd3a0c11419b1b5bb"
M="e5ab42d05b891e39f356ba754d6b190f7b034cad"
MT="692c4c20b5714f2a889e74ec76c55338cfce6603"
D=Path("scripts/r88-gpu-corrected")
def need(x,m):
    if not x:raise AssertionError(m)
def row(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def git(*a):return subprocess.check_output(["git",*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def header(rev):
    return git("cat-file","-p",rev).split(b"\n\n",1)[0].decode().splitlines()
need(len(sys.argv)==2,"only output path")
head=git("rev-parse","HEAD").decode().strip()
need(os.environ.get("GITHUB_SHA")==head,"actual exact helper checkout")
h=header(head);need([s[7:]for s in h if s.startswith("parent ")]==[N],"helper sole normalized product")
n=header(N);need(n[0]=="tree "+NT and [x[7:]for x in n if x.startswith("parent ")]==[P],"exact normalized product/preformat parent")
p=header(P);need(p[0]=="tree "+PT and [x[7:]for x in p if x.startswith("parent ")]==[C],"exact preformat and canonical V2 parent")
c=header(C);need(c[0]=="tree "+T and [s[7:]for s in c if s.startswith("parent ")]==[V1],"canonical V2 exact V1 parent")
v1=header(V1);need(v1[0]=="tree "+V1T and [s[7:]for s in v1 if s.startswith("parent ")]==[M],"exact canonical V1 and accepted parent")
need(set(git("diff-tree","--no-commit-id","--name-only","-r",V1,C).decode().splitlines())=={"crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs","scripts/r88-gpu-depth-resolve/verify.py"},"only two measured calibration fixture paths")
need(header(M)[0]=="tree "+MT,"accepted main exact tree")
need(not git("status","--porcelain","--untracked-files=no"),"tracked clean before/after")
b=(D/"source-pins.json").read_bytes();need(row(b)==dict(bytes=193545,sha256="00ec22f6ea4f0ccde4a1f97fba68938837e14ed053de0c4a98f0301a6df0626d"),"frozen owner source map")
pins=json.loads(b);need(len(pins)==941 and sum(v["bytes"]for v in pins.values())==12965124,"exact owner source count and bytes")
required=["Cargo.toml","Cargo.lock","rust-toolchain.toml","rustfmt.toml",".gitattributes","scripts/r88-gpu-depth-resolve/verify.py","scripts/r86-gpu-depth-capture/verify-depth.py"]
entries=git("ls-tree","-r","-z",N,"crates").split(b"\0")[:-1]
for n in required:entries+=git("ls-tree","-r","-z",N,n).split(b"\0")[:-1]
observed={}
for line in entries:
    t,n=line.split(b"\t",1);mode,kind,blob=t.decode().split();n=n.decode()
    need(kind=="blob" and n not in observed and mode in ("100644","100755"),"exact ordinary source mode")
    p=Path(n);need(p.is_file() and not p.is_symlink(),"direct regular source "+n)
    data=p.read_bytes();need(data==git("show",N+":"+n)==git("show",head+":"+n),"normalized and actual helper source literal "+n)
    observed[n]={**row(data),"blob":blob,"mode":mode}
need(pins==observed,"every direct exact Git/catalog and disk source")
need(row((D/"prior-r86-receipt.json").read_bytes())==dict(bytes=33413,sha256="6c61f34c862ab5071b836dd99cc77360345dccc8b55ebd5b1c0aedf50a2c912c"),"exact prior actual receipt")
need(row((D/"prior-r86-origin.json").read_bytes())==dict(bytes=1765,sha256="88bf5e7d7d17abf8071b28fc4bbb33a22ca56ec13b9ee4fb675a30dd9e075e19"),"exact prior original receipt origin")
need(row((D/"prior-r88-old-receipt.json").read_bytes())==dict(bytes=17684,sha256="8a4740488310a8dbc86122e3cc5e4bb5ec2e7af6cc8fbc59b65f724b59685cc5"),"exact genuine old V2 actual primary receipt")
need(row((D/"prior-r88-old-origin.json").read_bytes())==dict(bytes=2111,sha256="ad2871d636b6de98f27559a1a4619bb271815de074a0d0052df1ddbe6316b320"),"exact old V2 actual original origin")
out=dict(schema="tria-r88-corrected-gpu-source-v1",helper=head,helperTree=h[0].removeprefix("tree "),normalized=N,normalizedTree=NT,preformat=P,preformatTree=PT,canonical=C,canonicalTree=T,canonicalV1=V1,canonicalV1Tree=V1T,main=M,mainTree=MT,sourceMap=row(b),paths=len(observed),sourceBytes=sum(v["bytes"]for v in observed.values()),allLiteral=True,trackedClean=True)
Path(sys.argv[1]).write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print("R88 exact normalized native source closure PASS",out["paths"],out["sourceBytes"])
