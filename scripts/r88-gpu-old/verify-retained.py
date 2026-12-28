#!/usr/bin/env python3
"""Strict current R88 old + same-host retained R86 replay and prior actual digest join."""
import hashlib,json,re,sys
from pathlib import Path
D=Path("scripts/r88-gpu-old")
def need(x,m):
    if not x:raise AssertionError(m)
def row(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def test_log(log,name):
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",log)==["1"],"exactly one actual retained test")
    need(re.findall(r"(?m)^test (.+) \.\.\. ok$",log)==[name],"exact named actual retained test")
    need(log.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1 and not re.search(r"(?m)^error(?:\[|:)",log),"actual retained test pass")
def rows(log,prefix):return [l[l.index(prefix):].strip()for l in log.splitlines()if prefix in l]
p=Path(sys.argv[1]);q=Path(sys.argv[2]);need(len(sys.argv)==3,"retained evidence path")
prev=(D/"prior-r86-receipt.json").read_bytes();origin=(D/"prior-r86-origin.json").read_bytes()
need(row(prev)==dict(bytes=33413,sha256="6c61f34c862ab5071b836dd99cc77360345dccc8b55ebd5b1c0aedf50a2c912c"),"prior exact actual guard receipt")
need(row(origin)==dict(bytes=1765,sha256="88bf5e7d7d17abf8071b28fc4bbb33a22ca56ec13b9ee4fb675a30dd9e075e19"),"prior original provenance exact")
historical=json.loads(prev);o=json.loads(origin)
need(o["artifact"]==18052539009 and o["run"]==52303935266 and o["job"]==161757607625 and o["actualPrimary145"] and o["old87Literal"] and o["allExit0"],"historically admitted exact raw proof")
current=json.loads((p/"retained-r86-receipt.json").read_bytes())
primary=json.loads((p/"r88-receipt.json").read_bytes())
need(primary["schema"]=="tria-r88-depth-resolve-actual-v2" and primary["phase"]=="old" and primary["actual_raw_members"]==93 and primary["actual_raw_bytes"]==34990032 and primary["original_primary_raw_members"]==83 and primary["calibration_raw_members"]==10 and primary["calibration_raw_bytes"]==163840 and primary["measured_palette"]==[0,137,187,225,255] and primary["ideal_formula_palette"]==[0,137,188,225,255] and primary["prior_diagnostic_raw_literal"]==38 and primary["prior_v1_failed_recorded_raw_literal"]==13 and primary["sole_missing_api"] and primary["runtime_exit"]==primary["graph_exit"]==0 and primary["compile_exit"]==101 and primary["full1_actual_sampled"],"actual old R88 strict primary")
need(current["lane"]=="desired" and current["runtime_exit"]==current["graph_exit"]==0 and current["full_raw_members"]==145 and current["full_raw_bytes"]==2202844 and current["actual_sampled_capture_charts"]==13 and current["typed_denials"]==21 and current["genuine_consumed_backend"]==1 and current["actual_ordinary_controls"]==2,"actual retained R86 strict guard")
need(current["members"]==historical["members"] and current["prior"]==historical["prior"],"all145 literal size/digest previously admitted R86; historical old87 subset exact")
need(current["actual_adapter"]==primary["adapter"],"same actual current Vulkan CPU software adapter")
logs={}
for label,name in [
    ("retained-r86-legacy","r86_actual_ordinary_depth_capture_legacy"),
    ("retained-r86-desired","r86_actual_opaque_depth_capture_desired"),
    ("retained-r86-graph","gpu::r86_ordinary_depth_graph_tests::r86_ordinary_depth_graph_has_no_export")
]:
    b=(p/(label+".log")).read_bytes();test_log(b.decode(),name)
    need((p/(label+".exit")).read_bytes()==(p/(label+"-tee.exit")).read_bytes()==b"0\n","actual retained exit and tee "+label)
    logs[label]=row(b)
legacy=(p/"retained-r86-legacy.log").read_text()
# Existing retained legacy is deliberately a passing no-call run now, not a
# reconstruction of unavailable prior GPU output, and no old-red env is set.
import importlib.util
spec=importlib.util.spec_from_file_location("frozen_r86_guard","scripts/r86-gpu-depth-capture/verify-depth.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
adapters=[f"R86_ADAPTER mode={mode} samples={samples} info="+primary["adapter"]for mode,samples in (("full1",1),("full4",4),("tier1",1))]
charts=[f"R86_CHART name={name} w={w} h={h} instances={instances} draws={draws} ordinary_exact=true actual_sampled=false"for name,w,h,instances,draws in m.CHARTS]
denials=[f"R86_DENIAL mode={mode} name={name} expected={error} observed=not-called unchanged=true"for mode,name,error in m.DENIAL_ROWS]
terminal="R86_TERMINAL desired=false charts=13 actual_capture_charts=0 typed_denials=0 ordinary_controls=2 reference_only_old=true"
sequence=[adapters[0],*charts,*denials[:18],"R86_BACKEND real_callback=true consumed_once=true",denials[18],adapters[1],"R86_ORDINARY_CONTROL mode=full4 exact=true",denials[19],adapters[2],"R86_ORDINARY_CONTROL mode=tier1 exact=true",denials[20],terminal]
markers=[l[l.index("R86_"):].strip()for l in legacy.splitlines()if any(f"R86_{x} "in l for x in ("ADAPTER","CHART","DENIAL","BACKEND","RECOVERY","OWNERSHIP","ORDINARY_CONTROL","TERMINAL"))]
need(markers==sequence,"retained healthy legacy actual exact chronology, no-call distinct from capture")
need("R86 actual old has no public sampled opaque depth capture route" not in legacy,"no old-red deliberate failure in retained legacy")
need(current["runtime_log_sha256"]==logs["retained-r86-desired"]["sha256"] and current["graph_log_sha256"]==logs["retained-r86-graph"]["sha256"],"retained exact actual existing guard log joins")
need((p/"retained-r86-guard.log").read_text()=="R86_FULL_RAW_PASS lane=desired members=145 bytes=2202844 typed=21\n","unchanged actual retained R86 guard")
out=dict(schema="tria-r88-old-gpu-retained-v2",actualPrimary=dict(members=93,originalMembers=83,calibrationMembers=10,priorDiagnosticLiteral=38,priorV1RecordedLiteral=13,bytes=primary["actual_raw_bytes"],receipt=row((p/"r88-receipt.json").read_bytes())),sameCurrentAdapter=primary["adapter"],historicalAdapter=historical["actual_adapter"],historicalAdapterLiteralEqual=historical["actual_adapter"]==primary["adapter"],priorReceipt=row(prev),priorOrigin=row(origin),actualRetainedR86=dict(members=145,bytes=2202844,charts=13,typed=21,legacyCurrent87=True,legacyChronology=True,all145PriorDigestEqual=True,retainedReceipt=row((p/"retained-r86-receipt.json").read_bytes()),logs=logs),scope="Actual current software Vulkan only, prior exact digest map previously admitted from full original; no provider old raw repeat, physical performance or capture unavailable in R88 old.")
q.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print("R88 old primary93 (83 original +10 measured calibration) + R86 retained145 prior exact + healthy legacy87 PASS")
