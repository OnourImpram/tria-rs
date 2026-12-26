#!/usr/bin/env python3
"""Join strict retained native R58–R61 and current R62 froxel actual proof."""
import argparse,hashlib,json
from pathlib import Path
REG={"passed":97,"ignored":144,"testBinaries":63}
ANCHOR_MAP="1f6ecc71dc92c46e7d932de39158c3d221dbc2fa9d2fd85cf095198bab99d36e"
def H(b):return hashlib.sha256(b).hexdigest()
def need(v,why):
    if not v:raise ValueError(why)
def obj(f):return json.loads(f.read_bytes())
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    try:
        prior=a.root/"r61-retained";d=a.root/"r62-current"
        exits=list(prior.rglob("*.exit"));need(len(exits)==44 and all(p.read_text().strip()=="0" for p in exits),"exact 44 successful prior native exits")
        r=obj(prior/"combined-verified.json");need(r["verified"] and r["regularGpu"]==REG and r["retainedRawFiles"]==1300 and r["currentSkinRaw"]==360 and r["currentHdrRaw"]==194 and r["allActualRawFiles"]==1854 and r["selectedActualExitsBeforeJoin"]==43,"all actual previous scopes")
        hp=r["hdrRetainedParity"];need(hp["verified"] and hp["raw_count"]==194 and hp["changed_rgba_count"]==0 and hp["unchanged_rgba_count"]==194,"strict current retained R61 accepted paired corrected raw")
        need((prior/"terminal.txt").read_bytes()==b"R61_COMBINED_GPU_FAILURES 0\n","exact prior terminal")
        current={p.name:p.read_text().strip() for p in d.glob("*.exit")};expected={n+".exit":"0" for n in ("pure","actual","guard","parity")}
        if "joined.exit" in current:expected["joined.exit"]="0"
        need(current==expected,"exact R62 successful exits")
        v=obj(d/"verified.json");need(v["verified"] and v["classification"]=="green" and v["actualExit"]==0 and v["redTargets"]==0 and v["rawFiles"]==85,"actual corrected strict froxel primary")
        need([v["modes"][str(m)]["rows"] for m in (0,1,2)]==[27,27,31] and v["modes"]["2"]["fallbackDifferingPixels"]>0,"all actual Full1/Full4/downlevel controls")
        for mode in (0,1):
            need(v["modes"][str(mode)]["classification"]=="guarded_green" and len(v["modes"][str(mode)]["targets"])==3 and all(t["old"] is False and t["completeSameWorldExact"] is True for t in v["modes"][str(mode)]["targets"]),"all six actual same-world VP targets exact")
        fs=list((d/"raw").iterdir());need(len(fs)==85 and all(p.is_file() and not p.is_symlink() and p.suffix==".rgba" for p in fs),"exact new complete raw inventory")
        raw={p.name:{"bytes":len(b),"sha256":H(b)} for p in fs for b in [p.read_bytes()]};need(raw==v["raw"] and all(x["bytes"]==65536 for x in raw.values()),"actual all85 full raw rehash")
        parity=obj(d/"parity.json");need(parity["verified"] and parity["anchorMapSha256"]==ANCHOR_MAP and parity["currentReceiptSha256"]==H((d/"verified.json").read_bytes()) and parity["rawCount"]==85 and parity["exactWholeMap"] and parity["matchedAnchor"] in ("historical_combined_corrected","same_runner_corrected") and parity["historicalPairChanged"]==12 and parity["historicalPairUnchanged"]==73,"strict current exact retained corrected Froxel whole-map parity")
        r={"verified":True,"regularGpu":REG,"retainedRawFiles":1854,"currentFroxelRaw":85,"allActualRawFiles":1939,"selectedActualExitsBeforeJoin":48,"retainedR61ReceiptSha256":H((prior/"combined-verified.json").read_bytes()),"retainedHdrCorrectedParity":hp,"currentFroxelReceiptSha256":H((d/"verified.json").read_bytes()),"currentFroxelRawInventorySha256":H(json.dumps(raw,sort_keys=True,separators=(",",":")).encode()),"currentFroxelParity":parity,"scope":"Current actual native software Vulkan scoped retained and corrected pixels, no physical GPU/browser/general timing or arbitrary camera claim."}
    except Exception as e:r={"verified":False,"error":str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(json.dumps(r,sort_keys=True));raise SystemExit(0 if r["verified"] else 1)
if __name__=="__main__":main()
