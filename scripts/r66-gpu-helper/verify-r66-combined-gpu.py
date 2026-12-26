#!/usr/bin/env python3
"""Fail-closed current R66 join; prior historical comparisons remain separate."""
import argparse,hashlib,json
from pathlib import Path
REG=dict(passed=97,ignored=144,testBinaries=63)
H=lambda b:hashlib.sha256(b).hexdigest()
def need(x,m):
    if not x:raise AssertionError(m)
def obj(p):return json.loads(p.read_bytes())
def status(p):return p.read_text().strip()
def exits(root,names):
    values={p.stem:status(p) for p in root.glob("*.exit")}
    need(set(values)==set(names),"exact selected exit inventory at "+str(root))
    return values
def raw(root,expected,n,bytes_per_file):
    files=list(root.iterdir())
    need(len(files)==n and all(p.is_file() and not p.is_symlink() and p.suffix==".rgba" for p in files),"complete native raw paths at "+str(root))
    got={p.name:dict(bytes=len(b),sha256=H(b)) for p in files for b in [p.read_bytes()]}
    need(got==expected and all(x["bytes"]==bytes_per_file for x in got.values()),"actual rehash matches primary at "+str(root))
    return H(json.dumps(got,sort_keys=True,separators=(",",":")).encode())
def main(root):
    need(status(root/"source-check.status")=="0","exact current input hash check")
    for n in ("r63","r64","r65","r66"):
        need(status(root/(n+"-wrapper.status"))=="0","required actual wrapper "+n)
    p=root/"r63-retained";prior=obj(p/"combined-verified.json")
    need(prior["verified"] is True and prior["regularGpu"]==REG and
         (prior["allActualRawFiles"],prior["selectedActualExitsBeforeJoin"])==(2083,54),"complete prior actual R63 through R58 receipts")
    px=list(p.rglob("*.exit"))
    need(len(px)==55 and all(status(x)=="0" for x in px),"all55 exact prior actual selected exits")
    need((p/"terminal.txt").read_bytes()==b"R63_COMBINED_GPU_FAILURES 0\n","prior actual terminal")
    diagnostic_rc=status(root/"r63-accepted-current-diagnostic.status")
    diag=obj(root/"r63-accepted-current-diagnostic.json")
    need(diagnostic_rc in ("0","2") and bool(diag["verified"])==(diagnostic_rc=="0") and diag["rawCount"]==423 and
         {k:x["rawCount"] for k,x in diag["maps"].items()}=={"hdr":194,"froxel":85,"taa":144},"preserve complete separate prior historical diagnostic")

    r64=root/"r64-retained"
    required=("pure","actual","guard","retain-accepted-whole-map","prior-post","prior-parity","naga-webgl2","prior-guard")
    ec=exits(r64,(*required,"retain-current","historical-old-new-diagnostic"))
    need(all(ec[k]=="0" for k in required),"all eight required actual retained SSAO/post exits")
    v=obj(r64/"verified.json");m=obj(r64/"accepted-whole-map.json")
    need(v["verified"] is True and v["classification"]=="green" and v["rawFiles"]==v["rowCount"]==36 and v["redModes"]==0,
         "retained SSAO actual primary")
    d64=raw(r64/"raw",v["raw"],36,65536)
    need(m["verified"] is True and m["exactFullMap"] is True and m["rawCount"]==36 and
         m["matchedWholeMap"] in (["accepted_r64"],["observed_r65"]) and
         m["guardSha256"]==H((r64/"verified.json").read_bytes()),"exact single previously admitted full map")
    old=obj(r64/"current-parity.json")
    exact=m["matchedWholeMap"]==["accepted_r64"]
    need(ec["retain-current"]==("0" if exact else "2") and bool(old["verified"])==exact and
         old["rawCount"]==36 and old["exactCount"]==(36 if exact else 30),"original historical single-map diagnostic not rewritten")
    hist=obj(r64/"old-new-diagnostic.json")
    need(ec["historical-old-new-diagnostic"] in ("0","1") and bool(hist["verified"])==(ec["historical-old-new-diagnostic"]=="0") and
         hist["scope"]=="gpu" and hist["oldRawFiles"]==hist["currentRawFiles"]==36 and len(hist["results"])==36,
         "full historical old-new diagnostic retained, never consumed as current map gate")
    pp=obj(r64/"prior-verified.json")
    need(pp["verified"] is True and pp["postActualCases"]==pp["postPngCount"]==51 and
         pp["parityActualScenes"]==31 and pp["parityPngCount"]==62 and len(pp["wgslValidated"])==6 and
         pp["wgslValidated"]["clustered_pbr_v5.wgsl"]=="60420" and len(pp["es300Entries"])==24 and
         pp["fullModule1xDiagnosticGlslBytes"]==8282,"all prior independently decoded post/parity/native WGSL/ES300 scope")

    r65=root/"r65-retained"
    ec65=exits(r65,("arithmetic","analytic","gpu","guard","historical-parity"))
    need(set(ec65.values())=={"0"},"all five retained R65 focused strict exits")
    v65=obj(r65/"guard.json");p65=obj(r65/"parity.json")
    need(v65["verified"] is True and v65["phase"]=="corrected" and
         (v65["native_rows"],v65["targets"],v65["controls"],v65["exact_omissions"],v65["raw_count"],v65["raw_bytes"])==(66,42,24,0,264,264*257*257*4),"all R65 actual retained jitter controls")
    d65=raw(r65/"raw",v65["raw"],264,257*257*4)
    need(p65["exact_historical_parity"] is True and p65["verified_changed_count"]==84 and p65["verified_retained_count"]==180 and
         not p65["unexpected"] and p65["correctedGuardSha256"]==H((r65/"guard.json").read_bytes()),"exact retained R65 historical change inventory")

    r66=root/"r66-current"
    ec66=exits(r66,("analytic","cpu","gpu","guard","parity"))
    need(set(ec66.values())=={"0"},"all five R66 current focused strict exits")
    v66=obj(r66/"verified.json");p66=obj(r66/"parity.json")
    need(v66["verified"] is True and v66["phase"]=="corrected" and
         (v66["analyticRows"],v66["cpuRows"],v66["gpuRows"],v66["gpuTargetRows"],v66["gpuControls"],v66["gpuRedRows"],v66["rawCount"])==
         (16,16,48,24,24,0,384),"complete genuine corrected R66 finite punctual scope")
    cpu={n:x for n,x in v66["raw"].items() if n.startswith("cpu-")};gpu={n:x for n,x in v66["raw"].items() if not n.startswith("cpu-")}
    d66c=raw(r66/"cpu-raw",cpu,96,257*257*4);d66g=raw(r66/"gpu-raw",gpu,288,257*257*4)
    need(p66["verified"] is True and p66["rawCount"]==384 and p66["changedCount"]==72 and p66["retainedCount"]==312 and
         not p66["unexpected"] and not p66["missingExpected"] and p66["correctedGuardSha256"]==H((r66/"verified.json").read_bytes()) and
         p66["originalV2ProviderFailurePreserved"] is True,"exact current R66 72->old cold /312 retained")

    # Current artifact has all 75 selected raw exit receipts before this join.
    need(len(list(root.rglob("*.exit")))==75,"exact cumulative selected exit inventory before final join")
    return dict(verified=True,regularGpu=REG,priorNativeRaw=2083,retainedR64Raw=36,retainedR65Raw=264,
                currentR66Raw=384,allActualNativeRawFiles=2767,retainedPriorPng=113,selectedExitsBeforeJoin=75,
                originalR63HistoricalDiagnosticExit=int(diagnostic_rc),
                originalR64SingleMapDiagnosticExit=int(ec["retain-current"]),
                originalR64OldNewDiagnosticExit=int(ec["historical-old-new-diagnostic"]),
                currentR64AcceptedWholeMap=m["matchedWholeMap"],currentR65Changed=84,currentR65Retained=180,
                correctedR66ChangedToOldCold=72,correctedR66Retained=312,
                rawInventorySha256={"r64":d64,"r65":d65,"r66cpu":d66c,"r66gpu":d66g},
                receiptSha256={"r63":H((p/"combined-verified.json").read_bytes()),"r64":H((r64/"accepted-whole-map.json").read_bytes()),
                               "r65":H((r65/"parity.json").read_bytes()),"r66":H((r66/"parity.json").read_bytes())},
                scope="Actual native software Vulkan correctness and retained scoped GPU evidence; exact whole-map retention, original diagnostic statuses kept. No performance/browser/physical-device inference.")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    try:r=main(a.root)
    except Exception as e:r=dict(verified=False,error=str(e))
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(json.dumps(r,sort_keys=True));raise SystemExit(0 if r["verified"] else 1)
