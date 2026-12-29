#!/usr/bin/env python3
"""Frozen R89 test-only exact old/desired authored visibility guards, no Tria execution."""
import argparse
import hashlib
import io
import json
import re
import struct
import tarfile
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

CAP=16384
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
MARK="# R89_VISIBILITY_WEB "
SENTINEL="R89_VISIBILITY_SNAPSHOT_REQUIRED"
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("existing ordered hierarchy local effective visibility and complete frame",
        "bounded full and subtree raw visibility including outside ancestors",
        "current toggles reparent order owned snapshots retirement and bounded width",
        "strict primitive limits malformed native packets and disposal")
KINDS=("control","bridge","edits","denials")
NAMES=("r89_visibility_native_existing_controls","r89_visibility_native_full_and_subtree",
       "r89_visibility_native_edits_order_and_retirement","r89_visibility_native_bounds_and_registry")

def model():
    # Independent small authored graph oracle. Root/child links, authored flags
    # and ordering are specified separately, not derived from observed packet.
    tree={None:[0,1,8],0:[2,4,7],1:[3],2:[9],3:[5,10],4:[6]}
    on={i:i not in (1,4,10)for i in range(11)}
    def rows(graph,on,under=None):
        parent={n:p for p,ch in graph.items()for n in ch};need(set(parent)==set(on),"complete independent parent map")
        need(sum(map(len,graph.values()))==len(on),"no independent duplicate")
        order=[]
        def visit(n):
            order.append(n)
            for child in graph.get(n,[]):visit(child)
        for n in graph[None]if under is None else [under]:visit(n)
        out=[]
        for n in order:
            p=parent[n];effective=on[n];seen={n};a=p
            while a is not None:
                need(a not in seen,"independent cycle");seen.add(a);effective=effective and on[a];a=parent[a]
            out.append([n,int(p is not None),p if p is not None else 0,int(on[n]),int(effective)])
        return out
    base=rows(tree,on);need([r[0]for r in base]==[0,2,9,4,6,7,1,3,5,10,8],"literal authored preorder")
    subset=[("root0",0),("child2",2),("branch3",3),("leaf5",5),("offscreen8",8)]
    first=[("base",base)]+[(n,rows(tree,on,u))for n,u in subset]
    hidden=rows(tree,{**on,0:False})
    moved=rows({**tree,0:[2,4,7,3],1:[]},on)
    promoted=rows({**tree,None:[0,1,8,3],1:[]},on)
    fresh={k:v for k,v in on.items()if k!=10}|{11:False}
    retired=rows({**tree,3:[5,11]},fresh)
    last=[("hidden",hidden),("moved",moved),("promoted",promoted),("restored",base),("retired",retired)]
    return first,last

def marked(items):return [dict(name=n,words=[v for r in rows for v in r])for n,rows in items]
def gold():
    # Independent perspective raster analytic: 4.5 px/world-unit; exact
    # represented half-size1.25 gives extent5.625 and 12x12 pixel centers.
    rgba=bytearray([0,0,0,255]*96*72)
    for y in range(30,42):
        for x in range(42,54):rgba[4*(y*96+x):4*(y*96+x+1)]=bytes([255,0,0,255])
    first,_=model()
    packet=[v for row in first[0][1]for v in row]
    need(len(packet)==55 and len(rgba)==27648,"independent full packet and RGBA shape")
    return dict(rgba=M(rgba),baseWire=M(struct.pack("<55I",*packet)))
