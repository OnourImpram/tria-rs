#!/usr/bin/env python3
"""Verify separate same-mesh reflected batch-key actual native raw evidence."""
import argparse,hashlib,json,pathlib,re
RED=bytes([255,0,0,255]);BLUE=bytes([0,0,255,255])
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,why):
    if not v:raise AssertionError(why)
def image(face,phase,old):
    out=bytearray()
    for y in range(64):
        for x in range(64):
            side=0 if 8<=x<24 else 1 if 40<=x<56 else None
            red=16<=y<48 and side is not None and (face=="front" or (old and side!=phase))
            out.extend(RED if red else BLUE)
    return bytes(out)
def expected(phase):
    raw={};rows=[];changed=[];old=phase=="old"
    for mode in ("full1","full4","down1"):
        for face in ("front","back"):
            for flip in (0,1):
                name=f"{mode}--{face}-{flip}"
                raw[name+"--reference.rgba"]=image(face,flip,False)
                raw[name+"--actual.rgba"]=image(face,flip,old)
                if face=="back":changed.append(name+"--actual.rgba")
                rows.append(f"R68_PAIR_ROW mode={mode} face={face} phase={flip} draws=3 instances=3 desired_red={1024 if face=='front' else 0} observed_red={1024 if face=='front' else 512 if old else 0} rgba_diff={512 if old and face=='back' else 0}")
    rows.append(f"R68_PAIR_SUMMARY rows=12 gaps={6 if old else 0}")
    return raw,rows,sorted(changed)
def verify(phase,raw_dir,log,rc,old_receipt=None):
    old=phase=="old";raw,rows,changed=expected(phase)
    test="r68_gpu_same_mesh_parity_batches"
    need(rc==(101 if old else 0),"exact intended actual exit")
    text=log.decode()
    need(len(re.findall(r"(?m)^running 1 test\s*$",text))==1,"single actual targeted test")
    need(len(re.findall(r"(?m)^\s*Running tests/r68_reflected_same_mesh_batches\.rs \([^\n]+\)\s*$",text))==1,"actual exact native integration target")
    terminal="FAILED. 0 passed; 1 failed" if old else "ok. 1 passed; 0 failed"
    need(len(re.findall(r"(?m)^test result: "+re.escape(terminal)+r"; 0 ignored; 0 measured; 0 filtered out; finished in [^\n]+$",text))==1,"actual terminal summary")
    panics=[line for line in text.splitlines() if "panicked at" in line]
    need(len(panics)==int(old),"only intended runtime terminal failure")
    if old:
        need(f"thread '{test}'" in panics[0] and "assertion `left == right` failed: R68 same-mesh authored backfaces admitted after reflection" in text
            and re.search(r"(?m)^\s*left: 6\s*\n\s*right: 0\s*$",text),"exact old aggregate intended panic")
    else:need("FAILED" not in text,"corrected actual pass")
    marks=[];adapters=[]
    for line in text.splitlines():
        if "R68_PAIR_" not in line:continue
        m=re.fullmatch(r"(?:test "+test+r" \.\.\. )?(R68_PAIR_.+)",line)
        need(m is not None,"marker framing")
        if m[1].startswith("R68_PAIR_ADAPTER "):adapters.append(m[1])
        else:marks.append(m[1])
    need(marks==rows and len(adapters)==3,"exact row/control marker inventory")
    for mode,tier,samples,line in zip(("full1","full4","down1"),("WebGpuFull","WebGpuFull","WebGl2Downlevel"),(1,4,1),adapters):
        need(line.startswith(f"R68_PAIR_ADAPTER mode={mode} tier={tier} samples={samples} ")
            and "AdapterInfo" in line and "device_type: Cpu" in line and 'driver: "llvmpipe"' in line and "backend: Vulkan" in line,"real pinned requested native software adapter")
    found={p.name:p for p in raw_dir.iterdir()}
    need(len(found)==24 and set(found)==set(raw) and all(p.is_file() and not p.is_symlink() for p in found.values()),"exact 24 complete raw inventory")
    for n,d in raw.items():need(found[n].read_bytes()==d,"whole independently predicted "+n)
    digest={k:{"bytes":len(v),"sha256":H(v)} for k,v in sorted(raw.items())}
    if old_receipt:
        previous=json.loads(old_receipt.read_bytes())
        prior_raw,_,_=expected("old")
        need(not old and previous["classification"]=="confirmed_old_same_mesh_reflection_gap"
            and previous["raw"]=={k:{"bytes":len(v),"sha256":H(v)} for k,v in sorted(prior_raw.items())},"exact prior receipt")
        need(sorted(k for k,v in digest.items() if v!=previous["raw"][k])==changed,"only exact six old-target RGBA changes")
    return {"classification":"confirmed_old_same_mesh_reflection_gap" if old else "confirmed_corrected_same_mesh_reflection",
            "phase":phase,"exit":rc,"rows":12,"controls":6,"target_rows":6,"gaps":6 if old else 0,
            "raw":digest,"raw_bytes":393216,"expected_changed_old_new":changed,
            "old_receipt_bound":old_receipt is not None,"marker_sha256_sorted_no_terminal_lf":H("\n".join(sorted(rows)).encode()),
            "adapters":adapters,"scope":"Actual native software Vulkan same-resource ordinary unlit two instances, both authored orientations, parity change. No broad performance or physical GPU claim."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase",choices=("old","corrected"),required=True)
    for key in ("raw","log","exit","receipt"):
        p.add_argument("--"+key,type=pathlib.Path,required=True)
    p.add_argument("--old-receipt",type=pathlib.Path)
    a=p.parse_args();result=verify(a.phase,a.raw,a.log.read_bytes(),int(a.exit.read_text()),a.old_receipt)
    a.receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(result["classification"])
if __name__=="__main__":main()
