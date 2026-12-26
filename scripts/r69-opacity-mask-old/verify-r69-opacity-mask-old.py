#!/usr/bin/env python3
"""R69 prospective old additive opacity-mask proof; no native rendering here."""
import argparse, hashlib, json, pathlib, re, struct
H=lambda b:hashlib.sha256(b).hexdigest()
TEST="r69_legacy_base_alpha_full_images"
TARGET="r69_opacity_mask_desired"
FIXTURE="crates/tria-render/tests/r69_opacity_mask_desired.rs"
CASES=[
 ("green-decoy-binary",(1,1),(0,1)),("green-127-128",(1,1),(0,1)),
 ("repeat-shift",(1,1),(1,0)),("retained-source-uv0",(1,1),(1,0)),
 ("bilinear-crossing",(1,1),(0,1)),("base-vertex-factor-intersection",(1,0),(0,0)),
 ("inclusive-cutoff",(1,1),(0,1)),("cutoff-zero",(1,1),(1,1)),
 ("white-green-noop",(1,1),(1,1)),("base-alpha-retained",(0,1),(0,1)),
]
RED=b"\xff\x00\x00\xff";BLUE=b"\x00\x00\xff\xff";NEAR=struct.pack("<f",.25);FAR=struct.pack("<f",.75)
def need(v,m):
    if not v:raise AssertionError(m)
def image(visible,near,far):
    outside=far*64
    strip=far*16+(near if visible[0] else far)*16+(near if visible[1] else far)*16+far*16
    return outside*16+strip*32+outside*16
def expected():
    raw={};markers=[];hypothetical=0
    for name,old,wanted in CASES:
        different=sum(a!=b for a,b in zip(old,wanted))*512
        for workers in (1,4):
            key=f"cpu{workers}--{name}"
            for arm in ("actual","reference"):
                raw[key+"--"+arm+".rgba"]=image(old,RED,BLUE)
                raw[key+"--"+arm+".depth"]=image(old,NEAR,FAR)
            markers.append(f"R69_OPACITY_LEGACY mode=cpu{workers} case={name} old_red={sum(old)*512} requested_mask_red={sum(wanted)*512} hypothetical_changed_pixels={different} legacy_rgba_depth=exact")
            hypothetical+=different
    markers.append(f"R69_OPACITY_LEGACY_SUMMARY rows=20 requested_pixels={hypothetical} missing_binding_only=true")
    need(len(raw)==80 and hypothetical==7168,"independent planned inventory")
    return raw,markers
def healthy(log,rc,root):
    need(rc==0,"actual old positive runtime green")
    text=log.decode()
    need(len(re.findall(r"(?m)^\s*Running tests/r69_opacity_mask_legacy\.rs \([^\n]+\)\s*$",text))==1,"exact actual target")
    need(len(re.findall(r"(?m)^running 1 test\s*$",text))==1,"one actual legacy test")
    need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [^\n]+$",text))==1,"exact legacy result")
    need("panicked at" not in text and not re.search(r"(?m)^error",text),"no legacy setup or runtime failure")
    raw,markers=expected();found=[]
    for line in text.splitlines():
        if "R69_OPACITY_LEGACY" not in line:continue
        m=re.fullmatch(r"(?:test "+TEST+r" \.\.\. )?(R69_OPACITY_LEGACY.+)",line);need(m is not None,"strict marker framing")
        found.append(m[1])
    need(found==markers,"exact original chronological legacy rows")
    files={p.name:p for p in root.iterdir()}
    need(set(files)==set(raw) and all(p.is_file() and not p.is_symlink() for p in files.values()),"exclusive complete actual raw inventory")
    for n,b in raw.items():need(files[n].read_bytes()==b,"complete independent old image/depth "+n)
    return {"classification":"healthy_existing_base_alpha_mask","actual_exit":0,"rows":20,"hypothetical_requested_pixels":7168,
      "raw_count":80,"raw_bytes":1310720,"markers_sha256_sorted_no_terminal_lf":H("\n".join(sorted(markers)).encode()),
      "raw":{n:{"bytes":len(b),"sha256":H(b)} for n,b in sorted(raw.items())}}
def missing(raw,stderr,rc,fixture):
    need(rc==101,"actual missing-additive-API compilation exit")
    source=fixture.read_text().splitlines()
    need(len(source)>=19 and "CpuDrawOpacityMask, CpuOpacityMaskError" in source[8]
        and "CpuOpacityMaskUv" in source[9] and source[18].strip()=="output.render_with_opacity_masks(frame, requests, workers)","exact unnormalized desired fixture anchors")
    records=[json.loads(x) for x in raw.decode().splitlines() if x]
    need([r.get("success") for r in records if r.get("reason")=="build-finished"]==[False],"exact Cargo failed terminal")
    errors=[]
    for r in records:
        if r.get("reason")!="compiler-message":continue
        m=r["message"]
        if m.get("level")!="error":continue
        need(r.get("target",{}).get("name")==TARGET,"no unrelated target compiler error")
        code=(m.get("code") or {}).get("code")
        span=[s for s in m["spans"] if s.get("is_primary")]
        need(span and all(s["file_name"].endswith(FIXTURE) for s in span),"compiler errors at frozen fixture")
        message=m["message"]
        if code=="E0432":
            need(message=="unresolved imports `tria_render::CpuDrawOpacityMask`, `tria_render::CpuOpacityMaskError`, `tria_render::CpuOpacityMaskUv`","only exact absent types")
            need({s["line_start"] for s in span}=={9,10},"exact import spans")
        elif code=="E0599":
            need(message=="no method named `render_with_opacity_masks` found for mutable reference `&mut SoftwareFramebuffer` in the current scope","only exact absent method")
            need({s["line_start"] for s in span}=={19},"exact single missing method anchor")
        else:raise AssertionError("unrelated compiler error "+str(code))
        errors.append({"code":code,"message":message,"primary_lines":sorted({s["line_start"] for s in span})})
    need(sorted(x["code"] for x in errors)==["E0432","E0599"],"exact two missing API errors")
    terminal=stderr.decode()
    need(len(re.findall(r'(?m)^error: could not compile `tria-render` \(test ["\x60]r69_opacity_mask_desired["\x60]\) due to 2 previous errors$',terminal))==1,"exact Cargo target summary")
    need(not re.search(r"(?m)^\s*Running ",terminal),"no desired runtime claimed")
    return {"classification":"expected_missing_additive_opacity_mask_binding_only","actual_exit":101,"diagnostics":errors,"compiler_json_sha256":H(raw),"compiler_stderr_sha256":H(stderr),"fixture_sha256":H(fixture.read_bytes())}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dir",type=pathlib.Path,required=True)
    p.add_argument("--fixture",type=pathlib.Path,required=True)
    p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args();d=a.dir
    r=healthy((d/"legacy.log").read_bytes(),int((d/"legacy.exit").read_text()),d/"raw")
    m=missing((d/"desired.jsonl").read_bytes(),(d/"desired.stderr").read_bytes(),int((d/"desired.exit").read_text()),a.fixture)
    a.out.write_text(json.dumps({"classification":"guarded_missing_additive_cpu_opacity_mask_and_healthy_legacy","legacy":r,"missing":m},indent=2,sort_keys=True)+"\n")
    print("guarded_missing_additive_cpu_opacity_mask_and_healthy_legacy")
if __name__=="__main__":main()