def cases(mode):
    result=[];g=gold();first,last=model();a,b=marked(first),marked(last)
    for entry in ENTRIES:
        result.append(dict(entry=entry,case="control",gold=g,rows=a+b,oldGetters=True,duplicateNames=True,localEffective=True,
            hiddenDescendants=True,maskedOffscreen=True,reparentPromote=True,retiredFresh=True,fullRgba=True,noRender=True))
        if mode=="red":
            result.extend(dict(entry=entry,case=k+"-absent",gold=g,types=["undefined","undefined"],oldRows=a[0],unchanged=True,
                errorClass="TypeError")for k in KINDS[1:])
        else:
            result.extend([
                dict(entry=entry,case="bridge",gold=g,rows=a,rawExact=True,oneRawPerQuery=6,legacyRawCalls=0,externalAncestorBudget=True,parentZero=True,
                    owned=True,fullRgba=True,noRender=True),
                dict(entry=entry,case="edits",gold=g,rows=b,ownedEarlier=True,retiredDenied=True,nextIdExact=True,wideCount=CAP,
                    wideFirst=dict(id=0,parent=None,visible=True,visibleInHierarchy=True),
                    wideLast=dict(id=CAP-1,parent=None,visible=True,visibleInHierarchy=True),
                    deep=dict(name="deep",words=[127,1,126,1,0]),fullRgba=True,noRender=True),
                dict(entry=entry,case="denials",gold=g,invalidJs=24,invalidJsRawCalls=0,coercions=0,nativeDenials=6,
                    rawExtraCapDenials=2,empty=True,malformedPackets=28,metadataReads=0,offsetOwned=True,fullUint32Ids=True,
                    externalFirstParent=True,disposedRawCalls=0,postRawDisposal=True,unchanged=True,fullRgba=True)])
    return result

def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();positive=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"exact TAP8/exit")
    for k,z in (("tests",8),("suites",0),("pass",positive),("fail",8-positive),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(z)],"exact TAP "+k)
    expected=[("ok"if mode=="green"or i%4==0 else "not ok",str(i+1),entry+": R89 "+t)
              for i,(entry,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==expected,"all eight named cases exact")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(blocks)==8-positive,"sole six intended missing API sentinel failures old")
    for b in blocks:
        ll=b.splitlines()
        need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and
             [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"exact sole sentinel")
    rows=[L(x[len(MARK):])for x in lines if x.startswith(MARK)]
    need(rows==cases(mode),"all complete independently expected raw marker rows")
    controls=[r for r in rows if r["case"]=="control"]
    if mode=="green":
        need(prior and prior["classification"]==STATUS["red"]and prior["witnesses"]==cases("red")and prior["controls"]==controls,"literal two old actual healthy controls")
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=positive,guardedRed=8-positive,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))

def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"both corrected strict declaration modes no diagnostics")
    else:
        need(rc==2,"actual old strict compiler exit2")
        pat=re.compile(r"(?:.*[/\\])?r89-visibility-snapshot\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'visibilitySnapshot' does not exist on type 'Scene'\.")
        ms=[pat.fullmatch(x)for x in raw.decode().splitlines()]
        need(len(ms)==2 and all(ms),"sole two precise missing Scene methods")
        for m,(line,col)in zip(ms,[(5,36),(6,42)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"exact missing TypeScript token")
            ds.append(dict(line=line,column=col,code="TS2339",method="visibilitySnapshot"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))

def native_compile(raw,err,rc):
    need(rc==101,"expected actual old native missing method")
    lines=[L(x)for x in raw.splitlines()]
    need(lines[-1]==dict(reason="build-finished",success=False),"actual Cargo compile failure")
    errors=[x["message"]for x in lines if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    coded=[x for x in errors if x["code"]is not None];extra=[x for x in errors if x["code"]is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599"and(not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 1 previous error"),"sole E0599")
    m=coded[0];sp=[x for x in m["spans"]if x["is_primary"]]
    need("no method named `node_visibility_snapshot`"in m["message"]and "TriaEngine"in m["message"]and len(sp)==1 and
         sp[0]["file_name"].replace("\\","/").endswith("src/graph/r89_visibility_snapshot_tests.rs")and
         sp[0]["line_start"]==sp[0]["line_end"]==6 and sp[0]["column_start"]==7 and sp[0]["column_end"]==31,"exact sole native diagnostic span")
    need("could not compile `tria-wasm`"in err.decode()and "due to 1 previous error"in err.decode()and
         not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no other Cargo failure")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=6,column=7,method="node_visibility_snapshot",
        message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))

