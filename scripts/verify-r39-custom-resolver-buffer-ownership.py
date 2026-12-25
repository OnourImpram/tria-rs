#!/usr/bin/env python3
"""R39 custom FileResolver sidecar ownership diagnostic.
This guards actual CPU asset-entry observations; it does not infer a promise
of snapshot semantics from earlier documentation. No product runtime here.
Usage: guard.py raw.log original-exit.txt receipt.json or --self-test.
"""
import copy,hashlib,json,re,struct,sys
from pathlib import Path

NAMES=("left.bin","right.bin")
TESTS=(
 "R39 independently returned sidecars keep two actual triangle geometries",
 "R39 one recycled resolver scratch retains the first completed resource",
 "R39 ordinary disjoint subviews of one buffer retain both distinct geometries",
 "R39 recycled scratch aggregate budget rejects before adoption and preserves scene",
)
CASES=("independent","scratch","disjoint","budget")
SOURCE_BYTES=862
BOXES=[
 {"min":[-1.25,-.5,0],"max":[-.25,.5,0],"center":[-.75,0,0],"size":[1,1,0]},
 {"min":[.25,-.5,0],"max":[1.25,.5,0],"center":[.75,0,0],"size":[1,1,0]},
]
HASHES=[hashlib.sha256(struct.pack("<9f",*v)).hexdigest()for v in (
 (-1.25,-.5,0,-.25,-.5,0,-.75,.5,0),
 (.25,-.5,0,1.25,-.5,0,.75,.5,0),
)]
RED=[255,0,0,255];BLACK=[0,0,0,255];GREEN=[0,255,0,255]
def progress(phase,n,completed,total,uri=None):
    return {"phase":phase,"sourceBytes":SOURCE_BYTES,"dependencyBytes":n,"resourcesCompleted":completed,"resourcesTotal":total,**({"uri":uri}if uri is not None else{})}
PROGRESS=[progress("source",0,0,0),progress("dependencies",0,0,2),progress("dependencies",36,0,2,NAMES[0]),
          progress("dependencies",36,1,2,NAMES[0]),progress("dependencies",72,1,2,NAMES[1]),
          progress("dependencies",72,2,2,NAMES[1]),progress("import",72,2,2)]

def need(v,why):
    if not v:raise AssertionError(why)
def ishash(v):return isinstance(v,str)and re.fullmatch(r"[0-9a-f]{64}",v) is not None
def integer(v):return type(v)is int and v>=0
def names(v):return isinstance(v,list)and all(integer(n)for n in v)and len(set(v))==len(v)
def returned(mode):
    offsets={"independent":[0,0],"scratch":[4,4],"disjoint":[4,44]}[mode]
    return [{"uri":n,"bytes":36,"sha256":h,"offset":o}for n,h,o in zip(NAMES,HASHES,offsets)]
def observe(v,ids,frame,budget=False):
    need(set(v)=={"rgba","scene","frame","nodes","picks","pixels","centerPixel","corner","rgbaBytes","nonblank"},"exact actual observation schema")
    need(ishash(v["rgba"])and ishash(v["scene"]),"actual rendered/scene hashes")
    need(v["frame"]==frame and names(v["nodes"])and len(v["nodes"])==(1 if budget else 3),"actual frame and scene cardinality")
    need(all(i in v["nodes"]for i in ids),"actual known node IDs")
    need(v["rgbaBytes"]==96*64*4 and v["corner"]==BLACK and integer(v["nonblank"])and 0<v["nonblank"]<96*64,"actual nonempty opaque RGBA")
    need(isinstance(v["picks"],list)and len(v["picks"])==2 and all(i is None or i in v["nodes"]for i in v["picks"]),"actual pick IDs")
    need(len(v["pixels"])==2 and all(len(c)==4 and all(integer(x)and x<=255 for x in c)and c[3]==255 for c in v["pixels"]),"actual sample pixels")
    need(v["centerPixel"]==(GREEN if budget else BLACK),"center witness")
