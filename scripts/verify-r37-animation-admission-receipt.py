#!/usr/bin/env python3
"""Independent R37 admission diagnostic raw Node-TAP classifier.
No module import, browser, GPU or stale pointer invocation in this parser.
Workflow independently pins exact Node test source and installed package.
"""
import hashlib,json,re,sys
from pathlib import Path

TEST_SHA="0b9d063f8b347efeb4698ceaea8c5b09acdb5e734587f5bc48fa2cecefbbe0de"
CASES=[("engine","cpu",False),("engine","cpu",True),
       ("engine","asset-module",False),("engine","asset-module",True),
       ("renderer","asset-module",False),("renderer","asset-module",True)]
NAMES=[f"disposed {entry} engine animate admission {'hidden'if hidden else'visible'}" if owner=="engine"
       else f"already freed SDK GPU renderer animate admission {'hidden'if hidden else'visible'}"
       for owner,entry,hidden in CASES]+["structural custom already-freed renderer keeps next-frame polling"]
KEYS=("listeners","frames","added","removed","requested","canceled")
COUNTERS=KEYS[2:]
DEAD_ERROR={"name":"Error","message":"TriaEngine has been disposed"}
def need(value,msg):
    if not value:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def snapshot(r):
    need(set(r)==set(KEYS)|{"hidden"}and type(r["hidden"]) is bool,"exact scheduler snapshot keys")
    need(all(type(r[k]) is int and 0<=r[k]<1000 for k in KEYS),"bounded exact scheduler counters")
    need(r["added"]-r["removed"]==r["listeners"],"listener registration conservation")
    need(r["requested"]>=r["canceled"]+r["frames"],"RAF request/control conservation")
    return r
def active(r):return r["listeners"],r["frames"]
def monotonic(a,b):
    need(all(a[k]<=b[k]for k in COUNTERS),"nondecreasing scheduler control counters")
def red_delta(a,b,hidden):
    return active(b)==(a["listeners"]+1,a["frames"]+(not hidden)) and a["hidden"]==b["hidden"] and (
      b["added"]-a["added"],b["removed"]-a["removed"],b["requested"]-a["requested"],b["canceled"]-a["canceled"])==(1,0,0 if hidden else 1,0)
def stopped_delta(a,b):
    diff=[b[k]-a[k]for k in COUNTERS]
    return active(a)==active(b) and a["hidden"]==b["hidden"] and diff[0]==diff[1]and diff[2]==diff[3]and diff[0]in(0,1)and diff[2]in(0,1)

def row_guard(r,want):
    need((r["owner"],r["entry"],r["hidden"])==want and r["schema"]==1,"exact ordered case identity")
    need(r["controlsPass"] is True and type(r["hidden"])is bool and r["initialPixels"]==64,"complete real module/initial actual CPU buffer guard")
    owner,entry,hidden=want
    a,b,c,d,e=[snapshot(r[k])for k in ("before","afterAdmission","afterRepeatedDisposal","afterVisibleTick","final")]
    for x,y in zip((a,b,c,d),(b,c,d,e),strict=True):monotonic(x,y)
    need(a["hidden"] is hidden and active(a)==(1,0 if hidden else 1) and b==c,"initial independent active resources and repeated disposal")
    need(d["hidden"] is False and active(d)==(1,1)and e["hidden"] is False and active(e)==(0,0),"visibility recovery and complete cleanup")
    need(r["healthyBefore"]==1 and r["healthyAfter"]==2 and r["targetCalls"]==0,"independent live owner continues; no user callback on dead admission")
    native={"contextCalls":0,"staleUpdateCalls":0}if owner=="engine"else{"oldDraws":1,"oldFrees":1,"replacementDraws":1,"replacementFrees":0,"oldState":"freed","replacementState":"ready"}
    need(r["nativeAfterAdmission"]==r["nativeAfterTick"]==native,"no stale raw entry and independent replacement control")
    v=r["result"];kind=v["kind"]
    need((kind=="error"and set(v)=={"kind","error"}and r["runningAfterTick"]is None)or
         (kind=="loop"and set(v)=={"kind","running"}and type(v["running"])is bool and r["runningAfterTick"]is False),"exact admission result and after tick")
    if kind=="loop"and v["running"]is True and red_delta(a,b,hidden):out="confirmed_guarded_red"
    elif owner=="engine"and kind=="error"and v["error"]==DEAD_ERROR and a==b:out="no_gap_observed"
    elif owner=="renderer"and kind=="loop"and v["running"]is False and stopped_delta(a,b):out="no_gap_observed"
    else:raise ValueError("inconclusive admission outcome "+str(want))
    need(r["classification"]==out,"independently reconstructed exact target classification")
    return out

