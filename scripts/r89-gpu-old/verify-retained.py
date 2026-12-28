#!/usr/bin/env python3
"""Actual retained R88 depth bytes, R77 opacity literal oracle, private shader/run tests."""
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ADAPTER = 'AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'

def need(condition, message):
    if not condition:
        raise AssertionError(message)

def rec(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def strict(data):
    def obj(rows):
        result = {}
        for key, val in rows:
            need(key not in result, "duplicate JSON key: " + key)
            result[key] = val
        return result
    return json.loads(data, object_pairs_hook=obj)

def read(root, key):
    path = root / key
    need(path.is_file() and not path.is_symlink() and path.resolve() == path, "exact regular raw: " + key)
    return path.read_bytes()

def inventory(root):
    need(root.is_dir() and root.resolve() == root, "actual complete raw root")
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() or p.is_symlink()}

def testlog(root, stem, expected):
    need((root / (stem + ".exit")).read_bytes() == b"0\n" and
         (root / (stem + "-tee.exit")).read_bytes() == b"0\n", "actual success and tee: " + stem)
    data = (root / (stem + ".log")).read_bytes()
    text = data.decode("utf-8")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$", text) == [str(len(expected))], "actual exact test count: " + stem)
    need(sorted(re.findall(r"(?m)^test (.+) \.\.\. ok$", text)) == sorted(expected),
         "actual exact retained named test: " + stem)
    need(text.count(f"test result: ok. {len(expected)} passed; 0 failed; 0 ignored;") == 1,
         "actual exact libtest terminal: " + stem)
    return data, text.splitlines()

def r88(root):
    prior = (HERE / "prior-r88-receipt.json").read_bytes()
    origin = strict((HERE / "prior-r88-origin.json").read_bytes())
    need(rec(prior) == origin["hostedReceipt"] ==
         {"bytes":27738,"sha256":"39a803c0f8b4e08a8bb610a96ab705816477fa583dd2c53b1333d7f4ff762857"},
         "exact admitted prior actual receipt")
    need((origin["run"],origin["job"],origin["artifact"]) == (52377253073,162008342420,18082679782)
         and origin["original"] == {"bytes":264132,"sha256":"3ea1c8ca26b6c817ac433c997141e6963dbb04351e09d6e0d15983f813985e75","members":465,"manifestMembers":464},
         "exact admitted prior original provenance")
    p = strict(prior)
    need(p["schema"] == "tria-r88-depth-resolve-actual-v2" and p["phase"] == "corrected" and
         p["adapter"] == ADAPTER and p["runtime_exit"] == 0 and p["compile_exit"] == 0 and
         p["graph_exit"] == 0 and p["actual_primary_resolve_calls"] == 28 and p["typed_new_denials"] == 21 and
         p["prior_existing_typed_denials"] == 2 and p["calibration_raw_members"] == 10 and
         p["measured_palette"] == [0,137,187,225,255], "exact admitted R88 actual scope")
    path = root / "retained-r88"
    entries = inventory(path)
    need(entries == set(p["raw"]) and len(entries) == 155, "all155 prior R88 raw paths")
    actual = {key:rec(read(path,key)) for key in sorted(entries)}
    need(actual == p["raw"] and sum(row["bytes"] for row in actual.values()) == 35903732,
         "all155 current actual primary R88 color/depth bytes literal historical")
    data, lines = testlog(root, "retained-r88", ["r88_actual_full4_depth_resolve_desired"])
    marks = [line for line in lines if line.startswith("R88_")]
    markbytes = "".join(line+"\n" for line in marks).encode()
    need({"markersCount":len(marks),"markersBytes":len(markbytes),"markersSha":rec(markbytes)["sha256"]}
         == origin["actualRuntimeMarkers"] ==
         {"markersCount":52,"markersBytes":5751,"markersSha":"8597b5ed30c7f5a8e7356ff1ba01c22a1de48c52fca0de46a85a152f3f9ca003"},
         "complete current R88 actual chronology literal earlier admitted runtime")
    need(all(ADAPTER in line for line in marks if line.startswith("R88_ADAPTER ")),
         "same admitted R88 software adapter")
    return {"origin":origin,"currentRuntime":rec(data),"actualRaw":actual,
            "literalHistorical":len(actual),"bytes":35903732}

# Independent R77 full image geometry and integer typed sentinels; not a
# historical digest claim, no original R77 raw receipt presently available.
BLUE = bytes((0,0,255,255))
RED = bytes((255,0,0,255))
GREEN = bytes((0,255,0,255))
CASES = (
    ("green-decoy-binary",(True,True),(False,True)),
    ("green-127-128",(True,True),(False,True)),
    ("repeat-shift",(True,True),(True,False)),
    ("retained-source-uv0",(True,True),(True,False)),
    ("base-vertex-factor-intersection",(True,False),(False,False)),
    ("inclusive-cutoff",(True,True),(False,True)),
    ("cutoff-zero",(True,True),(True,True)),
    ("white-green-noop",(True,True),(True,True)),
    ("base-alpha-retained",(False,True),(False,True)),
    ("standard-emissive",(True,True),(False,True)),
)
DENIALS = (
    ("ordinal","InvalidDraw"),("duplicate","DuplicateDraw"),
    ("missing-chart","MissingSecondaryUv"),("srgb","UnsupportedSource"),
    ("linear","UnsupportedSource"),("compressed","UnsupportedSource"),
    ("stored-mips","UnsupportedSource"),("nan-transform","InvalidTransform"),
    ("huge-transform","InvalidTransform"),("caster","UnsupportedSurface"),
    ("selected","UnsupportedSurface"),("opaque","UnsupportedSurface"),
    ("blend","UnsupportedSurface"),("optical","UnsupportedSurface"),
    ("posed","UnsupportedSurface"),("wrong-target","InvalidTarget"),("invalid-frame","Frame")
)

