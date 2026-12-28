#!/usr/bin/env python3
"""Complete raw, exit, test identity and archive classifier for actual old R89."""
import ast, hashlib, json, os, re, runpy, struct, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
SOURCE=runpy.run_path(str(HERE/"verify-source.py"))
PINS=SOURCE["PINS"]
EXPECTED=json.loads((HERE/"expected.json").read_bytes())
PRIOR=json.loads((HERE/"prior-retained.json").read_bytes())
ROWS=EXPECTED["rows"];NAMES=[r["name"] for r in ROWS];BY={r["name"]:r for r in ROWS}
assert len(ROWS)==len(BY)==24
assert [x["classification"] for x in ROWS[:7]]==["recover_exact_rows"]*7
assert [x["classification"] for x in ROWS[7:14]]==["old_finite_retained"]*7
assert all(r["old"] is None and r["desired"] is None for r in ROWS[14:])
assert EXPECTED["source"]==SOURCE["BASE"] and EXPECTED["sourceTree"]==SOURCE["BT"]
RED={"r89_"+n:[n] for n in NAMES[:7]}
HEALTHY={"r89_retained_finite_rotation_words":NAMES[7:14],"r89_retained_overflow_unresolved_and_invalid_denials":NAMES[14:]}
TESTS=RED|HEALTHY;PROFILES=("debug","release");GROUPS=("numerics","quat","r88-homogeneous")
CAPTURES=["versions","source","oracle","fetch"]+[p+"-"+t for p in PROFILES for t in ["compile",*TESTS,*GROUPS]]+["verify"]
ARTIFACT_NAMES={n+s for n in CAPTURES for s in (".log",".exit",".tee.exit")}
ARTIFACT_NAMES|={"official-source.json","official.stdout","official.stderr","official.exit","runner.exit","SHA256SUMS"}
assert len(CAPTURES)==31 and len(ARTIFACT_NAMES)==99
ARR=r"\[[0-9, ]+\]";OPT=rf"(?:None|Some\({ARR}\))"
ROW=re.compile(rf"^R89_QUATERNION ([a-z0-9_]+) quaternion=({ARR}) vector=({ARR}) normalized=({OPT}) twice_cross=({OPT}) legacy_raw=({OPT}) old=({OPT}) actual=({OPT})$",re.M)
R88=re.compile(rf"^R88_HOMOGENEOUS ([a-z0-9_]+) matrix=({ARR}) point=({ARR}) raw=({ARR}) hit=({OPT}) bound=(None|Some\(\[{ARR}, {ARR}\]\)) affine=(true|false)$",re.M)
SUMMARY=re.compile(r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [^\r\n]+$",re.M)
TEST_LINE=re.compile(r"^test ([^\s]+) \.\.\. (ok|FAILED|ignored(?:, [^\r\n]+)?)$",re.M)
BOOTSTRAP_ERROR=re.compile(r"^error\[E\d+\]:|^error: could not compile|^error: failed to (?:download|resolve|select)|^error: no matching package",re.M)
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def words(a,n):
    assert isinstance(a,list) and len(a)==n and all(type(v)is int and 0<=v<=0xffffffff for v in a)
    return [f"{v:08x}" for v in a]
def opt(t,n):return None if t=="None" else words(ast.literal_eval(t[5:-1]),n)
def diag_nan(a):
    if a is None:return None
    def one(v):
        n=int(v,16)
        return "7fc00000" if n&0x7f800000==0x7f800000 and n&0x7fffff else v
    return [one(v)for v in a]
def classify_row(r):
    return {**r,"legacyTwiceCross":diag_nan(r["legacyTwiceCross"]),"legacyRaw":diag_nan(r["legacyRaw"])}
def actual_rows(t,want):
    hits=list(ROW.finditer(t))
    assert len(hits)==t.count("R89_QUATERNION ")==len(want) and [m[1]for m in hits]==want
    rows=[]
    for m in hits:
        n=m[1];e=BY[n]
        row=dict(name=n,qInput=words(ast.literal_eval(m[2]),4),vInput=words(ast.literal_eval(m[3]),3),normalized=opt(m[4],4),
                 legacyTwiceCross=opt(m[5],3),legacyRaw=opt(m[6],3),old=opt(m[7],3),actual=opt(m[8],3))
        intended={k:e[k]for k in ("name","qInput","vInput","normalized","legacyTwiceCross","legacyRaw","old")}
        intended["actual"]=e["old"]
        assert classify_row(row)==intended,n
        rows.append(row)
    return rows
def retained_rows(t,prior):
    hits=list(R88.finditer(t))
    assert len(hits)==t.count("R88_HOMOGENEOUS ")==len(prior)==18
    rows=[]
    for m in hits:
        b=None if m[6]=="None" else ast.literal_eval(m[6][5:-1])
        assert b is None or len(b)==2
        rows.append(dict(name=m[1],matrix=words(ast.literal_eval(m[2]),16),point=words(ast.literal_eval(m[3]),3),
                         actualRawWords=words(ast.literal_eval(m[4]),4),actualHit=opt(m[5],3),
                         actualBound=None if b is None else [words(v,3)for v in b],affine=m[7]=="true"))
    def keyed(rs):return {r["name"]:{**r,"actualRawWords":diag_nan(r["actualRawWords"])}for r in rs}
    assert len(keyed(rows))==len(keyed(prior))==18 and keyed(rows)==keyed(prior)
    return rows
def exact_exit(p,status):assert p.read_bytes()==f"{status}\n".encode(),p.name
def log(root,name,rc):
    exact_exit(root/(name+".exit"),rc);exact_exit(root/(name+".tee.exit"),0)
    raw=(root/(name+".log")).read_bytes();t=raw.decode("utf-8").replace("\r\n","\n")
    assert not BOOTSTRAP_ERROR.search(t),(name,"compile/bootstrap")
    return t,info(raw)
def summary(t,names,failed=0,filtered=0):
    m=SUMMARY.findall(t);assert len(m)==1
    k,a,b,i,me,f=m[0]
    assert (k,int(a),int(b),int(i),int(me),int(f))==("FAILED" if failed else "ok",len(names)-failed,failed,0,0,filtered),(names,m)
    named=TEST_LINE.findall(t);expected=[(n,"FAILED"if failed else "ok")for n in names]
    assert sorted(named)==sorted(expected) and len(named)==len(names),(names,named)
    suffix="test"if len(names)==1 else "tests"
    assert len(re.findall(r"^running "+str(len(names))+" "+suffix+r"$",t,re.M))==1
    return dict(status=k,passed=int(a),failed=int(b),ignored=int(i),measured=int(me),filtered=int(f),actualNamed=named)
def intended_failure(t,name,case):
    assert len(re.findall(r"thread '"+re.escape(name)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r89_quaternion_rotation\.rs:\d+:\d+:",t))==1
    assert t.count("panicked at ")==1
    tick=chr(96);assert t.count("assertion "+tick+"left == right"+tick+" failed: R89_QUATERNION_REQUIRED "+case)==1
    assert re.search(r"^    "+re.escape(name)+r"$",t,re.M)
    assert "left: None"in t and "right: Some("+str([int(w,16)for w in BY[case]["desired"]])+")"in t
def verify(root):
    src,sh=log(root,"source",0);source=json.loads(src)
    f=PINS["fixture"];wanted={**PINS["baseFiles"],f["path"]:{**{k:f[k]for k in ("bytes","sha256","git_blob")},"mode":"100644"}}
    assert source["classification"]=="actual_old_exact_focused_source" and source["actualHostedSource"] is True
    assert source["base"]==SOURCE["BASE"] and source["baseTree"]==SOURCE["BT"] and source["canonical"]==SOURCE["CANON"] and source["canonicalTree"]==SOURCE["CT"]
    assert source["focusedClosure"]==PINS["projectedCanonicalClosure"] and source["focusedFiles"]==wanted and source["fixture"]==f
    assert re.fullmatch("[0-9a-f]{40}",source["helper"])and re.fullmatch("[0-9a-f]{40}",source["helperTree"])
    if "GITHUB_SHA"in os.environ:assert source["helper"]==os.environ["GITHUB_SHA"]
    v,vh=log(root,"versions",0)
    assert "rustc 1.101.0 "in v and "cargo 1.101.0 "in v and "rustfmt "in v and "clippy "in v
    assert re.search(r"^v24\.22\.3$",v,re.M)and re.search(r"^Python 3\.\d+\.\d+",v,re.M)
    _,oh=log(root,"oracle",0);assert(root/"oracle.log").read_bytes()==(HERE/"expected.json").read_bytes()
    _,fh=log(root,"fetch",0)
    assert PRIOR["schema"]=="tria-r89-retained-r88-independent-compact-v1"
    assert PRIOR["mathScope"]["receipt"]==dict(bytes=104595,sha256="b211e29dcd200d45a854aff0403612c0e6db9e6131580f45763b705fed415c66")
    assert PRIOR["fullNative"]["receipt"]==dict(bytes=1244654,sha256="10dc8ce36755169cd33c0ee65f12f1baf9fdc09c83bb5e5c86e74ed4f33b22cb")
    profiles={}
    for p in PROFILES:
        t,h=log(root,p+"-compile",0)
        assert "Executable tests/r89_quaternion_rotation.rs"in t and not SUMMARY.search(t)
        profile=dict(compile=h,actualRows=[],namedTests={},retained={})
        for n,cases in TESTS.items():
            red=n in RED;rc=101 if red else 0
            t,h=log(root,p+"-"+n,rc);s=summary(t,[n],failed=int(red),filtered=8)
            if red:intended_failure(t,n,cases[0])
            else:assert "panicked at "not in t and "R89_QUATERNION_REQUIRED"not in t
            profile["actualRows"].extend(actual_rows(t,cases));profile["namedTests"][n]=dict(log=h,exit=rc,summary=s)
        assert len(profile["actualRows"])==24 and [r["name"]for r in profile["actualRows"]]==NAMES
        assert sum(r["actual"] is not None for r in profile["actualRows"])==7
        prior=PRIOR["mathScope"]["profiles"][p]
        quat=[r["row"][0]for r in PRIOR["fullNative"]["selectedRows"]if r["path"][1]==p]
        assert sorted(quat)==["quat::tests::quarter_turn_about_z_maps_x_to_y","quat::tests::rejects_non_finite_axis_angle"]
        assert all(r["row"][1]=="ok"for r in PRIOR["fullNative"]["selectedRows"]if r["path"][1]==p)
        groups={"numerics":prior["numericsNames"],"quat":quat,"r88-homogeneous":prior["homogeneousTests"]}
        for group in GROUPS:
            t,h=log(root,p+"-"+group,0);assert "panicked at "not in t
            s=summary(t,groups[group],filtered=12 if group=="quat"else 0)
            rec=dict(log=h,exit=0,summary=s)
            if group=="r88-homogeneous":rec["actualRows"]=retained_rows(t,prior["homogeneousRows"])
            else:assert "R88_HOMOGENEOUS "not in t and "R89_QUATERNION "not in t
            profile["retained"][group]=rec
        assert sum(len(x["summary"]["actualNamed"])for x in profile["retained"].values())==17
        profiles[p]=profile
    assert [classify_row(r)for r in profiles["debug"]["actualRows"]]==[classify_row(r)for r in profiles["release"]["actualRows"]]
    exact_exit(root/"official.exit",0);assert(root/"official.stderr").read_bytes()==b""
    official_source=json.loads((root/"official-source.json").read_bytes())
    assert official_source=={k:PRIOR["official"][k]for k in ("tar","modules","version")}
    actual_official=[json.loads(l)for l in(root/"official.stdout").read_text().splitlines()]
    def want(n,q,v,out,shared):
        return dict(scope="ordinary public Quaternion/Vector3 apply",revision="188",name=n,quaternionScalarFirst=q,vector=v,result=out,
                    resultF64=[struct.pack(">d",x).hex()for x in out],resultF32=[struct.pack(">f",x).hex()for x in out],sharedNative=shared)
    assert actual_official==[want("ordinary_cycle",[.5]*4,[1,2,3],[3,1,2],True),
                             want("ordinary_z_half",[0,0,0,1],[1,2,3],[-1,-2,3],False),
                             want("ordinary_negative_cycle",[-.5]*4,[2,3,5],[5,2,3],False)]
    assert actual_official[0]["resultF32"]==BY["ordinary_cycle"]["old"]
    return dict(classification="actual_old_named_runtime_red_and_retained_profiles_verified",source=source,
                setup=dict(source=sh,versions=vh,oracle=oh,fetch=fh),profiles=profiles,
                actualRuntimeRed=14,actualHealthy=4,actualRetained=34,actualRows=48,retainedR88Rows=36,
                official=actual_official,officialSource=official_source,officialScope="ordinary only; no extreme f32 or invalid Option equivalence",
                priorCompact=info((HERE/"prior-retained.json").read_bytes()),actualNativeRuntime=True,oracleRuntime=False)
def receipt_bytes(root):return(json.dumps(verify(root),sort_keys=True,indent=2)+"\n").encode()
def manifest(root):
    entries=list(root.iterdir());assert len(entries)==len(ARTIFACT_NAMES)==99 and {p.name for p in entries}==ARTIFACT_NAMES
    assert all(p.is_file()and not p.is_symlink()for p in entries)
    raw={p.name:p.read_bytes()for p in entries};listed={}
    for line in raw["SHA256SUMS"].decode("ascii").splitlines():
        match=re.fullmatch(r"([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)",line)
        assert match and match[2]not in listed;listed[match[2]]=match[1]
    assert len(listed)==98 and listed=={k:info(v)["sha256"]for k,v in raw.items()if k!="SHA256SUMS"}
    assert raw["runner.exit"]==raw["verify.exit"]==raw["verify.tee.exit"]==b"0\n"
    assert raw["verify.log"]==receipt_bytes(root)
    return dict(manifestRows=len(listed),artifactMembers=len(raw),literalReceiptReplay=True,receipt=info(raw["verify.log"]),allExpectationsVerified=True)
if __name__=="__main__":
    if len(sys.argv)==2:sys.stdout.buffer.write(receipt_bytes(Path(sys.argv[1])))
    else:
        assert len(sys.argv)==3 and sys.argv[1]=="--manifest"
        print(json.dumps(manifest(Path(sys.argv[2])),sort_keys=True))
