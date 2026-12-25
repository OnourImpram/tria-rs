#!/usr/bin/env python3
"""R38 draft: strict actual legacy texture owner TAP/witness classifier.
Usage: python3 guard.py actual.log exit.txt receipt.json
No product/runtime execution in the classifier.
"""
import hashlib,json,re,sys
from pathlib import Path

ENTRIES=("base","asset-module")
PHASES=("already-disposed","during-fetch","during-decode")
COUNTS={
 "already-disposed":{"fetches":0,"bodyReads":0,"decodes":0,"dataReads":0,"rawAttempts":0,"closes":0},
 "during-fetch":{"fetches":1,"bodyReads":1,"decodes":0,"dataReads":0,"rawAttempts":0,"closes":0},
 "during-decode":{"fetches":1,"bodyReads":1,"decodes":1,"dataReads":0,"rawAttempts":0,"closes":1},
}
OLD_COUNTS={"fetches":1,"bodyReads":1,"decodes":1,"dataReads":1,"rawAttempts":1,"closes":1}
OLD_EVENTS={
 "already-disposed":["owner-dispose","fetch","body-read","decode-enter","pixels-read","raw-upload-blocked","bitmap-close"],
 "during-fetch":["fetch","owner-dispose","body-read","decode-enter","pixels-read","raw-upload-blocked","bitmap-close"],
 "during-decode":["fetch","body-read","decode-enter","owner-dispose","bitmap-deliver","pixels-read","raw-upload-blocked","bitmap-close"],
}
GREEN_EVENTS={
 "already-disposed":["owner-dispose"],
 "during-fetch":["fetch","owner-dispose","body-read"],
 "during-decode":["fetch","body-read","decode-enter","owner-dispose","bitmap-deliver","bitmap-close"],
}
FETCH={"argc":1,"initUndefined":True}

def need(ok,why):
    if not ok:raise AssertionError(why)
def classify(log,rc):
    lines=log.splitlines()
    tap=[(m.group(1),m.group(2))for line in lines if(m:=re.fullmatch(r"(ok|not ok) \d+ - (R38 .+)",line))]
    pos={f"R38 {e}: live legacy texture transport and exact blue pixel"for e in ENTRIES}
    dest={f"R38 {e}: legacy texture {p} rejects before stale upload"for e in ENTRIES for p in PHASES}
    names={n for _,n in tap}
    need(len(tap)==len(names)==8 and names==pos|dest,"exact positive and target TAP inventory")
    status={n:s for s,n in tap}
    need(all(status[n]=="ok"for n in pos),"actual independent live controls pass")
    prefix="# R38_LEGACY_TEXTURE_OWNER_WITNESS "
    rows=[json.loads(l.removeprefix(prefix))for l in lines if l.startswith(prefix)]
    keyed={(r["entry"],r["phase"]):r for r in rows}
    need(len(rows)==len(keyed)==6 and set(keyed)=={(e,p)for e in ENTRIES for p in PHASES},"exact six target witnesses")
    modes=[]
    for (entry,phase),row in keyed.items():
        name=f"R38 {entry}: legacy texture {phase} rejects before stale upload"
        need(row["resultOk"]is False and row["nativeForwarded"]==0 and row["liveUploadControl"]is True and row["targetInitialPixel"]==[255,0,0,255],"safe target and real independent owner "+name)
        need(row["healthyFrames"]==[1,2]and type(row["healthyPickBefore"])is int and row["healthyPickAfter"]==row["healthyPickBefore"],"actual independent lifecycle frame/pick "+name)
        for x,y in (("healthyBefore","healthyAfter"),("healthySceneBefore","healthySceneAfter")):
            need(re.fullmatch(r"[0-9a-f]{64}",row[x])and row[x]==row[y],"surviving exact RGBA/scene "+name)
        red=(row["interceptedSentinel"]is True and row["errorName"]=="Error"and row["errorMessage"]=="R38 stale legacy upload blocked before native glue"
             and row["counts"]==OLD_COUNTS and row["fetchArgs"]==[FETCH]and row["events"]==OLD_EVENTS[phase]and status[name]=="not ok")
        green=(row["interceptedSentinel"]is False and row["errorName"]=="Error"and row["errorMessage"]=="TriaEngine has been disposed"
               and row["counts"]==COUNTS[phase]and row["fetchArgs"]==[FETCH]*COUNTS[phase]["fetches"]and row["events"]==GREEN_EVENTS[phase]and status[name]=="ok")
        need(red!=green,"exact old blocked attempt or corrected admission "+name)
        if red:
            start=next(i for i,l in enumerate(lines)if re.fullmatch(r"not ok \d+ - "+re.escape(name),l))
            end=next((i for i in range(start+1,len(lines))if re.match(r"^(ok|not ok) \d+ - |^# tests ",lines[i])),len(lines))
            block="\n".join(lines[start:end])
            need("R38_LEGACY_OWNER_GUARD_REQUIRED: "+phase in block and re.search(r"expected:\s*0",block)and re.search(r"actual:\s*1",block),"exact expected stale-blocked target assertion "+name)
        modes.append("red"if red else"green")
    need(all(m==modes[0]for m in modes),"uniform exact both-entry outcome")
    passed=modes[0]=="green"
    need(rc==(0 if passed else 1),"original Node exit")
    summary={"tests":8,"pass":8 if passed else 2,"fail":0 if passed else 6,"cancelled":0,"skipped":0,"todo":0}
    for key,value in summary.items():
        need([v for v in lines if v.startswith("# "+key+" ")]==[f"# {key} {value}"],"exact TAP summary "+key)
    return {"classification":"no_gap_observed"if passed else"confirmed_guarded_red","classificationVerified":True,"targetPass":passed,"originalExit":rc,
        "actualEntries":2,"actualPositiveTests":2,"actualTargetTests":6,"tapSummary":summary,"witnesses":rows}
def main(log_path,rc_path,receipt):
    raw=Path(log_path).read_bytes();out={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
    try:out.update(classify(raw.decode("utf8"),int(Path(rc_path).read_text().strip())),logSha256=hashlib.sha256(raw).hexdigest())
    except Exception as exc:out["error"]=str(exc)or type(exc).__name__
    Path(receipt).write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
    return 0 if out["classificationVerified"]else 1
if __name__=="__main__":sys.exit(main(*sys.argv[1:]))