def admitted(row,mode):
    need(set(row)=={"mode","sourceBytes","returnedHashes","returned","calls","progress","raw","ids","bounds","observed","guardBytesIntact"},"exact admitted witness schema")
    need(row["mode"]==mode and row["sourceBytes"]==SOURCE_BYTES and row["guardBytesIntact"]is True,"correct ordinary bounded fixture")
    need(row["returnedHashes"]==HASHES and row["returned"]==returned(mode)and row["calls"]==list(NAMES)and row["progress"]==PROGRESS,"literal sidecars, distinct bytes at both returns, completion-before-reuse and exact 72-byte progress")
    raw=row["raw"]
    need(set(raw)=={"hashes","lengths","offsets","sameBacking"}and raw["lengths"]==[36,36]and len(raw["hashes"])==2 and all(ishash(v)for v in raw["hashes"])and len(raw["offsets"])==2 and all(integer(x)for x in raw["offsets"])and type(raw["sameBacking"])is bool,"actual live raw map witness")
    ids=row["ids"];need(names(ids)and len(ids)==2,"two independent named triangle nodes")
    observe(row["observed"],ids,1)
    need(len(row["bounds"])==2,"actual world bounds")
def distinct(row):
    need(row["raw"]["hashes"]==HASHES and row["bounds"]==BOXES and row["observed"]["picks"]==row["ids"] and row["observed"]["pixels"]==[RED,RED],"two actual distinct retained geometries and visible/pick controls")
    need(row["observed"]["nonblank"]>100,"non-vacuous two visible triangles")
def positive_budget(row):
    need(set(row)=={"case","calls","returned","progress","rawAttempts","error","before","after","center","guardBytesIntact"},"budget witness")
    need(row["calls"]==list(NAMES)and row["returned"]==returned("scratch")and row["progress"]==PROGRESS[:4]and row["rawAttempts"]==0 and row["guardBytesIntact"]is True,"actual budget rejection before native adoption")
    need(row["error"]=={"name":"RangeError","message":"asset dependency byte limit exceeded"},"expected aggregate budget error, no fallback")
    center=row["center"];need(isinstance(center,list)and len(center)==2 and integer(center[0])and center[0]==center[1],"actual retained prior node")
    observe(row["before"],[center[0]],1,True);observe(row["after"],[center[0]],2,True)
    need({**row["after"],"frame":1}==row["before"],"entire actual prior scene and pixel state unchanged")
