#!/usr/bin/env python3
"""Fail-closed old actual native scope: genuine runtime red, healthy and exact raw joins."""
import ast, hashlib, json, os, re, struct, sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
EXPECTED=json.loads((HERE/"expected.json").read_bytes())
SOURCE=json.loads((HERE/"source-pins.json").read_bytes())
PRIOR=json.loads((HERE/"prior-r89-retained.json").read_bytes())
OFFICIAL=json.loads((HERE/"official-source-pins.json").read_bytes())
PROFILES=("debug","release")
GROUPS=("r89-quaternion","r88-homogeneous","numerics","quat")
CAPTURES=["versions","source","oracle","fetch"]+[p+"-"+g for p in PROFILES for g in ("compile","bounding-sphere",*GROUPS)]+["verify"]
ARTIFACT_NAMES={n+s for n in CAPTURES for s in (".log",".exit",".tee.exit")}|{"official-source.json","official.stdout","official.stderr","official.exit","runner.exit","SHA256SUMS"}
assert len(CAPTURES)==17 and len(ARTIFACT_NAMES)==57
KINDS={"CONSTRUCT":"construct","CONTAINS":"contains","OVERLAP":"overlap","NEW":"new"}
BY={k:{r["name"]:r for r in EXPECTED[v]}for k,v in KINDS.items()}
RED={"r90_"+r["name"]:r for k in ("construct","contains","overlap")for r in EXPECTED[k]if r["old"]!=r["required"]}
NAMES=EXPECTED["tests"]
assert len(RED)==18 and len(NAMES)==23 and len(set(NAMES))==23
assert set(RED)<=set(NAMES) and sum(map(len,BY.values()))==57
SUMMARY=re.compile(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [^\r\n]+$",re.M)
TEST_LINE=re.compile(r"^test ([^\s]+) \.\.\. (ok|FAILED|ignored(?:, [^\r\n]+)?)$",re.M)
BOOTSTRAP_ERROR=re.compile(r"^error\[E\d+\]:|^error: could not compile|^error: failed to (?:download|resolve|select)|^error: no matching package",re.M)
ARR=r"\[[0-9, ]+\]";OPT=rf"(?:None|Some\({ARR}\))"
R89=re.compile(rf"^R89_QUATERNION ([a-z0-9_]+) quaternion=({ARR}) vector=({ARR}) normalized=({OPT}) twice_cross=({OPT}) legacy_raw=({OPT}) old=({OPT}) actual=({OPT})$",re.M)
R88=re.compile(rf"^R88_HOMOGENEOUS ([a-z0-9_]+) matrix=({ARR}) point=({ARR}) raw=({ARR}) hit=({OPT}) bound=(None|Some\(\[{ARR}, {ARR}\]\)) affine=(true|false)$",re.M)
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def strict(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            assert k not in d,k
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def exact_exit(p,rc):
    assert p.read_bytes()==f"{rc}\n".encode(),p.name
def log(root,n,rc):
    exact_exit(root/(n+".exit"),rc);exact_exit(root/(n+".tee.exit"),0)
    raw=(root/(n+".log")).read_bytes();t=raw.decode("utf-8").replace("\r\n","\n")
    assert not BOOTSTRAP_ERROR.search(t),(n,"compile/bootstrap")
    return t,info(raw)
def words(v,n):
    assert isinstance(v,list)and len(v)==n and all(type(x)is int and 0<=x<=0xffffffff for x in v)
    return v
def canon_nan_word(x):
    return 0x7fc00000 if x&0x7f800000==0x7f800000 and x&0x7fffff else x
def diagnostic(v):
    if isinstance(v,list):return [diagnostic(x)for x in v]
    return canon_nan_word(v)
def result(t):
    ok=re.fullmatch(r"Ok\((\[[0-9, ]+\])\)",t)
    if ok:return words(ast.literal_eval(ok[1]),4)
    err=re.fullmatch(r'Err\((NonFiniteInput|InvalidRange) \{ context: "(BoundingSphere::(?:from_points|new))" \}\)',t)
    if err:return dict(error=err[1],context=err[2])
    n=re.fullmatch(r"Err\(InsufficientPoints \{ min: (\d+), got: (\d+) \}\)",t)
    if n:return dict(error="InsufficientPoints",min=int(n[1]),got=int(n[2]))
    raise AssertionError(("unexpected Result diagnostic",t))
def fields(line,keys):
    parts=re.split(r" ("+"|".join(map(re.escape,keys))+r")=",line)
    assert parts[1::2]==list(keys) and len(parts)==1+2*len(keys),line
    return parts[0],dict(zip(keys,parts[2::2],strict=True))
def raw_row(line):
    kind,name=line.split(" ",2)[0].removeprefix("R90_BOUNDING_"),line.split(" ",2)[1]
    e=BY[kind][name]
    keys={"CONSTRUCT":("points","legacy","actual"),"CONTAINS":("sphere","point","legacy_raw","legacy","actual"),
          "OVERLAP":("left","right","legacy_raw","legacy","actual"),"NEW":("input","actual")}[kind]
    prefix,x=fields(line,keys);assert prefix=="R90_BOUNDING_"+kind+" "+name
    out=dict(kind=kind,name=name)
    if kind=="CONSTRUCT":
        p=ast.literal_eval(x["points"]);assert isinstance(p,list)
        out.update(points=[words(a,3)for a in p],legacy=result(x["legacy"]),actual=result(x["actual"]))
        assert out["points"]==e["points"] and out["legacy"]==out["actual"]==e["old"],name
    elif kind=="NEW":
        out.update(input=words(ast.literal_eval(x["input"]),4),actual=result(x["actual"]))
        assert out["input"]==e["input"]and out["actual"]==e["required"],name
    elif kind=="CONTAINS":
        out.update(sphere=words(ast.literal_eval(x["sphere"]),4),point=words(ast.literal_eval(x["point"]),3),
                   legacyRaw=words(ast.literal_eval(x["legacy_raw"]),2),legacy=strict(x["legacy"]),actual=strict(x["actual"]))
        assert all(type(out[k])is bool for k in ("legacy","actual"))
        assert out["sphere"]==e["sphere"] and out["point"]==e["point"]and out["legacy"]==out["actual"]==e["old"] and diagnostic(out["legacyRaw"])==e["legacyRaw"],name
    else:
        v=ast.literal_eval(x["legacy_raw"]);assert isinstance(v,list)and len(v)==2
        out.update(left=words(ast.literal_eval(x["left"]),4),right=words(ast.literal_eval(x["right"]),4),
                   legacyRaw=[words(a,3)for a in v],legacy=strict(x["legacy"]),actual=strict(x["actual"]))
        assert all(isinstance(out[k],list)and len(out[k])==2 and all(type(a)is bool for a in out[k])for k in ("legacy","actual"))
        assert out["left"]==e["left"] and out["right"]==e["right"]and out["legacy"]==out["actual"]==e["old"] and diagnostic(out["legacyRaw"])==e["legacyRaw"],name
    return out
def expected_value(kind,parsed):
    if kind in ("CONSTRUCT","NEW"):return result(parsed)
    actual=strict(parsed)
    assert (type(actual)is bool if kind=="CONTAINS"else isinstance(actual,list)and len(actual)==2 and all(type(v)is bool for v in actual))
    return actual
def summary(t,wanted,filtered):
    s=SUMMARY.findall(t);assert len(s)==1
    k,a,b,i,m,f=s[0];passed=sum(v=="ok"for v in wanted.values());failed=sum(v=="FAILED"for v in wanted.values())
    assert (k,int(a),int(b),int(i),int(m),int(f))==("FAILED"if failed else "ok",passed,failed,0,0,filtered)
    named=TEST_LINE.findall(t);assert len(named)==len(wanted)and len({n for n,_ in named})==len(named)and dict(named)==wanted
    assert re.findall(r"(?m)^running (\d+) tests?$",t)==[str(len(wanted))]
    return dict(status=k,passed=passed,failed=failed,ignored=0,measured=0,filtered=filtered,actualNamed=[list(x)for x in named])
def target(t):
    named={n:"FAILED"if n in RED else"ok"for n in NAMES}
    s=summary(t,named,0)
    rows=[raw_row(l)for l in t.splitlines()if l.startswith("R90_BOUNDING_")and not l.startswith("R90_BOUNDING_REQUIRED")]
    assert len(rows)==57 and len({(r["kind"],r["name"])for r in rows})==57
    assert {(r["kind"],r["name"])for r in rows}=={(k,n)for k in KINDS for n in BY[k]}
    assert t.count("R90_BOUNDING_REQUIRED ")==t.count("panicked at ")==18
    for test,e in RED.items():
        kind=next(k for k in ("CONSTRUCT","CONTAINS","OVERLAP")if e["name"]in BY[k])
        assert len(re.findall(r"thread '"+re.escape(test)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r90_bounding_sphere\.rs:\d+:\d+:",t))==1,test
        tick=chr(96);prefix="assertion "+tick+"left == right"+tick+" failed: R90_BOUNDING_REQUIRED "+e["name"]
        assert t.count(prefix)==1
        fail=re.search(re.escape(prefix)+r"\n\s*left: ([^\n]+)\n\s*right: ([^\n]+)",t)
        assert fail and expected_value(kind,fail[1])==e["old"] and expected_value(kind,fail[2])==e["required"],test
        assert re.search(r"(?m)^    "+re.escape(test)+r"$",t),test
    return dict(summary=s,rows=rows)
def hex_words(v,n):return [f"{x:08x}"for x in words(ast.literal_eval(v),n)]
def hex_opt(v,n):return None if v=="None"else hex_words(v[5:-1],n)
def hex_diag(v):return None if v is None else [f"{canon_nan_word(int(x,16)):08x}"for x in v]
def retained89(t,prior):
    hits=list(R89.finditer(t));assert len(hits)==t.count("R89_QUATERNION ")==len(prior)==24
    r=[dict(name=m[1],qInput=hex_words(m[2],4),vInput=hex_words(m[3],3),normalized=hex_opt(m[4],4),legacyTwiceCross=hex_opt(m[5],3),legacyRaw=hex_opt(m[6],3),old=hex_opt(m[7],3),actual=hex_opt(m[8],3))for m in hits]
    def keyed(xs):return {x["name"]:{**x,"legacyTwiceCross":hex_diag(x["legacyTwiceCross"]),"legacyRaw":hex_diag(x["legacyRaw"])}for x in xs}
    assert len(keyed(r))==len(keyed(prior))==24 and keyed(r)==keyed(prior)
    return r
def retained88(t,prior):
    hits=list(R88.finditer(t));assert len(hits)==t.count("R88_HOMOGENEOUS ")==len(prior)==18
    r=[]
    for m in hits:
        b=None if m[6]=="None"else ast.literal_eval(m[6][5:-1])
        assert b is None or len(b)==2
        r.append(dict(name=m[1],matrix=hex_words(m[2],16),point=hex_words(m[3],3),actualRawWords=hex_words(m[4],4),actualHit=hex_opt(m[5],3),actualBound=None if b is None else [[f"{x:08x}"for x in words(v,3)]for v in b],affine=m[7]=="true"))
    def keyed(xs):return {x["name"]:{**x,"actualRawWords":hex_diag(x["actualRawWords"])}for x in xs}
    assert len(keyed(r))==len(keyed(prior))==18 and keyed(r)==keyed(prior)
    return r
def official(root):
    source=strict((root/"official-source.json").read_bytes())
    assert source=={k:OFFICIAL[k]for k in ("tar","modules","version","revision","scope")}
    exact_exit(root/"official.exit",0);assert(root/"official.stderr").read_bytes()==b""
    lines=(root/"official.stdout").read_bytes().splitlines();rows=[strict(l)for l in lines]
    assert len(rows)==10 and [r["name"]for r in rows]==OFFICIAL["expectedNames"]
    scope="ordinary exact dyadic geometry only";assert all(r["scope"]==scope and r["revision"]=="188"for r in rows)
    for r in rows:
        e=BY[r["kind"].upper()][r["name"]];base={"revision":"188","scope":scope,"kind":r["kind"],"name":r["name"]}
        if r["kind"]=="construct":
            wp=e["required"];nums=[struct.unpack(">f",struct.pack(">I",x))[0]for x in wp]
            base.update(points=e["points"],result=nums,f32Words=wp)
        elif r["kind"]=="contains":base.update(sphere=e["sphere"],point=e["point"],result=e["required"])
        else:base.update(left=e["left"],right=e["right"],result=e["required"])
        assert r==base,r["name"]
    return dict(rows=rows,source=source,stdout=info((root/"official.stdout").read_bytes()),scope=OFFICIAL["scope"])
def compare_profiles(a,b):
    def pres(rows):
        out={}
        for r in rows:
            r=dict(r)
            if "legacyRaw"in r:r["legacyRaw"]=diagnostic(r["legacyRaw"])
            out[(r["kind"],r["name"])]=r
        return out
    assert pres(a["bounding"]["rows"])==pres(b["bounding"]["rows"])
def verify(root):
    s,sh=log(root,"source",0);src=strict(s)
    assert src["classification"]=="actual_old_exact_focused_source"and src["actualHostedSource"]is True
    assert src["base"]==SOURCE["acceptedBase"] and src["baseTree"]==SOURCE["acceptedBaseTree"] and src["canonical"]==SOURCE["canonical"]and src["canonicalTree"]==SOURCE["canonicalTree"]
    assert src["prospectiveAccepted"]==SOURCE["prospectiveAccepted"]and src["prospectiveTree"]==SOURCE["prospectiveTree"]
    f=SOURCE["fixture"];expected={**SOURCE["baseFiles"],f["path"]:{k:v for k,v in f.items()if k!="path"}}
    assert src["focusedClosure"]==SOURCE["projectedCanonicalClosure"]and src["focusedFiles"]==expected and src["fixture"]==f
    assert re.fullmatch("[0-9a-f]{40}",src["helper"])and re.fullmatch("[0-9a-f]{40}",src["helperTree"])
    if "GITHUB_SHA"in os.environ:assert src["helper"]==os.environ["GITHUB_SHA"]
    v,vh=log(root,"versions",0)
    assert "rustc 1.101.0 "in v and "cargo 1.101.0 "in v and "rustfmt "in v and "clippy "in v
    assert re.search(r"^v24\.22\.3$",v,re.M)and re.search(r"^Python 3\.\d+\.\d+",v,re.M)
    _,oh=log(root,"oracle",0);assert(root/"oracle.log").read_bytes()==(HERE/"expected.json").read_bytes()
    _,fh=log(root,"fetch",0);profiles={}
    for p in PROFILES:
        t,h=log(root,p+"-compile",0);assert "Executable tests/r90_bounding_sphere.rs"in t and not SUMMARY.search(t)
        t0,h0=log(root,p+"-bounding-sphere",101);row=target(t0)
        pr=PRIOR["profiles"][p];groups={}
        for g in GROUPS:
            text,ginfo=log(root,p+"-"+g,0);assert "panicked at "not in text
            ss=summary(text,{n:"ok"for n in pr["groups"][g]},pr["filtered"][g])
            group=dict(log=ginfo,exit=0,summary=ss)
            if g=="r89-quaternion":group["actualRows"]=retained89(text,pr["quaternionRows"])
            elif g=="r88-homogeneous":group["actualRows"]=retained88(text,pr["homogeneousRows"])
            else:assert "R88_HOMOGENEOUS "not in text and "R89_QUATERNION "not in text
            groups[g]=group
        assert sum(v["summary"]["passed"]for v in groups.values())==26
        profiles[p]=dict(compile=h,bounding=dict(log=h0,exit=101,**row),retained=groups)
    compare_profiles(profiles["debug"],profiles["release"])
    return dict(classification="actual_r90_bounding_sphere_old_scope_runtime_red_and_healthy_complete",source=src,
       setup=dict(source=sh,versions=vh,oracle=oh,fetch=fh),profiles=profiles,actualRuntimeRed=36,actualHealthy=10,actualRawRows=114,
       actualRetained=52,retainedR89Rows=48,retainedR88Rows=36,official=official(root),prior=PRIOR["origin"],priorMap=info((HERE/"prior-r89-retained.json").read_bytes()),actualNativeRuntime=True,oracleRuntime=False,historicalNativeRerun=False)
def receipt_bytes(root):
    return(json.dumps(verify(root),sort_keys=True,indent=2)+"\n").encode()
def manifest(root):
    entries=list(root.iterdir());assert len(entries)==len(ARTIFACT_NAMES)==57 and {p.name for p in entries}==ARTIFACT_NAMES
    assert all(p.is_file()and not p.is_symlink()for p in entries)
    raw={p.name:p.read_bytes()for p in entries};listed={}
    for l in raw["SHA256SUMS"].decode("ascii").splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)",l);assert m and m[2]not in listed
        listed[m[2]]=m[1]
    assert len(listed)==56 and listed=={k:info(v)["sha256"]for k,v in raw.items()if k!="SHA256SUMS"}
    assert raw["runner.exit"]==raw["verify.exit"]==raw["verify.tee.exit"]==b"0\n"
    assert raw["verify.log"]==receipt_bytes(root)
    return dict(manifestRows=56,artifactMembers=57,literalReceiptReplay=True,receipt=info(raw["verify.log"]),allExpectationsVerified=True)
if __name__=="__main__":
    if len(sys.argv)==2:sys.stdout.buffer.write(receipt_bytes(Path(sys.argv[1])))
    else:
        assert len(sys.argv)==3 and sys.argv[1]=="--manifest"
        print(json.dumps(manifest(Path(sys.argv[2])),sort_keys=True))
