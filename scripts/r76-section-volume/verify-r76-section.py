#!/usr/bin/env python3
"""Independent old one-plane controls and corrected multi-plane section volumes."""
from fractions import Fraction as F
from pathlib import Path
import argparse,hashlib,json,re,struct

N=64
LEGACY="r76_legacy_single_plane_and_authored_volume_references"
DESIRED="r76_desired_multi_plane_volume_and_atomic_admission"
API="r76_world_clip_volume_api"
SENTINEL_RGBA=bytes((11,29,47,83));SENTINEL_DEPTH=struct.pack("<I",0x7fc01234)
RED=bytes((255,0,0,255));BLUE=bytes((0,0,255,255));MAGENTA=bytes((255,0,255,255));BLACK=bytes((0,0,0,255))
PALETTE=(RED,bytes((0,255,0,255)),bytes((0,255,255,255)),bytes((255,255,0,255)))
COUNTS={"full":1024,"right":512,"all":256,"any":768,"three":36,"empty":0}
LEGACY_CASES=tuple(f"legacy-{shape}-ref" for shape in COUNTS)+("legacy-single","legacy-selected-right-ref","legacy-selected-all-ref","legacy-selected-single","legacy-shifted-all-ref","legacy-shifted-single","legacy-varying-full","legacy-varying-single","legacy-duplicate")
DESIRED_CASES=("desired-empty-requests","desired-one","desired-all","desired-any","desired-three","desired-boundary","desired-reversed","desired-scaled","desired-coplanar","desired-idempotent","desired-six","desired-reject-all","desired-reject-any","desired-shifted","desired-selected","desired-varying-all","desired-varying-any","invalid-empty","invalid-seven","invalid-duplicate","invalid-index","invalid-zero","invalid-nan-normal","invalid-infinite-normal","invalid-nan-constant","invalid-infinite-constant","invalid-line","invalid-point","invalid-budget","invalid-valid-first")
DENIALS=DESIRED_CASES[17:]
LEGACY_SHAPES={**{f"legacy-{s}-ref":s for s in COUNTS},"legacy-single":"right","legacy-selected-right-ref":"right","legacy-selected-all-ref":"all","legacy-selected-single":"right","legacy-shifted-all-ref":"all","legacy-shifted-single":"right"}
DESIRED_REF={"desired-empty-requests":"legacy-full-ref","desired-one":"legacy-single","desired-all":"legacy-all-ref","desired-any":"legacy-any-ref","desired-three":"legacy-three-ref","desired-boundary":"legacy-three-ref","desired-reversed":"legacy-all-ref","desired-scaled":"legacy-all-ref","desired-coplanar":"legacy-all-ref","desired-idempotent":"legacy-all-ref","desired-six":"legacy-all-ref","desired-reject-all":"legacy-empty-ref","desired-reject-any":"legacy-empty-ref","desired-shifted":"legacy-shifted-all-ref","desired-selected":"legacy-selected-all-ref"}
def need(p,m):
 if not p:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":sha(b)}
def unique(pairs):
 d=dict(pairs);need(len(d)==len(pairs),"duplicate JSON key");return d
def load_json(b):return json.loads(b,object_pairs_hook=unique)
def fbits(x):return struct.pack("<f",x)
def mask(shape,x,y):
 return {"full":True,"right":x>=0,"all":x>=0 and y>=0,"any":x>=0 or y>=0,"three":x>=0 and y>=0 and x+y<=F(17,64),"empty":False}[shape]
def chart_literal(shape,shifted=False):
 rgba=bytearray();depth=bytearray();nred=0
 for y in range(N):
  for x in range(N):
   X=F(2*x+1-N,N)-(F(1,4) if shifted else 0);Y=F(N-2*y-1,N)
   if 4<=x<12 and 4<=y<12:c,d=MAGENTA,.25
   elif F(-1,2)<X<F(1,2) and F(-1,2)<Y<F(1,2) and mask(shape,X,Y):c,d=RED,.25;nred+=1
   else:c,d=BLUE,.75
   rgba.extend(c);depth.extend(fbits(d))
 need(nred==COUNTS[shape],"analytic pixel count")
 return bytes(rgba),bytes(depth)
def image(bank,name,w):return (bank[f"{name}-w{w}.rgba"],bank[f"{name}-w{w}.depth"])
def selected_exact(actual,want):
 c,d=actual;rc,rd=want;need(d==rd,"selected depth")
 differences=0
 for y in range(N):
  for x in range(N):
   i=(y*N+x)*4
   if not 12<=x<60 or not 12<=y<52:need(c[i:i+4]==rc[i:i+4],"selected exterior")
   elif c[i:i+4]!=rc[i:i+4]:differences+=1
 need(differences>0,"selected outline nonvacuous")
