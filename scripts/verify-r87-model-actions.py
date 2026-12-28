#!/usr/bin/env python3
"""Independent frozen model-action test-only guards; no Tria execution."""
import argparse,hashlib,io,json,math,re,struct,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique)
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
MARK="# R87_ACTION_WEB "
SENTINEL="R87_MODEL_ACTIONS_REQUIRED"
TITLES=(
 "retained primary-only getters and all actual fade poses",
 "retained model identity and base entry absent assets",
 "crossfade, stopped retained actions and clocks through raw plus wrapper",
 "exact explicit cap, idle zero and stale model denials",
 "genuinely owned action objects and no cached clip authority",
 "hostile primitive cap validation before raw",
 "intrinsic nonshared Float64 packet and represented domain denials",
 "disposed owner and reentrant raw return stop before publication",
)
KINDS=("control","control-identity","timeline","caps","ownership","inputs","packets","lifetime")
NAMES=("r87_model_actions_native_existing_controls","r87_model_actions_native_packet_and_owned","r87_model_actions_native_invalid_and_stale")
SOURCE="{\"asset\":{\"version\":\"2.0\",\"generator\":\"Tria R87 literal action clocks\"},\"buffers\":[{\"byteLength\":72}],\"bufferViews\":[{\"buffer\":0,\"byteOffset\":0,\"byteLength\":8},{\"buffer\":0,\"byteOffset\":8,\"byteLength\":24},{\"buffer\":0,\"byteOffset\":32,\"byteLength\":24},{\"buffer\":0,\"byteOffset\":56,\"byteLength\":4},{\"buffer\":0,\"byteOffset\":60,\"byteLength\":12}],\"accessors\":[{\"bufferView\":0,\"componentType\":5126,\"count\":2,\"type\":\"SCALAR\",\"min\":[0],\"max\":[2]},{\"bufferView\":1,\"componentType\":5126,\"count\":2,\"type\":\"VEC3\"},{\"bufferView\":2,\"componentType\":5126,\"count\":2,\"type\":\"VEC3\"},{\"bufferView\":3,\"componentType\":5126,\"count\":1,\"type\":\"SCALAR\",\"min\":[0],\"max\":[0]},{\"bufferView\":4,\"componentType\":5126,\"count\":1,\"type\":\"VEC3\"}],\"nodes\":[{\"name\":\"Panel\"}],\"scenes\":[{\"nodes\":[0]}],\"scene\":0,\"animations\":[{\"name\":\"A\",\"samplers\":[{\"input\":0,\"output\":1,\"interpolation\":\"LINEAR\"}],\"channels\":[{\"sampler\":0,\"target\":{\"node\":0,\"path\":\"translation\"}}]},{\"name\":\"B\",\"samplers\":[{\"input\":0,\"output\":2,\"interpolation\":\"LINEAR\"}],\"channels\":[{\"sampler\":0,\"target\":{\"node\":0,\"path\":\"translation\"}}]},{\"name\":\"C\",\"samplers\":[{\"input\":3,\"output\":4,\"interpolation\":\"LINEAR\"}],\"channels\":[{\"sampler\":0,\"target\":{\"node\":0,\"path\":\"translation\"}}]}]}"
WORDS=(0,2,0,0,0,8,0,0,0,0,0,0,4,0,0,0,0,1)
MAX=struct.unpack("<f",bytes.fromhex("ffff7f7f"))[0]
def gold():
    j=SOURCE.encode();p=j+b" "*((-len(j))%4);b=struct.pack("<18f",*WORDS)
    glb=struct.pack("<4sII",b"glTF",2,28+len(p)+len(b))+struct.pack("<I4s",len(p),b"JSON")+p+struct.pack("<I4s",len(b),b"BIN\0")+b
    rgba=bytearray(bytes([0,0,0,255])*96*72);rgba[(36*96+48)*4]=255
    need(M(j)==dict(bytes=1210,sha256="66ed5c5263f86a7965fd3dee118aca1b93661e7df2e46d159b091133d4bb6d7e") and M(b)==dict(bytes=72,sha256="fddfba3dee799916b401f7bb4c048357fac953783b91626459aba33366fecdab"),"literal independent authored source and bin")
    result=dict(wire=M(glb),rgba=M(rgba))
    need(result==dict(wire=dict(bytes=1312,sha256="0dbc67ec02281f85f40d57ef2225ee0c1c885f08f021115dae298a75c5e8857f"),rgba=dict(bytes=27648,sha256="f567ef966b721e38ad56298dbf38bab39d7344a50b8429ad31a5927257f63540")),"independent complete wire and RGBA")
    return result