def classify(log,rc):
    lines=log.splitlines()
    need(sum(l=="TAP version 13"for l in lines)==1,"exact TAP runner")
    rows=[(m[1],int(m[2]),m[3])for l in lines if(m:=re.fullmatch(r"(ok|not ok) (\d+) - (R39 .+)",l))]
    need([x[1]for x in rows]==[1,2,3,4]and [x[2]for x in rows]==list(TESTS),"exact four tests in order")
    need(rows[0][0]==rows[2][0]==rows[3][0]=="ok","three actual positive controls passed")
    need(lines.count("1..4")==1,"exact TAP plan")
    prefix="# R39_RESOLVER_OWNERSHIP_WITNESS "
    witnesses=[json.loads(l[len(prefix):])for l in lines if l.startswith(prefix)]
    need([v["case"]for v in witnesses]==list(CASES),"one exact witness for each case")
    a,t,d,b=witnesses
    need(set(a)=={"case","value"}and set(t)==set(d)=={"case","reference","target"},"exact case schemas")
    reference=a["value"]
    admitted(reference,"independent");distinct(reference)
    for control,mode in ((t,"scratch"),(d,"disjoint")):
        admitted(control["reference"],"independent");distinct(control["reference"])
        need(control["reference"]==reference,"repeat independent real reference")
        admitted(control["target"],mode)
        need(control["target"]["ids"]==reference["ids"]and control["target"]["observed"]["nodes"]==reference["observed"]["nodes"],"same actual node identities across fresh engines")
    distinct(d["target"])
    need(d["target"]["observed"]==reference["observed"],"ordinary disjoint subview positive equality")
    positive_budget(b)
    target=t["target"];raw=target["raw"];obs=target["observed"];refobs=reference["observed"]
    green=rows[1][0]=="ok"and rc==0 and raw["hashes"]==HASHES and target["bounds"]==BOXES and obs==refobs
    red=rows[1][0]=="not ok"and rc==1 and raw["hashes"]==[HASHES[1],HASHES[1]]and raw["offsets"]==[4,4]and raw["sameBacking"]is True and target["bounds"]==[BOXES[1],BOXES[1]]and obs["picks"][0]is None and obs["picks"][1]in target["ids"]and obs["pixels"]==[BLACK,RED]and 0<obs["nonblank"]<refobs["nonblank"]and obs["rgba"]!=refobs["rgba"]and obs["scene"]!=refobs["scene"]
    need(green!=red,"exact prior alias with real wrong geometry/pick/pixel or exact snapshot no-gap")
    if red:
        start=next(i for i,l in enumerate(lines)if l=="not ok 2 - "+TESTS[1])
        end=next((i for i in range(start+1,len(lines))if re.match(r"^(?:not )?ok \d+ - |^# Subtest:",lines[i])),len(lines))
        block="\n".join(lines[start:end])
        need("R39_RESOLVER_SNAPSHOT_REQUIRED: first completed resource"in block and all(h in block for h in HASHES)and re.search(r"(?m)^  code: ['\"]?ERR_ASSERTION",block)and re.search(r"(?m)^  operator: ['\"]?deepStrictEqual",block),"exact intended assertion, not setup or unexpected importer error")
    summary={"tests":4,"suites":0,"pass":4 if green else 3,"fail":0 if green else 1,"cancelled":0,"skipped":0,"todo":0}
    for k,v in summary.items():
        need([l for l in lines if l.startswith("# "+k+" ")]==[f"# {k} {v}"],"exact TAP summary "+k)
    return {"classification":"no_gap_observed"if green else"confirmed_guarded_red","classificationVerified":True,"targetPass":green,"originalExit":rc,
            "contractQualification":"Observable custom resolver returned-buffer ownership behavior; no previously explicit snapshot guarantee, no unsafe native pointer, security or runtime failure claim.",
            "actualPositiveTests":3,"actualTargetTests":1,"tapSummary":summary,"fixtureSourceBytes":SOURCE_BYTES,"returnedBytesTotal":72,"fixtureHashes":HASHES,"witnesses":witnesses}
