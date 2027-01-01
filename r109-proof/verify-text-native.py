"""Fail-closed, literal source and test-output guard for an isolated native lane."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import tarfile

BASE="d2ce05970fe1e72fd85031e0190c756adf1bfb98"
BASE_TREE="4714661f803ed381b5c853979b78e7e261266b55"
INPUT_TREE="897c5d67fd446f0efd9196147e2cbeb83e540617"
EXPECTED_PATHS={
 "README.md","crates/tria-text/src/lib.rs","crates/tria-text/src/web.rs",
 "crates/tria-text/src/web_tests.rs","crates/tria-wasm/src/geometry.rs",
 "crates/tria-wasm/src/geometry/r109_text_tests.rs","packages/tria-web/README.md",
 "packages/tria-web/src/engine.ts","packages/tria-web/src/types.ts","packages/tria-web/src/views.ts",
 "packages/tria-web/test/r109-text-geometry.test.mjs","packages/tria-web/test/r109-text-geometry.types.ts",
 "packages/tria-web/test/r109-text-parity.test.mjs","packages/tria-web/test/r109-text-safety-supplement.test.mjs",
}
RUST_PATHS={p for p in EXPECTED_PATHS if p.endswith(".rs")}
LEGACY=[
 "tests::a_glyph_with_too_many_points_is_named",
 "tests::extrude_text_handles_holes_bevels_and_multiline_via_skrifa",
 "tests::extrude_text_rejects_invalid_font_and_options",
]
NATIVE=[
 "web::tests::r109_web_classification_pair_and_containment_accounting",
 "web::tests::r109_web_flatten_bridge_ear_limits",
 "web::tests::r109_web_native_i_o_and_exact_output_caps",
 "web::tests::r109_web_source_glyf_complexity_rejected_before_draw",
 "web::tests::r109_web_work_budget_exact_and_one_under",
]
WASM=["geometry::r109_text_tests::r109_text_rejection_is_atomic_across_registry_and_mesh_store"]
COMMANDS={
 "rust-components":["rustup","component","add","rustfmt","clippy"],
 "fmt-text":["cargo","fmt","--manifest-path","Cargo.toml","--package","tria-text"],
 "fmt-wasm":["cargo","fmt","--manifest-path","crates/tria-wasm/Cargo.toml","--package","tria-wasm"],
 "fmt-check-text":["cargo","fmt","--manifest-path","Cargo.toml","--package","tria-text","--","--check"],
 "fmt-check-wasm":["cargo","fmt","--manifest-path","crates/tria-wasm/Cargo.toml","--package","tria-wasm","--","--check"],
 "test-text":["cargo","test","--locked","-p","tria-text","--lib","--","--nocapture","--test-threads=1"],
 "test-wasm-native":["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib",WASM[0],"--","--exact","--nocapture","--test-threads=1"],
 "clippy-text":["cargo","clippy","--locked","-p","tria-text","--all-targets","--","-D","warnings"],
 "clippy-wasm-native":["cargo","clippy","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--tests","--","-D","warnings"],
}
def need(cond,msg):
    if not cond:
        raise SystemExit(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
p=argparse.ArgumentParser()
p.add_argument("--phase",choices=["format","actual"],required=True)
p.add_argument("--repo",type=pathlib.Path,required=True)
p.add_argument("--out",type=pathlib.Path,required=True)
p.add_argument("--unformatted",required=True)
p.add_argument("--base",required=True)
a=p.parse_args(); R=a.repo.resolve(); O=a.out.resolve(); C=a.unformatted
def git(*args):
    return subprocess.check_output(["git","-C",str(R),*args])
def text(name):return (O/name).read_text()
def data(name):return (O/name).read_bytes()
def paths(*args):return git("diff","--name-only",*args).decode().splitlines()
def command(name):
    need(text(name+".command").splitlines()==COMMANDS[name],"command mismatch: "+name)
    need(data(name+".exit")==b"0\n","exit not zero: "+name)
    return {"stdout":sha(data(name+".stdout")),"stderr":sha(data(name+".stderr"))}
need(a.base==BASE,"base argument mismatch")
need(git("rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE,"base tree mismatch")
need(git("rev-parse",C+"^{tree}",C+"^").decode().split()==[INPUT_TREE,BASE],"unformatted tree/parent mismatch")
need(text("unformatted-source.txt").splitlines()==[C,INPUT_TREE,BASE],"unformatted source receipt mismatch")
need(set(paths(BASE,C))==EXPECTED_PATHS and len(paths(BASE,C))==14,"unformatted paths mismatch")
need(text("unformatted-paths.txt").splitlines()==paths(BASE,C),"unformatted path list mismatch")
need(data("unformatted-full.patch")==git("diff","--binary",BASE,C),"unformatted full patch mismatch")
for name in ["rust-components","fmt-text","fmt-wasm"]: command(name)
format_rows=[line.split("\t") for line in text("format-path-status.txt").splitlines()]
need(format_rows and len({r[1] for r in format_rows})==len(format_rows)
 and all(len(r)==2 and r[0]=="M" and r[1] in RUST_PATHS for r in format_rows),"format touched unexpected path")
formatted_paths={row[1] for row in format_rows}
if a.phase=="format":
    need(git("rev-parse","HEAD").decode().strip()==C,"format must still be on unformatted commit")
    need(not git("diff","--cached","--name-only"),"unexpected index changes")
    need(not git("ls-files","--others","--exclude-standard"),"unexpected untracked files")
    need(set(paths())==formatted_paths and data("format-only.patch")==git("diff","--binary"),"format patch/path mismatch")
    print(json.dumps({"status":"FORMAT_SCOPE_GO","unformatted":C,"tree":INPUT_TREE,"formattedPaths":sorted(formatted_paths),
        "formatPatchSha256":sha(data("format-only.patch")),"claim":"path-only formatting admission; not semantic review or native runtime"},sort_keys=True))
    raise SystemExit(0)

F,FT,FP=text("formatted-source.txt").splitlines()
need(FP==C and git("rev-parse","HEAD","HEAD^{tree}","HEAD^").decode().split()==[F,FT,C],"formatted source/parent mismatch")
need(not git("status","--porcelain","--untracked-files=all"),"final worktree dirty")
need(set(paths(BASE,F))==EXPECTED_PATHS and len(paths(BASE,F))==14,"formatted overall scope mismatch")
need(set(paths(C,F))==formatted_paths,"unformatted-to-formatted scope mismatch")
need(data("formatted-only.patch")==data("format-only.patch")==git("diff","--binary",C,F),"format-only patch mismatch")
need(data("formatted-full.patch")==git("diff","--binary",BASE,F),"formatted full patch mismatch")
need(text("formatted-paths.txt").splitlines()==paths(BASE,F),"formatted path list mismatch")
manifest={}
for line in text("formatted-source.sha256").splitlines():
    digest,path=line.split("  ",1)
    need(path not in manifest and path in EXPECTED_PATHS,"unexpected source manifest entry")
    manifest[path]=digest
need(set(manifest)==EXPECTED_PATHS,"source manifest incomplete")
with tarfile.open(O/"formatted-source.tar","r:") as t:
    members=t.getmembers()
    regular=[m for m in members if m.isfile()]
    need(all(m.isfile() or m.isdir() for m in members),"unexpected nonregular archive member")
    need(len(regular)==14 and {m.name for m in regular}==EXPECTED_PATHS,"source archive scope mismatch")
    for m in regular:
        b=t.extractfile(m).read()
        need(b==git("show",F+":"+m.name)==(R/m.name).read_bytes(),"archive/source literal mismatch: "+m.name)
        need(sha(b)==manifest[m.name],"archive manifest mismatch: "+m.name)
for path in EXPECTED_PATHS-RUST_PATHS:
    need(git("show",C+":"+path)==git("show",F+":"+path),"non-Rust bytes changed during formatting: "+path)

def exact_tests(name,expected,filtered):
    command(name)
    out=text(name+".stdout")
    matches=re.findall(r"^test ([^\n]+) \.\.\. (ok|FAILED|ignored)$",out,re.M)
    need(len(matches)==len(expected) and len({m[0] for m in matches})==len(expected),"test names missing/duplicated: "+name)
    need(all(x[1]=="ok" for x in matches) and {x[0] for x in matches}==set(expected),"native test outcome mismatch: "+name)
    summary=re.findall(r"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",out,re.M)
    need(len(summary)==1,"missing unique native summary: "+name)
    passed,failed,ignored,measured,actual_filtered=map(int,summary[0])
    need((passed,failed,ignored,measured)==(len(expected),0,0,0),"native summary mismatch: "+name)
    if filtered is not None:need(actual_filtered==filtered,"unexpected filtered tests")
    need(re.findall(r"^running (\d+) tests?$",out,re.M)==[str(len(expected))],"running test count mismatch")
    return {"names":[x[0] for x in matches],"passed":passed,"filtered":actual_filtered}
for name in ["fmt-check-text","fmt-check-wasm","clippy-text","clippy-wasm-native"]:command(name)
native=exact_tests("test-text",LEGACY+NATIVE,0)
wasm=exact_tests("test-wasm-native",WASM,None)
fmt_receipt=json.loads(text("format-receipt.json"))
need(fmt_receipt=={"status":"FORMAT_SCOPE_GO","unformatted":C,"tree":INPUT_TREE,
                  "formattedPaths":sorted(formatted_paths),"formatPatchSha256":sha(data("format-only.patch")),
                  "claim":"path-only formatting admission; not semantic review or native runtime"},"format receipt mismatch")
print(json.dumps({"status":"NATIVE_FORMAT_TEST_GO","base":BASE,"unformatted":C,"unformattedTree":INPUT_TREE,
    "formatted":F,"formattedTree":FT,"sourceArchiveSha256":sha(data("formatted-source.tar")),
    "formatPatchSha256":sha(data("formatted-only.patch")),"formattedFullPatchSha256":sha(data("formatted-full.patch")),
    "formattedPaths":sorted(formatted_paths),"native":native,"nativeWasmRegistry":wasm,
    "commandReceipts":{k:command(k) for k in COMMANDS},
    "claim":"native actual debug scope only; JS/TS fixtures preserved but not executed; no generated WASM or source/installed package evidence"},sort_keys=True))
