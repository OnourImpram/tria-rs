#!/usr/bin/env python3
"""Strict isolated native precision gate: current affected native, historical controls separate."""
import argparse, hashlib, json, re, subprocess, tarfile
from pathlib import Path
B="d2ce05970fe1e72fd85031e0190c756adf1bfb98"
BT="4714661f803ed381b5c853979b78e7e261266b55"
V3="e44046501c27e4da7be5991bef5fa8d73c969eb9"
PRE="0434b82d2df045c26d86ae5b9dca392e40a10c0b"
CHANGED=("crates/tria-text/src/web.rs","crates/tria-text/src/web_tests.rs","crates/tria-wasm/src/geometry/r109_text_tests.rs")
TEXT_NAMES=tuple("web::tests::"+s for s in (
 "r109_web_classification_pair_and_containment_accounting",
 "r109_web_design_units_preserve_small_world_geometry",
 "r109_web_flatten_bridge_ear_limits",
 "r109_web_native_i_o_and_exact_output_caps",
 "r109_web_source_glyf_complexity_rejected_before_draw",
 "r109_web_work_budget_exact_and_one_under"))
RAW_NAMES=tuple("geometry::r109_text_tests::"+s for s in (
 "r109_text_raw_snapshot_preserves_authored_world_bounds",
 "r109_text_rejection_is_atomic_across_registry_and_mesh_store"))
H=lambda b:hashlib.sha256(b).hexdigest()
P=argparse.ArgumentParser()
P.add_argument("--phase",choices=("format","source","actual"),required=True)
for a in ("repo","out"):P.add_argument("--"+a,type=Path,required=True)
for a in ("replayed","unformatted","formatted"):P.add_argument("--"+a,required=a!="formatted")
A=P.parse_args();R=A.repo.resolve();O=A.out.resolve();C=A.replayed;U=A.unformatted;F=A.formatted
def git(*a):return subprocess.check_output(["git","-C",str(R),*a])
def rev(ref):return git("rev-parse",ref).decode().strip()
def names(a,b):return tuple(git("diff","--name-only",a,b).decode().splitlines()) if b else tuple(git("diff","--name-only",a).decode().splitlines())
def manifest(p):
 out={}
 for l in p.read_text().splitlines():
    sha,name=l.split(maxsplit=1)
    assert re.fullmatch("[a-f0-9]{64}",sha) and name not in out
    out[name]=sha
 return out
assert rev(B+"^{tree}")==BT and rev(C+"^{tree}")==V3 and rev(C+"^")==B
assert rev(U+"^{tree}")==PRE and rev(U+"^")==C
assert names(C,U)==CHANGED
before=manifest(Path(__file__).resolve().with_name("v3-source.sha256"))
assert len(before)==15
assert set(names(B,U))==set(before)
for f,digest in before.items():
 assert H(git("show",C+":"+f))==digest
 if f not in CHANGED:assert H(git("show",U+":"+f))==digest
 else:assert H(git("show",U+":"+f))!=digest
if A.phase=="format":
 assert set(names(U,None))<=set(CHANGED)
 assert set((O/"format-paths.txt").read_text().splitlines())==set(names(U,None))
 assert not git("ls-files","--others","--exclude-standard")
 print(json.dumps({"status":"FORMAT_SCOPE_GO","unformattedTree":PRE,"formattedPaths":list(names(U,None))}))
 raise SystemExit(0)
assert F and (F==U or rev(F+"^")==U)
assert rev("HEAD")==F
assert set(names(U,F))<=set(CHANGED)
assert names(B,F)==tuple(before)
assert names(C,F)==CHANGED
assert not git("status","--porcelain")
assert (O/"precision-full.patch").read_bytes()==git("diff","--binary",B,F)
assert (O/"precision-incremental.patch").read_bytes()==git("diff","--binary",C,F)
assert (O/"format-only.patch").read_bytes()==git("diff","--binary",U,F)
mf=manifest(O/"precision-source.sha256")
assert len(mf)==15 and mf.keys()==before.keys()
with tarfile.open(O/"precision-source.tar") as t:
 files={m.name.removeprefix("./"):t.extractfile(m).read() for m in t if m.isfile()}
assert files.keys()==mf.keys()
for p,d in mf.items():
 assert H(files[p])==d==H(git("show",F+":"+p))==H((R/p).read_bytes())
 if p not in CHANGED:assert d==before[p]
 else:assert d!=before[p]
source={"base":B,"priorV3Tree":V3,"unformattedTree":PRE,"formatted":F,"formattedTree":rev(F+"^{tree}"),
        "precisionPaths":list(CHANGED),"formatPaths":list(names(U,F)),
        "directPatchSha256":H((O/"precision-full.patch").read_bytes()),
        "incrementalPatchSha256":H((O/"precision-incremental.patch").read_bytes()),
        "sourceTarSha256":H((O/"precision-source.tar").read_bytes()),"sourceFiles":15,
        "historicalScope":"V3 actual native prior and V1 Web failure retained, not relabeled"}
if A.phase=="source":
 print(json.dumps({"status":"PRECISION_SOURCE_GO",**source},sort_keys=True));raise SystemExit(0)
commands={
"rust-components":["rustup","component","add","rustfmt","clippy"],
"format-rust":["rustfmt","--edition","2024",*CHANGED],
"fmt-check-text":["cargo","fmt","--manifest-path","Cargo.toml","--package","tria-text","--","--check"],
"fmt-check-wasm":["cargo","fmt","--manifest-path","crates/tria-wasm/Cargo.toml","--package","tria-wasm","--","--check"],
"test-text-web":["cargo","test","--locked","-p","tria-text","--lib","web::tests::","--","--nocapture","--test-threads=1"],
"test-wasm-native":["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","geometry::r109_text_tests::","--","--nocapture","--test-threads=1"],
"clippy-text":["cargo","clippy","--locked","-p","tria-text","--all-targets","--","-D","warnings"],
"clippy-wasm-native":["cargo","clippy","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--tests","--","-D","warnings"]}
receipts={}
for name,cmd in commands.items():
 assert (O/(name+".command")).read_text().splitlines()==cmd
 assert (O/(name+".exit")).read_bytes()==b"0\n"
 stdout=(O/(name+".stdout")).read_bytes();stderr=(O/(name+".stderr")).read_bytes()
 receipts[name]={"stdoutSha256":H(stdout),"stderrSha256":H(stderr),"exit":0}
 if name.startswith("fmt-check"):assert not stdout and not stderr
 if name.startswith("clippy"):
    assert b"Finished `dev` profile" in stderr and not re.search(rb"(?m)^error",stderr)
    warnings=re.findall(rb"(?m)^warning: .+",stderr)
    assert all(w.startswith((b"warning: unused field `authors`",b"warning: workspace (manifest) generated")) for w in warnings)
def test_results(name,expect,filtered):
 s=(O/(name+".stdout")).read_text()
 assert re.findall(r"(?m)^running (\d+) tests?$",s)==[str(len(expect))]
 assert re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==list(expect)
 assert re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out; finished in [0-9.]+s$",s)==[(str(len(expect)),str(filtered))]
 return {"names":list(expect),"passed":len(expect),"filtered":filtered}
text=test_results("test-text-web",TEXT_NAMES,3)
raw=test_results("test-wasm-native",RAW_NAMES,283)
print(json.dumps({"status":"NATIVE_PRECISION_GO","source":source,"actualNativeWeb":text,"actualNativeRaw":raw,"commandReceipts":receipts,
 "claim":"Current scoped native precision tests and native lint/format only. No Web compilation, emitted package, installed runtime, browser or physical GPU claim."},sort_keys=True))