def self_test():
    # Synthetic classifier branch coverage only: these fake hashes/rows are
    # never presented as a real Tria or native geometry execution.
    h=lambda s:hashlib.sha256(s.encode()).hexdigest()
    ids=[1,2]
    obs={"rgba":h("reference rgba"),"scene":h("reference scene"),"frame":1,"nodes":[0,*ids],
         "picks":ids,"pixels":[RED,RED],"centerPixel":BLACK,"corner":BLACK,"rgbaBytes":24576,"nonblank":256}
    def val(mode):
        return {"mode":mode,"sourceBytes":SOURCE_BYTES,"returnedHashes":HASHES,"returned":returned(mode),"calls":list(NAMES),"progress":PROGRESS,
                "raw":{"hashes":HASHES,"lengths":[36,36],"offsets":[0,0],"sameBacking":False},"ids":ids,"bounds":BOXES,"observed":obs,"guardBytesIntact":True}
    ref=val("independent");scratch=val("scratch");disjoint=val("disjoint")
    budget_obs={**obs,"rgba":h("budget rgba"),"scene":h("budget scene"),"nodes":[0],"picks":[None,None],"pixels":[BLACK,BLACK],"centerPixel":GREEN,"nonblank":40}
    budget={"case":"budget","calls":list(NAMES),"returned":returned("scratch"),"progress":PROGRESS[:4],"rawAttempts":0,
            "error":{"name":"RangeError","message":"asset dependency byte limit exceeded"},"before":budget_obs,"after":{**budget_obs,"frame":2},"center":[0,0],"guardBytesIntact":True}
    good=[{"case":"independent","value":ref},{"case":"scratch","reference":ref,"target":scratch},
          {"case":"disjoint","reference":ref,"target":disjoint},budget]
    bad=copy.deepcopy(good)
    alias=bad[1]["target"];alias["raw"]={"hashes":[HASHES[1]]*2,"lengths":[36,36],"offsets":[4,4],"sameBacking":True}
    alias["bounds"]=[BOXES[1]]*2;alias["observed"]={**obs,"rgba":h("alias rgba"),"scene":h("alias scene"),"picks":[None,2],"pixels":[BLACK,RED],"nonblank":128}
    def tap(w,red=False,marker=True):
        out=["TAP version 13",*["# R39_RESOLVER_OWNERSHIP_WITNESS "+json.dumps(v,separators=(",",":"))for v in w]]
        for i,name in enumerate(TESTS,1):
            out.append(("# Subtest: "+name))
            out.append(("not ok"if red and i==2 else"ok")+f" {i} - "+name)
            if red and i==2:
                out.extend(["  error: |-","    R39_RESOLVER_SNAPSHOT_REQUIRED: first completed resource"if marker else"    unrelated error",
                            "  code: 'ERR_ASSERTION'","  operator: 'deepStrictEqual'","  expected: "+HASHES[0],"  actual: "+HASHES[1]])
        out += ["1..4","# tests 4","# suites 0",f"# pass {3 if red else 4}",f"# fail {1 if red else 0}","# cancelled 0","# skipped 0","# todo 0"]
        return "\n".join(out)+"\n"
    need(classify(tap(good),0)["classification"]=="no_gap_observed","synthetic green")
    need(classify(tap(bad,True),1)["classification"]=="confirmed_guarded_red","synthetic guarded red")
    negative=[]
    def reject(log,rc,why):
        try:classify(log,rc)
        except Exception:negative.append(why)
        else:raise AssertionError("accepted wrong "+why)
    reject(tap(good),1,"wrong exit")
    reject(tap(bad,True),2,"inconclusive exit")
    reject(tap(bad,True,False),1,"unrelated target assertion")
    reject(tap(good[:-1]),0,"missing witness")
    reject(tap(good+[good[0]]),0,"extra witness")
    reject(tap(good).replace("# pass 4","# pass 3"),0,"wrong count")
    reject(tap(good).replace("# skipped 0","# skipped 1"),0,"skipped control")
    for label,change in [
      ("bad source/returned length",lambda w:w[0]["value"]["returned"][0].update(bytes=35)),
      ("first not completed",lambda w:w[1]["target"]["progress"][3].update(resourcesCompleted=0)),
      ("out-of-order URI",lambda w:w[1]["target"].update(calls=list(reversed(NAMES)))),
      ("wrong second hash",lambda w:w[1]["target"]["raw"].update(hashes=[HASHES[1],HASHES[0]])),
      ("hidden prior",lambda w:w[0]["value"]["observed"].update(nonblank=0)),
      ("false aliased pick",lambda w:w[1]["target"]["observed"].update(picks=[1,2])),
      ("wild alias bounds",lambda w:w[1]["target"].update(bounds=[BOXES[0],BOXES[1]])),
      ("not a backing alias",lambda w:w[1]["target"]["raw"].update(sameBacking=False)),
      ("healthy scene changed",lambda w:w[3]["after"].update(scene=h("unexpected change"))),
      ("native adoption on budget reject",lambda w:w[3].update(rawAttempts=1)),
      ("wrong progress total",lambda w:w[2]["target"]["progress"][-1].update(dependencyBytes=36)),
      ("guard bytes changed",lambda w:w[1]["target"].update(guardBytesIntact=False)),
    ]:
        w=json.loads(json.dumps(bad));change(w);reject(tap(w,True),1,label)
    print(json.dumps({"scope":"pure synthetic guard only, no Tria runtime","positiveBranches":2,"rejectedControls":negative},indent=2))
def main():
    if sys.argv[1:]==["--self-test"]:self_test();return 0
    lp,ep,rp=map(Path,sys.argv[1:])
    out={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
    try:
        raw=lp.read_bytes();out.update(classify(raw.decode(),int(ep.read_text())),logSha256=hashlib.sha256(raw).hexdigest())
    except Exception as e:out["error"]=str(e)or type(e).__name__
    rp.write_text(json.dumps(out,indent=2)+"\n");print(json.dumps(out,indent=2))
    return 0 if out["classificationVerified"]else 1
if __name__=="__main__":sys.exit(main())
