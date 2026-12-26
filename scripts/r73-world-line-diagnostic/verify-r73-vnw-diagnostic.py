#!/usr/bin/env python3
"""Temporary R73 v-nw diagnostic. Never admits the incomplete old capability gate."""
import argparse,collections,hashlib,json,pathlib,re,runpy,struct
P=pathlib.Path
M=runpy.run_path(str(P(__file__).with_name("verify-r73-world-line-subview.py")))
sha=M["sha"];row=M["row"];need=M["need"];canon=M["canon"];want,marks,rows=M["expected"]("old")
FIRST={"h-full","v-full","dash-h-full","h-nw","h-ne","h-sw","h-se"}
OLD_PARTIAL_MAP="ed79642fe98662701bd128776ce6156092ceba4b22e8a8c33efa7b52759abb1b"
OLD_ARTIFACT={"id":17931710700,"bytes":42052,"sha256":"7461e6320c638c4a69f88f9045120e783cd9609b7b6b1fdbcc8833e57b1331dd"}
def diff(a,b):
    need(len(a)==len(b)==4096,"full v-nw attachment")
    return [[i//4%32,i//4//32,a[i:i+4].hex(),b[i:i+4].hex()] for i in range(0,len(a),4) if a[i:i+4]!=b[i:i+4]]
def bits(b):return collections.Counter(f"{x[0]:08x}" for x in struct.iter_unpack("<I",b))
def profile(root):
    bank={p.name:p.read_bytes() for p in (root/"raw").iterdir() if p.is_file()}
    first={n:b for n,b in want.items() if n.split("--")[0] in FIRST}
    target={n:b for n,b in want.items() if n.startswith("v-nw--")}
    extra={"diagnostic-v-nw-direct.depth","diagnostic-v-nw-prepared.depth"}
    need(len(first)==84 and len(target)==12 and set(bank)==set(first)|set(target)|extra and len(bank)==98,"complete targeted diagnostic raw inventory")
    need(all(bank[n]==v for n,v in first.items()) and canon({n:row(bank[n]) for n in first})==OLD_PARTIAL_MAP,"exact same previously admitted partial raw84")
    need(all(bank[n]==v for n,v in target.items() if "--subject" not in n),"all independent v-nw reference bytes exact")
    need(all(bank[f"v-nw--subject1.{e}"]==bank[f"v-nw--subject4.{e}"] for e in ("rgba","depth")),"exact worker whole diagnostic subject")
    s=(root/"run.log").read_text();need((root/"run.exit").read_bytes()==b"101\n","original assertion still actually fails")
    actual=[re.search(r"R73_LINE_.+",l)[0] for l in s.splitlines() if "R73_LINE_" in l]
    need(actual==marks[:7] and "error[E" not in s and s.count("panicked at")==1,"exact prior seven real ordered rows; no unrelated compile/panic")
    need(re.search(r"panicked at crates/tria-render/tests/r73_world_line_subview\.rs:386:13:\s*\nassertion `left != right` failed: v-nw\s*\n\s*left: false\s*\n\s*right: false",s) is not None,"same original unexpected v-nw false/false assertion")
    need(len(re.findall(r"(?m)^test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",s))==1,"exact selected diagnostic test terminal")
    m=re.findall(r"(?m)^R73_DIAG_VNW old=(false|true) wanted=(false|true) covered=(\d+) old_rgba_diff=(\d+) old_depth_diff=(\d+) wanted_rgba_diff=(\d+) wanted_depth_diff=(\d+)$",s)
    need(len(m)==1 and m[0][:2]==("false","false"),"same actual classifier status")
    clip=re.findall(r"(?m)^R73_DIAG_VNW_CLIP i=(\d+) bits=\[([0-9a-f]{8}), ([0-9a-f]{8}), ([0-9a-f]{8}), ([0-9a-f]{8})\]$",s)
    need([int(x[0]) for x in clip]==list(range(6)),"six actual flat corners")
    pick=re.findall(r"(?m)^R73_DIAG_VNW_PICK errors=(\d+) prepared_bytes=(\d+) direct_bytes=(\d+)$",s)
    need(pick==[("0","4096","4096")],"complete actual geometric pick arrays")
    c=bank["v-nw--subject1.rgba"];d=bank["v-nw--subject1.depth"];lc=bank["v-nw--legacy-ref1.rgba"];ld=bank["v-nw--legacy-ref1.depth"];wc=bank["v-nw--wanted-ref1.rgba"];wd=bank["v-nw--wanted-ref1.depth"]
    oldc,oldd,wantc,wantd=diff(c,lc),diff(d,ld),diff(c,wc),diff(d,wd)
    covered=sum(x[0]<1. for x in struct.iter_unpack("<f",d));need(tuple(map(int,m[0][2:]))==(covered,len(oldc),len(oldd),len(wantc),len(wantd)),"actual log counts independently complete raw exact")
    need(not (c==lc and d==ld) and not (c==wc and d==wd),"actual both raw comparisons independently false")
    pd=bank["diagnostic-v-nw-prepared.depth"];dd=bank["diagnostic-v-nw-direct.depth"]
    return dict(priorPartialExact=84,priorMarkerSha256=sha("\n".join(actual).encode()),actualRows=7,actualExit=101,raw={n:row(v) for n,v in sorted(bank.items())},actualCoverage=covered,clipBits=[list(x[1:]) for x in clip],subjectDepthBits=bits(d),legacyDepthBits=bits(ld),wantedDepthBits=bits(wd),
                priorVsNewDiagnostic={"oldColor":oldc,"oldDepth":oldd,"wantedColor":wantc,"wantedDepth":wantd},pickDepthBits={"prepared":bits(pd),"direct":bits(dd)},pickVsRender={"prepared":diff(pd,d),"direct":diff(dd,d),"directVsPrepared":diff(dd,pd)})
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",type=P,required=True);ap.add_argument("--out",type=P,required=True);a=ap.parse_args()
    x={p:profile(a.root/p) for p in ("debug","release")};need(x["debug"]==x["release"],"exact two-profile diagnostic raw and observed measurements")
    r={"classification":"actual_r73_v_nw_diagnostic_only_not_old_admission","historicalPartialOriginal":OLD_ARTIFACT,"allPrior168RawExact":True,"newDiagnosticRaw28":True,"profilesWholeExact":True,"profile":x["debug"]}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(r["classification"],len(x["debug"]["priorVsNewDiagnostic"]["oldColor"]),len(x["debug"]["priorVsNewDiagnostic"]["oldDepth"]))
if __name__=="__main__":main()
