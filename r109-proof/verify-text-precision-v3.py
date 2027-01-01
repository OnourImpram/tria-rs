#!/usr/bin/env python3
"""Strict precision V3 test-only recovery; historical V2 raw/wasm fmt/lint pass stays separate."""
import argparse,hashlib,json,re,subprocess,tarfile
from pathlib import Path
B="d2ce05970fe1e72fd85031e0190c756adf1bfb98"
BT="4714661f803ed381b5c853979b78e7e261266b55"
V2="50f7c45b69a7d11247a59dd89a304ad3d8ce3ed7"
V3="6e4bc10a7b9c69af136481641fcbf46be00b1d22"
PATH="crates/tria-text/src/web_tests.rs"
OLD="1814a63f4dc77d1d91eb0bae731ce51fdeed32b27fbe47d02c3ee16971876528"
NEW="64d9a074c9c93e33f118d43c8c96d771a0e4aa4512a5d8c0e2a96ed6edbda1eb"
NAMES=tuple("web::tests::"+s for s in (
 "r109_web_classification_pair_and_containment_accounting",
 "r109_web_design_units_preserve_small_world_geometry",
 "r109_web_flatten_bridge_ear_limits",
 "r109_web_native_i_o_and_exact_output_caps",
 "r109_web_source_glyf_complexity_rejected_before_draw",
 "r109_web_work_budget_exact_and_one_under"))
H=lambda b:hashlib.sha256(b).hexdigest()
P=argparse.ArgumentParser()
P.add_argument("--phase",choices=("source","actual"),required=True)
for k in ("repo","out"):P.add_argument("--"+k,type=Path,required=True)
for k in ("replayed","corrected"):P.add_argument("--"+k,required=True)
A=P.parse_args();R=A.repo.resolve();O=A.out.resolve();C=A.replayed;F=A.corrected
def git(*a):return subprocess.check_output(["git","-C",str(R),*a])
def rev(ref):return git("rev-parse",ref).decode().strip()
def names(a,b):return tuple(git("diff","--name-only",a,b).decode().splitlines())
def manifest(p):
 out={}
 for l in p.read_text().splitlines():
    sha,n=l.split(maxsplit=1)
    assert re.fullmatch("[a-f0-9]{64}",sha) and n not in out
    out[n]=sha
 return out
assert rev(B+"^{tree}")==BT and rev(C+"^{tree}")==V2 and rev(C+"^")==B
assert rev(F+"^{tree}")==V3 and rev(F+"^")==C and rev("HEAD")==F
assert names(C,F)==(PATH,)
assert not git("status","--porcelain")
before=manifest(Path(__file__).resolve().with_name("precision-v2-source.sha256"))
after=manifest(O/"corrected-source.sha256")
assert len(before)==len(after)==15 and before.keys()==after.keys()
assert before[PATH]==OLD and after[PATH]==NEW
assert names(B,F)==tuple(before)
assert all(before[n]==after[n] for n in before if n!=PATH)
assert (O/"corrected-full.patch").read_bytes()==git("diff","--binary",B,F)
assert (O/"lint-only.patch").read_bytes()==git("diff","--binary",C,F)
with tarfile.open(O/"corrected-source.tar") as t:
 files={m.name.removeprefix("./"):t.extractfile(m).read() for m in t if m.isfile()}
assert files.keys()==after.keys()
for n,h in after.items():
 assert H(git("show",C+":"+n))==before[n]
 assert H(files[n])==h==H(git("show",F+":"+n))==H((R/n).read_bytes())
old=git("show",C+":"+PATH);new=files[PATH]
x=b"for i in mesh.indices().chunks_exact(3) {";y=b"for i in mesh.indices().as_chunks::<3>().0 {"
assert old.count(x)==1 and old.count(y)==0 and old.replace(x,y)==new
source={"status":"PRECISION_V3_SOURCE_GO","base":B,"replayedTree":V2,"corrected":F,"correctedTree":V3,
        "correctionPath":PATH,"oldSha256":OLD,"newSha256":NEW,"sourceFiles":15,
        "directPatchSha256":H((O/"corrected-full.patch").read_bytes()),"sourceTarSha256":H((O/"corrected-source.tar").read_bytes()),
        "historicalV2":"6 text/2 raw PASS, both fmt PASS, wasm Clippy PASS, text Clippy FAIL. Historical only."}
if A.phase=="source":
 print(json.dumps(source,sort_keys=True));raise SystemExit(0)
commands={
"rust-components":["rustup","component","add","rustfmt","clippy"],
"fmt-check-text":["cargo","fmt","--manifest-path","Cargo.toml","--package","tria-text","--","--check"],
"test-text-web":["cargo","test","--locked","-p","tria-text","--lib","web::tests::","--","--nocapture","--test-threads=1"],
"clippy-text":["cargo","clippy","--locked","-p","tria-text","--all-targets","--","-D","warnings"]}
receipts={}
for n,cmd in commands.items():
 assert (O/(n+".command")).read_text().splitlines()==cmd and (O/(n+".exit")).read_bytes()==b"0\n"
 stdout=(O/(n+".stdout")).read_bytes();stderr=(O/(n+".stderr")).read_bytes()
 receipts[n]={"stdoutSha256":H(stdout),"stderrSha256":H(stderr),"exit":0}
 if n=="fmt-check-text":assert not stdout and not stderr
 if n=="clippy-text":
    assert b"Finished `dev` profile" in stderr and not re.search(rb"(?m)^error",stderr)
    warnings=re.findall(rb"(?m)^warning: .+",stderr)
    assert all(w.startswith((b"warning: unused field `authors`",b"warning: workspace (manifest) generated")) for w in warnings)
s=(O/"test-text-web.stdout").read_text()
assert re.findall(r"(?m)^running (\d+) tests?$",s)==["6"]
assert re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==list(NAMES)
assert re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out; finished in [0-9.]+s$",s)==[("6","3")]
print(json.dumps({"status":"NATIVE_PRECISION_V3_GO","source":source,"actualNativeWeb":{"names":list(NAMES),"passed":6,"filtered":3},
 "commandReceipts":receipts,"claim":"Current affected text native tests, text format and text Clippy only; unchanged V2 product/raw/wasm gates remain historical. No Web runtime/build/installed/browser/physical claim."},sort_keys=True))
