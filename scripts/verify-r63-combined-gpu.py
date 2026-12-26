#!/usr/bin/env python3
"""Join all prior and focused corrected R63 native GPU actual receipts."""
import argparse,hashlib,json,re
from pathlib import Path
REG={"passed":91,"ignored":141,"testBinaries":60}
def H(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def obj(f):return json.loads(f.read_bytes())
def main():
    p=argparse.ArgumentParser()
    for n in ("root","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    try:
        prior=a.root/"r62-retained";d=a.root/"r63-current"
        exits=list(prior.rglob("*.exit"));need(len(exits)==49 and all(x.read_text().strip()=="0" for x in exits),"all49 prior exact successful exits")
        r=obj(prior/"combined-verified.json")
        need(r["verified"] and r["regularGpu"]==REG and r["retainedRawFiles"]==1854 and r["currentFroxelRaw"]==85 and r["allActualRawFiles"]==1939 and r["selectedActualExitsBeforeJoin"]==48,"all prior 1939 actual retained GPU raw")
        need(r["currentFroxelParity"]["verified"] and r["currentFroxelParity"]["exactWholeMap"] and r["currentFroxelParity"]["rawCount"]==85 and r["retainedHdrCorrectedParity"]["verified"] and r["retainedHdrCorrectedParity"]["unchanged_rgba_count"]==194,"exact accepted retained R61/R62 complete controls")
        need((prior/"terminal.txt").read_bytes()==b"R62_COMBINED_GPU_FAILURES 0\n","exact previous terminal")
        current={p.name:p.read_text().strip() for p in d.glob("*.exit")}
        expected={n+".exit":"0" for n in ("pure","actual","guard","parity","r8-temporal-lifecycle")}
        if "joined.exit" in current:expected["joined.exit"]="0"
        need(current==expected,"all five focused current success exits")
        v=obj(d/"verified.json")
        need(v["verified"] and v["classification"]=="green" and v["actualExit"]==0 and v["pureExit"]==0 and v["rawFiles"]==144 and v["redTargets"]==0,"strict current native all144 corrected")
        need(len(v["scopes"])==6 and sum(len(s["targets"]) for s in v["scopes"])==8 and all(t["completeColdExact"] and not t["old"] for s in v["scopes"] for t in s["targets"]),"all8 target exact corrected cold")
        files=list((d/"raw").iterdir());need(all(f.is_file() and not f.is_symlink() and f.suffix==".rgba" for f in files),"exact raw regular file path types")
        raw={f.name:{"bytes":len(b),"sha256":H(b)} for f in files for b in [f.read_bytes()]};need(len(raw)==144 and raw==v["raw"] and all(x["bytes"]==65536 for x in raw.values()),"all144 current complete native raw bytes")
        parity=obj(d/"parity.json")
        need(parity["verified"] and parity["rawCount"]==144 and parity["requiredChangedRgba"]==parity["actualChangedRgba"]==16 and parity["unchangedRgba"]==128 and not parity["unexpectedChanged"] and not parity["missingExpected"] and parity["newReceiptSha256"]==H((d/"verified.json").read_bytes()),"strict actual16 intended raw modifications and128 exact other raw")
        log=(d/"r8-temporal-lifecycle.log").read_text()
        suffix=": stable graph / resize / cache clear / graph switch / eligible TAA passed"
        labels=re.findall(r"(?m)^(?:test post_pixels_survive_graph_switch_resize_clear_and_temporal_invalidation \.\.\. )?(Vulkan · (?:1×|4× MSAA|Tier1))"+re.escape(suffix)+r"$",log)
        need(labels==["Vulkan · 1×","Vulkan · 4× MSAA","Vulkan · Tier1"] and len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored;",log))==1,"actual retained original R8 Full1/Full4/Tier1 lifecycle controls")
        result={"verified":True,"regularGpu":REG,"retainedRawFiles":1939,"currentTaaRaw":144,"allActualRawFiles":2083,"selectedActualExitsBeforeJoin":54,"retainedR62ReceiptSha256":H((prior/"combined-verified.json").read_bytes()),"retainedFroxelCorrectedParity":r["currentFroxelParity"],"retainedHdrCorrectedParity":r["retainedHdrCorrectedParity"],"currentTaaReceiptSha256":H((d/"verified.json").read_bytes()),"currentTaaRawInventorySha256":H(json.dumps(raw,sort_keys=True,separators=(",",":")).encode()),"currentTaaParity":parity,"retainedR8Labels":labels,"scope":"Actual native software Vulkan; strict scoped earlier and corrected current pixel controls only; no physical GPU/browser/general disocclusion or latency claim."}
    except Exception as e:result={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n");print(json.dumps(result,sort_keys=True));raise SystemExit(0 if result["verified"] else 1)
if __name__=="__main__":main()