def image(visible):
    return b"".join(RED if 16<=y<48 and ((visible[0] and 16<=x<32) or
                                         (visible[1] and 32<=x<48)) else BLUE
                    for y in range(64) for x in range(64))

def group(desired):
    return b"".join(BLUE if not(16<=y<48 and 8<=x<56) else
                    RED if not desired or 16<=x<32 or 40<=x<56 else GREEN
                    for y in range(64) for x in range(64))

def r77(root):
    path = root / "retained-r77"
    actual = {}
    def expect(name, want):
        key=name+".rgba"
        need(key not in actual,"unique independent R77 role")
        b=read(path,key)
        need(b==want and len(b)==16384,"literal R77 actual complete raw: " + key)
        actual[key]=rec(b)
    marks=[]
    for name,old,new in (*CASES,("group",None,None)):
        a,b=(group(False),group(True)) if name=="group" else (image(old),image(new))
        for role,want in (("ordinary",a),("reference-old",a),("masked",b),("reference-new",b)):
            expect(f"cpu-{name}-{role}",want)
        delta=sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))
        marks.append(f"R77_GPU_OPACITY_CPU case={name} gap={delta} exact=true")
    sentinel=bytes(v for i in range(64*64) for v in (i*3%251,i*7%251,i*11%251,i*13%251))
    for mode,samples in (("full1",1),("full4",4)):
        for role in ("actual","reference"):
            marks.append(f"R77_GPU_OPACITY_ADAPTER mode={mode} role={role} tier=WebGpuFull samples={samples} {ADAPTER}")
        for name,old,new in CASES:
            a,b=image(old),image(new)
            for role,want in (("ordinary",a),("reference-old",a),("reference-new",b),("empty",a),("actual",b)):
                expect(f"{mode}-{name}-{role}",want)
            marks.append(f"R77_GPU_OPACITY_ROW mode={mode} case={name} target={str(old!=new).lower()} gap=0 exact=true empty=true")
        a,b=group(False),group(True)
        for role,want in (("ordinary",a),("reference-old",a),("reference-new",b),("empty",a)):
            expect(f"{mode}-group-{role}",want)
        for stage in ("cold","warm","after-clear"):
            expect(f"{mode}-group-{stage}",b)
            marks.append(f"R77_GPU_OPACITY_GROUP mode={mode} stage={stage} gap=0 shared_mesh_material=true same_source_distinct_transform=true depth_color_exact=true")
        for name,error in DENIALS:
            for stage in ("before","after"):
                expect(f"{mode}-deny-{name}-{stage}",sentinel)
            marks.append(f"R77_GPU_OPACITY_DENIAL mode={mode} case={name} expected={error} observed={error} unchanged=true")
        expect(f"{mode}-ordinary-after",image((True,True)))
        marks.append(f"R77_GPU_OPACITY_MODE mode={mode} targets=8 unresolved=0 healthy=3 denials=17 raw=92")
    for role in ("actual","reference"):
        marks.append(f"R77_GPU_OPACITY_ADAPTER mode=tier1 role={role} tier=WebGl2Downlevel samples=1 {ADAPTER}")
    for role in ("ordinary","reference","empty","ordinary-after"):
        expect(f"tier1-{role}",image((True,True)))
    for role in ("before","after"):
        expect(f"tier1-{role}",sentinel)
    marks.extend(("R77_GPU_OPACITY_TIER1 observed=UnsupportedTier empty=true ordinary=true untouched=true raw=6",
                  "R77_GPU_OPACITY_DONE phase=desired targets=16 unresolved=0 healthy=6 full_denials=34 tier1_denial=1 raw=234"))
    need(inventory(path)==set(actual) and len(actual)==234, "full R77 current actual raw inventory")
    data,lines=testlog(root,"retained-r77",["r77_gpu_opacity_map_desired"])
    need([line for line in lines if line.startswith("R77_GPU_OPACITY_")]==marks,"complete actual retained R77 chronology")
    return {"currentRuntime":rec(data),"actualRaw":actual,"actualAdapter":ADAPTER,
            "typedDenials":35,"literalGeometryMembers":234,"bytes":234*16384,
            "historicalByteParity":"NOT_CLAIMED (prior R77 raw unavailable; current independent literal oracle only)"}

def main():
    root=Path(sys.argv[1]).resolve()
    all_named={
        "retained-r69-shader":"baked_lightmap::tests::r69_baked_shader_and_limits",
        "retained-r69-runs":"baked_lightmap::tests::r69_baked_contiguous_runs_preserve_record_order",
        "retained-r77-shader":"opacity_map::tests::r77_opacity_shader_private_binding_scope",
    }
    retained=r88(root); adjacent=r77(root)
    private={}
    for stem,name in all_named.items():
        data,_=testlog(root,stem,[name])
        private[name]=rec(data)
    result={"schema":"tria-r89-gpu-retained-actual-v1","r88":retained,"r77":adjacent,"privateNamedTests":private,
            "scope":"R88 exact historical 155; actual current R77 234 literal geometry (no historical digest claim); exact 3 named Naga scope/run controls; software Vulkan only."}
    print(json.dumps(result,sort_keys=True,indent=2))

if __name__=="__main__":
    main()