def varying_exact(actual,old,shape):
 c,d=actual;oc,od=old;kept=0
 for y in range(N):
  for x in range(N):
   i=(y*N+x)*4
   X=F(2*x+1-N,N);Y=F(N-2*y-1,N)
   if 16<=x<48 and 16<=y<48 and mask(shape,X,Y):
    u=F(3)*F(2*x+1-32,64)/(5-2*F(2*x+1-32,64))
    c_expected=PALETTE[int(4*u)]
    z=.5+(struct.unpack("<f",fbits(.9))[0]-.5)*float(F(2*x+1-32,64))
    need(c[i:i+4]==c_expected and abs(struct.unpack("<f",d[i:i+4])[0]-z)<=2e-7,"independent perspective U/depth")
    need(c[i:i+4]==oc[i:i+4] and d[i:i+4]==od[i:i+4],"retained represented varying bits")
    kept+=1
   else:need(c[i:i+4]==BLACK and d[i:i+4]==fbits(1.),"varying removed exact clear")
 need(kept==COUNTS[shape],"varying independent count")
def sentinel(actual):
 need(actual==(SENTINEL_RGBA*(N*N),SENTINEL_DEPTH*(N*N)),"entire typed rejection sentinel")
def markers(lane):
 out=[]
 cases=LEGACY_CASES if lane=="legacy" else DESIRED_CASES
 for worker in (1,4):
  for n in cases:
   out.append(f"R76_SECTION_{lane.upper()} case={n} workers={worker} attachments=exact")
   if n=="legacy-duplicate":out.append(f"R76_SECTION_LEGACY_DUPLICATE workers={worker} typed=DuplicateDraw atomic=exact")
   if n in DENIALS:out.append(f"R76_SECTION_DENIAL case={n} workers={worker} typed=exact atomic=exact")
 if lane=="legacy":out.append("R76_SECTION_LEGACY_TERMINAL images=30 raw_buffers=60")
 else:out.append("R76_SECTION_DESIRED_TERMINAL images=60 raw_buffers=120 denials=26")
 return out
def runtime(bank,log,exit,lane,legacy=None):
 cases=LEGACY_CASES if lane=="legacy" else DESIRED_CASES
 expected={f"{n}-w{w}.{s}" for w in (1,4) for n in cases for s in ("rgba","depth")}
 need(set(bank)==expected and all(len(b)==N*N*4 for b in bank.values()),"whole buffer inventory/extent")
 target=LEGACY if lane=="legacy" else DESIRED
 need(exit==0 and log.count(f"test {target} ... ")==1 and re.search(r"(?m)^running 1 test\s*$",log) and "panicked at" not in log and "error[E" not in log,"actual named test")
 need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1,"actual terminal summary")
 marks=[]
 for l in log.splitlines():
  if "R76_SECTION_" in l:
   m=re.fullmatch(r"(?:test "+re.escape(target)+r" \.\.\. )?(R76_SECTION_.+)",l);need(m is not None,"malformed marker")
   marks.append(m[1])
 need(marks==markers(lane),"exact marker chronology")
 if lane=="legacy":
  for w in (1,4):
   for n,shape in LEGACY_SHAPES.items():
    actual=image(bank,n,w);literal=chart_literal(shape,"shifted" in n)
    if "selected" in n:selected_exact(actual,literal)
    else:need(actual==literal,"literal chart "+n)
   need(image(bank,"legacy-single",w)==image(bank,"legacy-right-ref",w),"old single relation")
   need(image(bank,"legacy-selected-single",w)==image(bank,"legacy-selected-right-ref",w),"old selected reference")
   old=image(bank,"legacy-varying-full",w)
   varying_exact(old,old,"full");varying_exact(image(bank,"legacy-varying-single",w),old,"right")
   sentinel(image(bank,"legacy-duplicate",w))
 else:
  need(legacy is not None,"actual current old/reference bank")
  for w in (1,4):
   for n,r in DESIRED_REF.items():need(image(bank,n,w)==image(legacy,r,w),"direct actual independent reference "+n)
   old=image(legacy,"legacy-varying-full",w)
   varying_exact(image(bank,"desired-varying-all",w),old,"all")
   varying_exact(image(bank,"desired-varying-any",w),old,"any")
   for n in DENIALS:sentinel(image(bank,n,w))
 for n in cases:need(image(bank,n,1)==image(bank,n,4),"worker complete byte equality "+n)
 return {"test":target,"rc":exit,"markers":len(marks),"marker_sha256":sha("\n".join(marks).encode()),"raw_count":len(bank),"raw_bytes":sum(map(len,bank.values())),"raw":{n:row(b) for n,b in sorted(bank.items())}}