def native_host(raw,err,rc,mode):
    need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actual selected native success")
    s=raw.decode();names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact selected native count")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",s,re.M))==1,"actual named native "+n)
    first,last=model();want=marked(first+last)
    parse=lambda kind:[dict(name=n,words=L(w))for n,w in re.findall(r"^R89_VISIBILITY_NATIVE_"+kind+r" ([^ ]+) words=(\[[^\n]*\])$",s,re.M)]
    controls=parse("CONTROL");packets=parse("PACKET")
    need(controls==want,"complete eleven existing independent native control rows")
    target=want+[dict(name="empty",words=[]),dict(name="deep",words=[127,1,126,1,0])]
    byname=lambda seq:sorted(seq,key=lambda x:x["name"])
    need(byname(packets)==(byname(target)if mode=="green"else []),"all13 actual current packet rows, exactly zero old")
    bounds=re.findall(r"^R89_VISIBILITY_NATIVE_BOUND wide_count=(\d+) first=(\[[^\n]*?\]) last=(\[[^\n]*?\])$",s,re.M)
    need(bounds==([("16384","[0, 0, 0, 1, 1]","[16383, 0, 0, 1, 1]")]if mode=="green"else []),"exact current hard wide boundary markers")
    expected=["R89_VISIBILITY_NATIVE old_getters=true ordered=true duplicate_names=true local_effective=true hidden_descendants=true masked_offscreen=true reparent_promote=true stale_retired=true next_id=true complete_rgba=true no_render=true"]
    if mode=="green":expected.extend([
        "R89_VISIBILITY_NATIVE full=true subtree=true external_ancestors_counted=true parent_id_zero=true ordered=true hidden_descendants=true mask_independent=true offcamera=true owned=true complete_rgba=true no_render=true",
        "R89_VISIBILITY_NATIVE local_toggle=true reparent_append=true same_parent_order=true promote_append=true prior_owned=true retired_denied=true fresh_id=true complete_rgba=true no_render=true",
        "R89_VISIBILITY_NATIVE denials=8 empty=true cap16384=true wide_bound=true deep_ancestor_budget=true registry_denials=4 sparse_scope=true next_id=true atomic=true complete_rgba=true"])
    marks=sorted(re.findall(r"^R89_VISIBILITY_NATIVE [^\n]+$",s,re.M));need(marks==sorted(expected),"all exact terminal native markers")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),
        controls=controls,packets=packets,bounds=[dict(count=int(n),first=L(f),last=L(l))for n,f,l in bounds],markers=marks,
        stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))

def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual genuine r188 one positive output")
    a,b=model()
    expected=dict(scope="r188 Object3D traverse, traverseVisible and traverseAncestors; ordinary authored hierarchy only",revision="188",
        rows=marked(a+b),subtreeLocalOnly=[3,5],leafAncestors=[3,1],noRenderer=True,noCapParityClaim=True,noSameParentOrderParityClaim=True)
    j=L(raw);need(j==expected,"all actual r188 authored reference rows and inherited restriction")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=j)

def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact pinned official tar")
    expected={"package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
              "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
              "package/src/core/Object3D.js":(44065,"14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7")}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as tar:
        found={}
        for n,(size,h)in expected.items():
            ms=[m for m in tar.getmembers()if m.name==n]
            need(len(ms)==1 and ms[0].isfile(),"exact official member "+n)
            b=tar.extractfile(ms[0]).read();need(M(b)==dict(bytes=size,sha256=h),"exact official source "+n)
            found[n]=M(b)
            if n=="package/package.json":need(L(b)["version"]=="0.188.0","official version")
    return dict(version="0.188.0",archive=M(raw),members=found)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--lane",choices=["native-compile","native-host","node","types","official","tar","pure"],required=True)
    p.add_argument("--mode",choices=["red","green"],default="red")
    for k in ("stdout","stderr","exit","prior","tar"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.lane=="pure":
        first,last=model();need(len(first)==6 and len(last)==5 and len(cases("red"))==len(cases("green"))==8,"literal inventory")
        result=dict(classification="pure_expected_only",gold=gold(),nativeControlRows=11,nativeDesiredRows=13,nodeExpected=[2,6],correctedExpected=[8,0])
    elif a.lane=="tar":result=verify_tar(a.tar.read_bytes())
    else:
        b,e,c=a.stdout.read_bytes(),a.stderr.read_bytes(),int(a.exit.read_text())
        if a.lane=="native-compile":result=native_compile(b,e,c)
        elif a.lane=="native-host":result=native_host(b,e,c,a.mode)
        elif a.lane=="node":
            need(not e,"actual Node stderr");result=node(b,c,a.mode,L(a.prior.read_bytes())if a.prior else None)
        elif a.lane=="types":need(not e,"actual TS stderr");result=types(b,c,a.mode)
        else:need(not e,"actual official stderr");result=official(b,c)
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
