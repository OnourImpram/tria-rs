#!/usr/bin/env python3
"""R37 proposed independent exact TAP/witness classifier (test-only draft).
Usage: python3 guard.py raw-tap.log original-exit.txt receipt.json
No package code, compiler or product runtime.
"""
import hashlib,json,re,sys
from pathlib import Path

ENTRIES=("base","asset-module")
CASES={
 "fractional cascades above four":("cascade_count",[4.75,64],[4,64,32]),
 "fractional texel resolution":("resolution",[2,32.75],[2,32,32]),
 "wrapped cascade count via short form":("cascade_count",[4294967298,64],[2,64,32]),
 "wrapped texel resolution":("resolution",[2,4294967360],[2,64,32]),
}
BEFORE={"cascade_count":3,"lambda":0.5,"resolution":48,"max_distance":20,
        "depth_bias":0.0009765625,"normal_bias":0.03125}

def need(ok,msg):
    if not ok: raise AssertionError(msg)

def classify(log,rc):
    lines=log.splitlines()
    # Each independent test must appear exactly once with its observed TAP outcome.
    tap=[(m.group(1),m.group(2))for line in lines
         if(m:=re.fullmatch(r"(ok|not ok) \d+ - (R37 .+)",line))]
    expected_positive={f"R37 {e}: valid sun shadow controls and native integral range errors"for e in ENTRIES}
    expected_target={f"R37 {e}: {n} rejects before u32 conversion"for e in ENTRIES for n in CASES}
    names={n for _,n in tap}
    need(len(tap)==len(names)==10 and names==expected_positive|expected_target,"exact ten TAP test outcomes")
    status={n:s for s,n in tap}
    need(all(status[n]=="ok"for n in expected_positive),"both actual native integral positive controls green")
    witnesses=[]
    for line in lines:
        prefix="# R37_CSM_INTEGER_WITNESS "
        if line.startswith(prefix):
            witnesses.append(json.loads(line.removeprefix(prefix)))
    wanted={(e,n)for e in ENTRIES for n in CASES}
    observed={(r["entry"],r["name"]):r for r in witnesses}
    need(len(witnesses)==len(observed)==8 and set(observed)==wanted,"exact eight actual target witness rows")
    modes=[]
    for (e,n),r in observed.items():
        field,provided,to=CASES[n]
        name=f"R37 {e}: {n} rejects before u32 conversion"
        need((r["field"],r["provided"],r["expectedAlias"])==(field,provided,to),"fixed actual numeric fixture "+name)
        need(r["frameBefore"]==1 and r["frameAfter"]==2 and type(r["originalPick"])is int and r["actualPick"]==r["originalPick"],"exact CPU frame/pick "+name)
        need(r["beforeCsm"]==BEFORE and [r["aliasCsm"][k]for k in ("cascade_count","resolution","max_distance")]==to,"actual canonical native baseline/alias values "+name)
        need(all(re.fullmatch(r"[a-f0-9]{64}",r[k])for k in ("sceneBefore","sceneAfter","sceneAlias","rgbaBefore","rgbaAfter"))and r["sceneBefore"]!=r["sceneAlias"]and r["rgbaBefore"]==r["rgbaAfter"],"actual scene/byte hash controls "+name)
        red=(r["rejected"]is False and r["errorName"]is None and r["errorMessage"]is None and r["returnedLights"]is True
             and r["rawCalls"]==1 and r["rawFirstPair"]==provided and r["sceneUnchanged"]is False
             and r["exactAliasState"]is True and r["afterCsm"]==r["aliasCsm"] and r["sceneAfter"]==r["sceneAlias"]
             and status[name]=="not ok")
        green=(r["rejected"]is True and r["returnedLights"]is False and r["rawCalls"]==0 and r["rawFirstPair"]is None
              and r["sceneUnchanged"]is True and r["exactAliasState"]is False and r["afterCsm"]==r["beforeCsm"]
              and r["sceneAfter"]==r["sceneBefore"] and status[name]=="ok"
              and isinstance(r["errorName"],str) and isinstance(r["errorMessage"],str)
              and re.search(r"integer|whole number",r["errorMessage"],re.I)
              and ("csm."+field in r["errorMessage"] or ("cascades"if field=="cascade_count"else"resolution")in r["errorMessage"]))
        need(red!=bool(green),"exact observed red or exact no-gap row "+name)
        if red:
            # Prevent a different failing assertion being treated as the
            # expected baseline failure. Tie the exact guard to this TAP block.
            start=next(i for i,line in enumerate(lines)if re.fullmatch(r"not ok \d+ - "+re.escape(name),line))
            end=next((i for i in range(start+1,len(lines))if re.match(r"^(ok|not ok) \d+ - |^# tests ",lines[i])),len(lines))
            block="\n".join(lines[start:end])
            need("R37_CSM_REJECTION_REQUIRED: "+n in block and re.search(r"expected:\s*true",block)and re.search(r"actual:\s*false",block),"precise old baseline target assertion "+name)
        modes.append("red"if red else"green")
    need(all(m==modes[0]for m in modes),"uniform exact both-module outcome")
    passed=modes[0]=="green"
    need(rc==(0 if passed else 1),"original Node exit")
    expected_summary={"tests":10,"pass":10 if passed else 2,"fail":0 if passed else 8,"cancelled":0,"skipped":0,"todo":0}
    for label,value in expected_summary.items():
        need([l for l in lines if l.startswith("# "+label+" ")]==[f"# {label} {value}"],"exact complete TAP summary "+label)
    return {"classification":"no_gap_observed"if passed else"confirmed_guarded_red",
            "classificationVerified":True,"targetPass":passed,"originalExit":rc,
            "actualEntries":2,"positiveTests":2,"targetTests":8,"tapSummary":expected_summary,
            "witnesses":witnesses}
def main(log_path,rc_path,receipt):
    raw=Path(log_path).read_bytes()
    out={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
    try:
        r=classify(raw.decode("utf8"),int(Path(rc_path).read_text().strip()))
        out.update(r,logSha256=hashlib.sha256(raw).hexdigest())
    except Exception as e:
        out["error"]=str(e)or type(e).__name__
    Path(receipt).write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
    return 0 if out["classificationVerified"]else 1

if __name__=="__main__":sys.exit(main(*sys.argv[1:]))