def timeline():
    # Independent analytic literal packet and pose. Not reconstructed from
    # engine output, including a retained zero-weight/zero-goal row.
    def a(w,g,m,p,l=1,t=.25,s=.25,v=0):return [0,t,s,2,v,l,w,g,m,p]
    def b(w,g,m,p):return [1,.5,.5,2,0,0,w,g,m,p]
    c=[2,0,0,0,MAX,1,1,1,0,1]
    return [
        ("idle",[0,0,0],[]),("a",[1,0,0],a(1,1,0,1)),
        ("cross",[1,0,0],a(1,0,1,0)+b(0,1,1,1)),
        ("quarter",[.75,.25,0],a(.75,0,1,0)+b(.25,1,1,1)),
        ("stop",[.75,.25,0],a(.75,0,1,0)+b(.25,0,1,0)),
        ("stop-quarter",[.5,0,0],a(.5,0,1,0)),("drain",[0,0,0],[]),
        ("zero-in",[0,0,0],a(0,1,1,1)),("zero-out",[0,0,0],a(0,0,0,0)),("zero-pruned",[0,0,0],[]),
        ("ping",[3,0,0],a(1,1,1,1,2,3.25,.75,-1)),("ping-step",[5,0,0],a(1,1,1,1,2,2.75,1.25,-1)),("paused",[5,0,0],a(1,1,0,1,2,2.75,1.25,-0.0)),
        ("once-end",[8,0,0],a(1,1,0,1,0,2,2,1)),("once-start",[0,0,0],a(1,1,0,1,0,0,0,-1)),
        ("zero-duration",[0,0,1],c),("zero-duration-tick",[0,0,1],c),("reset",[0,0,0],[]),
        ("interrupt",[.75,.25,0],a(.75,0,1,0,0)+b(.25,1,1,1)),
        ("replay-a",[1.5,.25,0],b(.25,0,1,0)+a(.75,1,1,1,1,.5,.5)),
        ("replay-step",[1.75,.125,0],b(.125,0,1,0)+a(.875,1,1,1,1,.5,.5)),
    ]
def primary(words):
    return next(([words[i],words[i+1],words[i+4]]for i in range(0,len(words),10)if words[i+9]==1),[])