def custom_guard(r):
    need(r["schema"]==1 and r["verified"]is True,"complete custom control")
    a,b,c=[snapshot(r[k])for k in ("before","admission","final")]
    need(a["hidden"]is True and active(a)==(1,0)and red_delta(a,b,True),"custom pre-freed structural renderer still registered/polled, not SDK-known")
    need((r["reads"],r["calls"],r["draws"],r["healthyCalls"])==(1,0,0,2),"custom next-frame poll, no render/callback, independent healthy")
    monotonic(b,c);need(c["hidden"]is False and active(c)==(0,0),"custom and independent cleanup")
def classify(log,rc):
    lines=log.splitlines()
    rows=[json.loads(x.removeprefix("# R37_ANIMATION_ADMISSION "))for x in lines if x.startswith("# R37_ANIMATION_ADMISSION ")]
    controls=[json.loads(x.removeprefix("# R37_CUSTOM_CONTROL "))for x in lines if x.startswith("# R37_CUSTOM_CONTROL ")]
    need(len(rows)==6 and len(controls)==1,"all six exact target and one custom controls completed")
    states=[row_guard(r,k)for r,k in zip(rows,CASES,strict=True)]
    custom_guard(controls[0])
    outcomes=[]
    for line in lines:
        m=re.fullmatch(r"(ok|not ok) (\d+) - (.+)",line)
        if m:outcomes.append((m[1],int(m[2]),m[3]))
    need(len(outcomes)==7 and [p[1]for p in outcomes]==list(range(1,8))and [p[2]for p in outcomes]==NAMES,"exact seven named Node tests")
    need(lines.count("# tests 7")==1 and all(lines.count("# "+k+" 0")==1 for k in ("cancelled","skipped","todo")),"exact complete test aggregate")
    if all(s=="confirmed_guarded_red"for s in states):
        out="confirmed_guarded_red";passed=False
        need(rc==1 and [x[0]for x in outcomes]==["not ok"]*6+["ok"]and lines.count("# pass 1")==lines.count("# fail 6")==1,"specific exact six assertion failures only")
    elif all(s=="no_gap_observed"for s in states):
        out="no_gap_observed";passed=True
        need(rc==0 and [x[0]for x in outcomes]==["ok"]*7 and lines.count("# pass 7")==lines.count("# fail 0")==1,"exact all seven tests passed")
    else:raise ValueError("mixed target outcomes")
    return {"schema":1,"classification":out,"classificationVerified":True,"targetPass":passed,"originalExit":rc,
            "actualModuleAdmissionCases":6,"actualControlledSchedulerCases":6,"structuralCustomControl":True,
            "targetRows":rows,"customControl":controls[0],"scope":"Actual CPU and GPU-asset WASM engine owners; controlled JS DOM/RAF and intercepted GPU native factory only. No real native GPU/browser visibility claim."}

def main():
    log,exitfile,receipt,testsrc=map(Path,sys.argv[1:])
    out={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
    try:
        need(sha(testsrc.read_bytes())==TEST_SHA,"exact immutable original test fixture source")
        raw=log.read_bytes()
        out=classify(raw.decode(),int(exitfile.read_text().strip()))
        out["testSha256"]=TEST_SHA;out["logSha256"]=sha(raw)
    except Exception as exc:out["validationError"]=str(exc)or type(exc).__name__
    receipt.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2));return 0 if out["classificationVerified"]else 1
if __name__=="__main__":sys.exit(main())