def compile_check(raw,stderr,rc,mode):
 need(rc==(101 if mode=="old" else 0),"actual compile result")
 rows=[load_json(l) for l in raw.splitlines()]
 need(rows and rows[-1]=={"reason":"build-finished","success":mode!="old"},"actual build terminal")
 errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
 diag=[]
 if mode=="old":
  coded=[m for m in errors if m.get("code") is not None];uncoded=[m for m in errors if m.get("code") is None]
  need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","sole missing method E0599")
  need(not uncoded or (len(uncoded)==1 and uncoded[0]["message"]=="aborting due to 1 previous error"),"unrelated compile error")
  m=coded[0];p=[s for s in m["spans"] if s["is_primary"]]
  need(len(p)==1 and p[0]["file_name"].replace("\\","/").endswith("tests/r76_world_clip_volume_api.rs") and p[0]["line_start"]==p[0]["line_end"]==6,"frozen API call")
  need("no method named `render_with_world_clip_volumes`" in m["message"] and "SoftwareFramebuffer" in m["message"],"exact missing method and owner")
  need(re.search(r'could not compile (`tria-render`|"tria-render") \(test (`r76_world_clip_volume_api`|"r76_world_clip_volume_api")\)',stderr.decode()) and not re.search(r"(?m)^error(?!: could not compile)",stderr.decode()),"terminal selected error not unrelated setup")
  diag=[{"code":"E0599","line":6,"method":"render_with_world_clip_volumes","message":m["message"]}]
 else:
  need(not errors and not re.search(rb"(?m)^error",stderr),"corrected API compile success")
 return {"rc":rc,"diagnostics":diag,"jsonl":row(raw),"stderr":row(stderr)}
def read_run(root,lane,legacy=None):
 d=root/lane;files=list((d/"raw").iterdir());need(all(p.is_file() and not p.is_symlink() for p in files),"regular raw")
 bank={p.name:p.read_bytes() for p in files}
 return bank,runtime(bank,(d/"run.log").read_text(),int((d/"run.exit").read_text()),lane,legacy)
def audit(root,mode,prior=None):
 profiles={};banks={}
 for p in ("debug","release"):
  d=root/p;old,res=read_run(d,"legacy");profiles[p]={"legacy":res,"api":compile_check((d/"api.jsonl").read_bytes(),(d/"api.stderr").read_bytes(),int((d/"api.exit").read_text()),mode)};banks[p]={"legacy":old}
  if mode=="corrected":
   want,res=read_run(d,"desired",old);profiles[p]["desired"]=res;banks[p]["desired"]=want
 need(banks["debug"]==banks["release"],"actual complete profile raw equality")
 out={"classification":"actual_old_single_plane_positive_and_missing_volume_api" if mode=="old" else "actual_corrected_section_volumes_and_atomic_admission","mode":mode,"profiles":profiles,"legacy_raw":120,"legacy_bytes":1966080,"profiles_whole_exact":True}
 if mode=="corrected":
  need(prior is not None,"exact admitted old receipt required");b=prior.read_bytes();old=load_json(b)
  need(old["classification"]=="actual_old_single_plane_positive_and_missing_volume_api" and old["legacy_raw"]==120 and old["legacy_bytes"]==1966080 and old["profiles_whole_exact"],"old admitted class")
  for p in ("debug","release"):
   need(old["profiles"][p]["api"]["rc"]==101 and old["profiles"][p]["api"]["diagnostics"][0]["method"]=="render_with_world_clip_volumes","old actual missing only capability")
   need(profiles[p]["legacy"]==old["profiles"][p]["legacy"],"entire old raw/marker receipt")
  out.update({"historical_old":row(b),"all_old_raw_retained":True,"desired_raw":240,"desired_bytes":3932160})
 return out