def cases(mode):
    g=gold();rows=timeline()
    healthy=[
        dict(case="control",gold=g,rows=[dict(name=n,primary=primary(w),pose=p)for n,p,w in rows],pausedSignedZero=True,frameExact=True,primaryGetterOriginal=True),
        dict(case="control-identity",gold=g,baseNotAssets=True,independentModels=True,stalePrimaryDenied=True,frameExact=True),
    ]
    if mode=="red":return healthy+[dict(case=k+"-absent",gold=g,types=["undefined"]*2,unchanged=True,errorClass="TypeError")for k in KINDS[2:]]
    return healthy+[
        dict(case="timeline",gold=g,packetWords=10,packets=[dict(name=n,words=w)for n,p,w in rows],wrapperRows=21,pausedSignedZero=True,ownedRaw=True,noRenderQuery=True,frameExact=True),
        dict(case="caps",gold=g,zeroIdle=True,capInclusive=True,nonemptyZeroDenied=True,twoCapOneDenied=True,upperDenied=True,rawStale=True,independentModel=True,frameExact=True),
        dict(case="ownership",gold=g,cacheIgnored=True,ownedRecords=True,retainedAcrossTickAndDispose=True),
        dict(case="inputs",gold=g,invalidJs=19,invalidRawCalls=0,coercions=0,validRawCalls=1),
        dict(case="packets",gold=g,malformed=35,foreignOffsetOwned=True,signedZeroSpeed=True,hostileMetadataReads=0,emptyAllowed=True,atomic=True,frameExact=True),
        dict(case="lifetime",gold=g,reentrantDisposedDenied=True,disposedRawCalls=0,rawReturnCalls=1),
    ]
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();positive=2 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0) and lines[0]=="TAP version 13" and lines.count("1..8")==1,"exact TAP8 and return")
    for k,z in (("tests",8),("suites",0),("pass",positive),("fail",8-positive),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(z)],"exact TAP "+k)
    expected=[("ok" if mode=="green" or i<2 else "not ok",str(i+1),"R87 "+n)for i,n in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==expected,"all exact named tests")
    failed=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(failed)==8-positive,"only intended sentinel failures")
    for block in failed:
        ll=block.splitlines();need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"exact missing public/raw sentinel class")
    actual=[L(x[len(MARK):])for x in lines if x.startswith(MARK)]
    need(actual==cases(mode),"all complete analytic expected structured marker rows")
    if mode=="green":
        need(prior and prior["classification"]==STATUS["red"] and prior["witnesses"]==cases("red") and prior["controls"]==actual[:2],"both old guarded healthy rows retained exact")
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=positive,guardedRed=8-positive,controls=actual[:2],witnesses=actual,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    diagnostic=[]
    if mode=="green":need(rc==0 and not raw,"corrected strict no diagnostic")
    else:
        need(rc==2,"old strict failure")
        pat=re.compile(r"(?:.*[/\\])?r87-model-actions\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'getAnimationActions' does not exist on type 'Model'\.")
        vals=[pat.fullmatch(x)for x in raw.decode().splitlines()]
        need(len(vals)==2 and all(vals),"exact two missing Model methods")
        for m,(line,col)in zip(vals,[(7,33),(8,35)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"literal strict span")
            diagnostic.append(dict(line=line,column=col,code="TS2339",method="getAnimationActions"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=diagnostic,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"expected genuine E0599 native old")
    lines=[L(x)for x in raw.splitlines()];need(lines[-1]==dict(reason="build-finished",success=False),"real Cargo failure")
    errors=[x["message"]for x in lines if x.get("reason")=="compiler-message" and x["message"]["level"]=="error"]
    coded=[x for x in errors if x.get("code")is not None];extra=[x for x in errors if x.get("code")is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599" and (not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 1 previous error"),"sole missing method")
    m=coded[0];spans=[x for x in m["spans"]if x["is_primary"]]
    need("no method named `model_action_snapshot`"in m["message"] and "TriaEngine"in m["message"] and len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/models/r87_model_actions_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"]==6 and spans[0]["column_start"]==7 and spans[0]["column_end"]==28,"exact native missing method span")
    need("could not compile `tria-wasm`"in err.decode() and "due to 1 previous error"in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"actual sole compilation error")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=spans[0]["file_name"],line=6,column=7,method="model_action_snapshot",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def native_host(raw,err,rc,mode):
    need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actual native selected success")
    s=raw.decode();names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact actual passing counts")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",s,re.M))==1,"exact named native "+n)
    controls=re.findall(r"^R87_ACTION_NATIVE_CONTROL ([^ ]+) packet=(\[[^\n]*?\]) primary=(\[[^\n]*?\])$",s,re.M)
    actual=[(n,L(w),L(p))for n,w,p in controls]
    want=[(n,w,primary(w))for n,_,w in timeline()]
    need(actual==want and math.copysign(1,next(w for n,w,p in actual if n=="paused")[4])==-1,"all actual literal old stored actions and primary rows, signed zero")
    packets=[(n,L(w))for n,w in re.findall(r"^R87_ACTION_NATIVE_PACKET ([^ ]+) packet=(\[[^\n]*?\])$",s,re.M)]
    if mode=="green":need(packets==[(n,w)for n,_,w in timeline()] and math.copysign(1,next(w for n,w in packets if n=="paused")[4])==-1,"all21 actual native packet rows")
    else:need(not packets,"no desired native packet in old projection")
    marks=sorted(re.findall(r"^R87_ACTION_NATIVE [^\n]+$",s,re.M))
    expected=["R87_ACTION_NATIVE old_controls=true actual_stored_actions=true frame_exact=true native_primary_unchanged=true"]
    if mode=="green":expected+=["R87_ACTION_NATIVE corrected=packet all21=true exact10_words=true cap_before_output=true ownership=true no_state_change=true frame_exact=true","R87_ACTION_NATIVE corrected=denials private_invalid=8 caps=4 missing=true stale=true independent_model=true raw_weights_not_effective=true frame_exact=true"]
    need(marks==sorted(expected),"exact native terminal markers")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS[mode],rc=rc,passed=len(names),namedTests=list(names),markers=marks,controls=[dict(name=n,packet=w,primary=p)for n,w,p in actual],packets=[dict(name=n,packet=w)for n,w in packets],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual genuine r188 positive only")
    j=L(raw);want={"scope":"r188 AnimationAction ordinary normalized dyadic crossfade; public times/effective weights/time scales and pose; no Tria interrupted stop/phase/cache parity","revision":"188","rows":[dict(name=n,weights=w,pose=p,times=[.25,.5],timeScales=[0,0])for n,w,p in (("cross",[1,0],[1,0,0]),("quarter",[.75,.25],[.75,.25,0]),("half",[.5,.5],[.5,.5,0]),("end",[0,1],[0,1,0]))],"existingActionIdentity":True}
    need(j==want,"actual genuine official normalized positive-only rows")
    return dict(classification="official_positive_reference",rc=0,rawBytes=len(raw),rawSha256=H(raw),reference=j)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact official tar")
    want={
        "package/package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
        "package/build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
        "package/src/animation/AnimationAction.js":"7e6c7649db80addfb7f51eed9da272b072a0599621c9af703e46ea83fa36783e",
        "package/src/animation/AnimationMixer.js":"60351ee79f4340c4b1a96f5fa27513465af49763503b38cac4fef317331bac35",
        "package/src/animation/AnimationClip.js":"c1e46b7f41826deb6878cd3ac2a3007fc9870a4ac76e159c55d0991673b34f27",
        "package/src/animation/tracks/VectorKeyframeTrack.js":"1d0e2e426248c5d45cbb13726d4051c452ed1d2aa7c42be3d04c24ef9f76322a",
    }
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        members={}
        for n,h in want.items():
            selected=[m for m in t.getmembers()if m.name==n]
            need(len(selected)==1 and selected[0].isfile(),"exact official member "+n)
            b=t.extractfile(selected[0]).read();need(H(b)==h,"exact official source "+n);members[n]=M(b)
            if n=="package/package.json":need(L(b)["version"]=="0.188.0","official package version")
    return dict(version="0.188.0",archive=M(raw),members=members)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--lane",choices=["native-compile","native-host","node","types","official","tar","pure"],required=True)
    p.add_argument("--mode",choices=["red","green"],default="red")
    for key in ("stdout","stderr","exit","prior","tar"):p.add_argument("--"+key,type=Path)
    a=p.parse_args()
    if a.lane=="pure":
        need(len(timeline())==21 and len(cases("red"))==len(cases("green"))==8,"literal inventories")
        result=dict(classification="pure_expected_only",gold=gold(),nativeSamples=len(timeline()),nodeExpected=[2,6],correctedExpected=[8,0])
    elif a.lane=="tar":result=verify_tar(a.tar.read_bytes())
    else:
        b=a.stdout.read_bytes();e=a.stderr.read_bytes();rc=int(a.exit.read_text())
        if a.lane=="native-compile":result=native_compile(b,e,rc)
        elif a.lane=="native-host":result=native_host(b,e,rc,a.mode)
        elif a.lane=="node":need(not e,"actual source node stderr");result=node(b,rc,a.mode,L(a.prior.read_bytes())if a.prior else None)
        elif a.lane=="types":need(not e,"actual TS stderr");result=types(b,rc,a.mode)
        else:need(not e,"actual official stderr");result=official(b,rc)
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
