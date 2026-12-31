#!/usr/bin/env python3
"""Join actual R104 NEW Web source/installed BC2 with prior actual OLD marker bytes.
No runtime, no fetch or artificial OLD replay; target old state comes only from
the independently archived actual OLD source/installed literal stream.
"""
import argparse,hashlib,json,runpy
from pathlib import Path
H=lambda x:hashlib.sha256(x).hexdigest()
OLD_SHA="e6fa46e64b1489899053926f42b52967785a18b48c086d6d9f014e51b1f18a98"
OLD_ARTIFACT=18351098198
OLD_ZIP_SHA="2bfd9d1a4caea64ba719601eb98e51181bdd38a3529b3a7c006a8eeb83fd9190"
OLD="asset: unsupported asset feature: DDS supports only the legacy DXT5/BC3 FourCC"
GUARD_SHA="8dd8a8fd0958485972c070e3afdf0b68381215ffbc643ba383e3bf9ce06b3436"
NATIVE_GUARD_SHA="799ecb23c40f90f9b0028b08234370f9f4b59291fcc2c4f090439a29c1960af4"
CHANGED={"deny-truncated-block","deny-wrong-linear-size","deny-zero-width","deny-huge-width"}
PREFIX=b"# R104_BC2_WEB "
def need(ok,m):
    if not ok:raise ValueError(m)
def unique(items):
    d={}
    for k,v in items:need(k not in d,"duplicate JSON key "+k);d[k]=v
    return d
def parse(raw):return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def markers(stdout):return b"\n".join(l[len(PREFIX):]for l in stdout.splitlines()if l.startswith(PREFIX))
def join(repo,old_raw,source_stdout,source_stderr,source_rc,installed_stdout,installed_stderr,installed_rc):
    # The OLD bytes are exact actual archived source==installed, not newly generated.
    need(len(old_raw)==40421 and H(old_raw)==OLD_SHA,"literal admitted actual OLD marker stream")
    old_lines=old_raw.splitlines(); old=[parse(l) for l in old_lines]
    need(len(old)==21 and len({r["case"] for r in old})==21,"exact prior raw inventory")
    g=repo/"scripts/verify-r104-dds-bc2-web.py"; ng=repo/"scripts/verify-r104-dds-bc2.py"
    need(H(g.read_bytes())==GUARD_SHA and H(ng.read_bytes())==NATIVE_GUARD_SHA,"exact frozen Web and dependency guard")
    guard=runpy.run_path(str(g),run_name="r104_frozen_asset_current")["guard"]
    sr=guard(repo,"new",source_stdout.decode(),source_stderr.decode(),source_rc)
    ir=guard(repo,"new",installed_stdout.decode(),installed_stderr.decode(),installed_rc)
    need(sr["passed"]==ir["passed"]==4 and sr["failed"]==ir["failed"]==0 and source_rc==installed_rc==0 and not source_stderr and not installed_stderr,"both actual NEW tests all pass")
    stream=markers(source_stdout);other=markers(installed_stdout)
    need(stream==other and H(stream)==sr["literalMarkerSha256"]==ir["literalMarkerSha256"],"actual source and installed literal equality")
    lines=stream.splitlines(); rows=[parse(l) for l in lines]
    need(len(rows)==21 and [r["case"] for r in rows]==[r["case"] for r in old],"exact current/prior raw order")
    projected=[];targets=0;denials=0;retained=0
    for before,after,old_line,line in zip(old,rows,old_lines,lines):
        case=before["case"];need(case==after["case"],"same prior/current case")
        if case.startswith("target-"):
            # OLD target states cannot be observed after successful NEW import.
            # Use only the actual recorded OLD row and compare its input and
            # predicted recovered identity to this real NEW target.
            need(before["old"] is True and after["old"] is False and before["error"]==OLD and before["atomic"] is True and before["recovered"] is True and before["before"]==before["after"],"exact actual prior target typed/atomic denial")
            need(all(before[k]==after[k] for k in ("case","wire","width","height")) and before["next"]==before["expected"]==after["ids"] and after["referenceExact"] is True and after["owned"] is True,"current target identity and same authored data now admitted")
            projected.append(old_line);targets+=1
        elif case in CHANGED:
            need(before["old"] is True and after["old"] is False and before["error"]==OLD and after["error"]!=OLD,"exact improved typed denial")
            inverse={**after,"old":True,"error":OLD}
            need(inverse==before and json.dumps(inverse,separators=(",",":"),ensure_ascii=False).encode()==old_line,"typed denial only changes diagnostic, all actual atomic/recovery fields retained")
            projected.append(old_line);denials+=1
        else:
            need(line==old_line,"literal retained actual prior control "+case)
            projected.append(line);retained+=1
    need((targets,denials,retained)==(7,4,10),"exact required versus retained inventory")
    need(b"\n".join(projected)==old_raw,"exact old join including prior observed target-only state; no generated OLD log")
    return {"schema":"r104-bc2-web-current-join-v1","source":sr,"installed":ir,"currentLiteralMarkerSha256":H(stream),"priorLiteralMarkerSha256":OLD_SHA,"oldArtifact":OLD_ARTIFACT,"oldArchiveSha256":OLD_ZIP_SHA,"sourceInstalledLiteralExact":True,"priorTargetInputsIdentityExact":targets,"priorDenialOnlyChangedDiagnostic":denials,"priorRetainedLiteralRows":retained,"archivedOldTargetOnlyStateUsed":True,"oldMarkerNotRuntimeReplay":True}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--old-markers",type=Path,required=True)
    for n in ("source","installed"):
        p.add_argument("--"+n+"-stdout",type=Path,required=True)
        p.add_argument("--"+n+"-stderr",type=Path,required=True)
        p.add_argument("--"+n+"-exit",type=int,required=True)
    a=p.parse_args()
    q=join(a.repo,a.old_markers.read_bytes(),a.source_stdout.read_bytes(),a.source_stderr.read_bytes(),a.source_exit,a.installed_stdout.read_bytes(),a.installed_stderr.read_bytes(),a.installed_exit)
    print(json.dumps(q,sort_keys=True))
if __name__=="__main__":main()