def selftest():
 # Pure old/corrected compile classifier and selected analytic masks.
 err={"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},"message":"no method named `render_with_world_clip_volumes` found for mutable reference `&mut SoftwareFramebuffer`","spans":[{"file_name":"crates/tria-render/tests/r76_world_clip_volume_api.rs","line_start":6,"line_end":6,"is_primary":True}]}}
 old=(json.dumps(err)+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
 stderr=b"error: could not compile `tria-render` (test `r76_world_clip_volume_api`) due to 1 previous error\n"
 compile_check(old,stderr,101,"old");compile_check(b'{"reason":"build-finished","success":true}\n',b"",0,"corrected")
 for shape in COUNTS:
  rgba,depth=chart_literal(shape);need(len(rgba)==len(depth)==N*N*4,"analytic full extent")
 need(len(markers("legacy"))==33 and len(markers("desired"))==87,"marker inventory")
 reject=0
 for args in ((old.replace(b"E0599",b"E0308"),stderr,101,"old"),(old.replace(b"render_with_world_clip_volumes",b"other"),stderr,101,"old"),(old,stderr+b"error: setup\n",101,"old"),(old,stderr,0,"old"),(old.replace(b'"line_start": 6',b'"line_start": 7'),stderr,101,"old"),(old,stderr,101,"corrected")):
  try:compile_check(*args)
  except (AssertionError,ValueError,KeyError):reject+=1
  else:raise AssertionError("malformed compile evidence accepted")
 need(reject==6,"six malformed compile controls")
 # Synthetic parser controls only, deliberately separate from any actual raw
 # archive. Selected outline fixture is just a nonzero interior pixel to test
 # guard inventory/equality; no claimed rendering or predicted outline kernel.
 legacy={};desired={}
 def put(bank,name,w,pair):
  for s,b in zip(("rgba","depth"),pair,strict=True):bank[f"{name}-w{w}.{s}"]=b
 def vary(shape):
  rgba=bytearray();depth=bytearray()
  for y in range(N):
   for x in range(N):
    X=F(2*x+1-N,N);Y=F(N-2*y-1,N)
    if 16<=x<48 and 16<=y<48 and mask(shape,X,Y):
     s=F(2*x+1-32,64);u=3*s/(5-2*s)
     rgba.extend(PALETTE[int(4*u)]);depth.extend(fbits(.5+(struct.unpack("<f",fbits(.9))[0]-.5)*float(s)))
    else:rgba.extend(BLACK);depth.extend(fbits(1.))
  return bytes(rgba),bytes(depth)
 for w in (1,4):
  for n,shape in LEGACY_SHAPES.items():
   c,d=chart_literal(shape,"shifted" in n)
   if "selected" in n:
    c=bytearray(c);i=(24*N+32)*4;c[i:i+4]=bytes((255,188,0,255));c=bytes(c)
   put(legacy,n,w,(c,d))
  put(legacy,"legacy-varying-full",w,vary("full"));put(legacy,"legacy-varying-single",w,vary("right"))
  put(legacy,"legacy-duplicate",w,(SENTINEL_RGBA*(N*N),SENTINEL_DEPTH*(N*N)))
  for n,r in DESIRED_REF.items():put(desired,n,w,image(legacy,r,w))
  put(desired,"desired-varying-all",w,vary("all"));put(desired,"desired-varying-any",w,vary("any"))
  for n in DENIALS:put(desired,n,w,image(legacy,"legacy-duplicate",w))
 def rtlog(lane):
  name=LEGACY if lane=="legacy" else DESIRED
  return "running 1 test\ntest "+name+" ... "+"\n".join(markers(lane))+"\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
 log1,log2=rtlog("legacy"),rtlog("desired")
 runtime(legacy,log1,0,"legacy");runtime(desired,log2,0,"desired",legacy)
 invalid=0
 def deny(*args):
  nonlocal invalid
  try:runtime(*args)
  except (AssertionError,ValueError,KeyError):invalid+=1
  else:raise AssertionError("malformed synthetic raw observation accepted")
 for lane,bank,log,prior in (("legacy",legacy,log1,None),("desired",desired,log2,legacy)):
  b=dict(bank);n=next(iter(b));b[n]=bytes([b[n][0]^1])+b[n][1:];deny(b,log,0,lane,prior)
  b=dict(bank);del b[n];deny(b,log,0,lane,prior)
  deny(bank,log.replace("attachments=exact","attachments=wrong",1),0,lane,prior)
  deny(bank,log,101,lane,prior)
 b=dict(desired);n="invalid-seven-w4.depth";b[n]=bytes([0])+b[n][1:];deny(b,log2,0,"desired",legacy)
 b=dict(legacy);n="legacy-varying-single-w1.depth";i=(24*N+40)*4;b[n]=b[n][:i]+bytes([b[n][i]^1])+b[n][i+1:];deny(b,log1,0,"legacy")
 need(invalid==10,"ten invalid synthetic raw observations")
 print("Parser-only: six analytic chart masks, 33/87 marker inventories, two synthetic raw banks, six invalid compile and ten invalid raw observations rejected. No native runtime claim.")
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--mode",choices=("old","corrected"));p.add_argument("--root",type=Path);p.add_argument("--prior",type=Path);p.add_argument("--out",type=Path);a=p.parse_args()
 if a.self_test:selftest()
 else:
  need(a.mode and a.root and a.out,"proof args");r=audit(a.root,a.mode,a.prior);a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(r["classification"])
