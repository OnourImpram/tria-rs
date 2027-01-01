"""V2 recovery guard: prove one test-only correction to V1 formatted source."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import tarfile

B="d2ce05970fe1e72fd85031e0190c756adf1bfb98"
BT="4714661f803ed381b5c853979b78e7e261266b55"
V1T="c03218f62d6b77d2b8ae68bbcce6fae029977e21"
V2T="3a73d85c56456da3448b5bfe21cf64f84768060c"
R84="crates/tria-wasm/src/controls/r84_view_matrix_controls.rs"
OLD=b"    let world = |x, y, z| if rolled { [y, -x, z] } else { [x, y, z] };\n"
NEW=b"    let world = |x: f32, y: f32, z: f32| if rolled { [y, -x, z] } else { [x, y, z] };\n"
WASM="geometry::r109_text_tests::r109_text_rejection_is_atomic_across_registry_and_mesh_store"
CAMERA="controls::r84_view_matrix_controls::r84_view_matrix_native_existing_camera_controls"
MARKER="R84_VIEW_MATRIX_NATIVE controls=5 full_crop_exact=true near_far=true rolled=true resize=true complete_rgba=true json_exact=true representation_denial=true no_render_query=true"
V1NAMES={
 "tests::a_glyph_with_too_many_points_is_named","tests::extrude_text_handles_holes_bevels_and_multiline_via_skrifa",
 "tests::extrude_text_rejects_invalid_font_and_options",
 "web::tests::r109_web_classification_pair_and_containment_accounting","web::tests::r109_web_flatten_bridge_ear_limits",
 "web::tests::r109_web_native_i_o_and_exact_output_caps","web::tests::r109_web_source_glyf_complexity_rejected_before_draw",
 "web::tests::r109_web_work_budget_exact_and_one_under",
}
COMMANDS={
 "rust-components":["rustup","component","add","rustfmt","clippy"],
 "fmt-check-wasm":["cargo","fmt","--manifest-path","crates/tria-wasm/Cargo.toml","--package","tria-wasm","--","--check"],
 "test-wasm-native":["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib",WASM,"--","--exact","--nocapture","--test-threads=1"],
 "test-r84-control":["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib",CAMERA,"--","--exact","--nocapture","--test-threads=1"],
 "clippy-text":["cargo","clippy","--locked","-p","tria-text","--all-targets","--","-D","warnings"],
 "clippy-wasm-native":["cargo","clippy","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--tests","--","-D","warnings"],
}
def need(ok,msg):
    if not ok: raise SystemExit(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def camera_output_exact(out):
    """Accept only exact libtest marker placements and one exact named outcome."""
    lines=out.splitlines()
    prefix="test "+CAMERA+" ... "
    test_lines=[i for i,line in enumerate(lines) if re.match(r"^test .+ \.\.\. ",line)]
    if len(test_lines)!=1 or out.count(MARKER)!=1:
        return False
    i=test_lines[0]
    if lines[i]==prefix+"ok":
        return lines.count(MARKER)==1
    if lines[i]==prefix+MARKER:
        return lines[i+1:i+2]==["ok"] and lines.count(MARKER)==0
    if lines[i]==prefix:
        return lines[i+1:i+3]==[MARKER,"ok"] and lines.count(MARKER)==1
    return False
p=argparse.ArgumentParser();p.add_argument("--phase",choices=["source","actual"],required=True)
p.add_argument("--repo",type=pathlib.Path,required=True);p.add_argument("--out",type=pathlib.Path,required=True)
p.add_argument("--replayed",required=True);p.add_argument("--corrected",required=True)
a=p.parse_args();R=a.repo.resolve();O=a.out.resolve();C=a.replayed;F=a.corrected
g=lambda *args:subprocess.check_output(["git","-C",str(R),*args])
d=lambda n:(O/n).read_bytes()
s=lambda n:d(n).decode()
need(g("rev-parse",B+"^{tree}").decode().strip()==BT,"base tree")
need(g("rev-parse",C+"^{tree}",C+"^").decode().split()==[V1T,B],"V1 replay tree or parent")
need(g("rev-parse","HEAD","HEAD^{tree}","HEAD^").decode().split()==[F,V2T,C],"V2 tree or parent")
need(s("replayed-source.txt").splitlines()==[C,V1T,B] and s("corrected-source.txt").splitlines()==[F,V2T,C],"source receipt mismatch")
need(not g("status","--porcelain","--untracked-files=all"),"dirty source")
need(g("diff","--name-status",C,F).decode().splitlines()==["M\t"+R84],"not one test-only file")
old=g("show",C+":"+R84);new=g("show",F+":"+R84)
need(sha(old)=="7c0e5f82bf0bb2676d32cd9065c65b56c5561a84db9029789c573e49041f25c8","old blob sha")
need(sha(new)=="442e2caa7ca5fa745eaf46df81af5e7d8173921007ad453fedd1b80defe4ebef","new blob sha")
need(old.count(OLD)==1 and old.replace(OLD,NEW)==new,"not exact one-line type annotation")
need(d("type-only.patch")==g("diff","--binary",C,F) and d("corrected-full.patch")==g("diff","--binary",B,F),"patch bytes mismatch")
prior=s("historical-v1/v1-formatted-source.sha256").splitlines()
manifest={}
for line in prior:
    digest,path=line.split("  ",1);need(path not in manifest,"duplicate source path");manifest[path]=digest
need(len(manifest)==14,"V1 source count")
for path,digest in manifest.items():
    need(sha(g("show",C+":"+path))==sha(g("show",F+":"+path))==digest,"V1 unchanged source mismatch: "+path)
need(set(g("diff","--name-only",B,F).decode().splitlines())==set(manifest)|{R84},"corrected overall scope mismatch")
need(s("corrected-paths.txt").splitlines()==g("diff","--name-only",B,F).decode().splitlines(),"corrected path list")
current={}
for line in s("corrected-source.sha256").splitlines():
    digest,path=line.split("  ",1);need(path not in current,"duplicate corrected source path");current[path]=digest
need(set(current)==set(manifest)|{R84},"corrected manifest set")
with tarfile.open(O/"corrected-source.tar","r:") as t:
    files=[m for m in t.getmembers() if m.isfile()]
    need(len(files)==15 and {m.name for m in files}==set(current),"corrected archive path set")
    need(all(m.isfile() or m.isdir() for m in t.getmembers()),"nonregular archive entry")
    for m in files:
        b=t.extractfile(m).read();need(sha(b)==current[m.name] and b==g("show",F+":"+m.name)==(R/m.name).read_bytes(),"archive/source mismatch")
hist="historical-v1/"
original=json.loads(s(hist+"v1-original-receipt.json"))
need(original["run"]==53124683651 and original["job"]==164507572079 and original["artifact"]==18394549461
 and original["artifactBytes"]==256892 and original["artifactSha256"]=="47dd919ab9b19aa66b51a74898639c6ae30a172de7970c8cd211d3ec9d3cf606"
 and original["outerLogSha256"]=="b50e25247e4c825591265688bd592bf8ac4341c18be54375c8ea051bcd3babd9","historical original provenance")
need(sha(d(hist+"v1-test-text.stdout"))=="5100b67f72f5aff63585620bd7dad0c7a12adfd66ca08935fa7920795324f704","V1 native stdout hash")
need(sha(d(hist+"v1-test-wasm-native.stderr"))=="13341f4774280fe6151ebc7cf1fe66c86511b22a227090fa2312eca40ba5693b","V1 failure stderr hash")
need(d(hist+"v1-test-text.exit")==b"0\n" and d(hist+"v1-test-wasm-native.exit")==b"101\n","historical exit distinction")
v1matches=re.findall(r"^test (.+) \.\.\. ok$",s(hist+"v1-test-text.stdout"),re.M)
need(len(v1matches)==8 and set(v1matches)==V1NAMES,"historical native names")
need("8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out" in s(hist+"v1-test-text.stdout"),"historical native summary")
need(s(hist+"v1-test-wasm-native.stderr").count("error[E0282]: type annotations needed")==1 and
 "src/controls/r84_view_matrix_controls.rs:261:18" in s(hist+"v1-test-wasm-native.stderr"),"historical error mismatch")
source={"status":"CORRECTED_SOURCE_GO","base":B,"replayedV1":C,"replayedV1Tree":V1T,"corrected":F,"correctedTree":V2T,
 "sourceArchiveSha256":sha(d("corrected-source.tar")),"fullPatchSha256":sha(d("corrected-full.patch")),
 "historicalV1":{"run":53124683651,"job":164507572079,"artifact":18394549461,"nativeTextPassed":8,"rawTestExecuted":False,
 "note":"historical actual native text was unchanged by V2; no V2 rerun or V2-native-text runtime claim"}}
if a.phase=="source":
    print(json.dumps(source,sort_keys=True));raise SystemExit(0)
need(json.loads(s("source-receipt.json"))==source,"source receipt mismatch")
def command(name):
    need(s(name+".command").splitlines()==COMMANDS[name] and d(name+".exit")==b"0\n","command/exit mismatch "+name)
    return {"stdout":sha(d(name+".stdout")),"stderr":sha(d(name+".stderr"))}
def exact(name,test):
    command(name);out=s(name+".stdout")
    if test==CAMERA:
        # Require the exact marker line, or its exact placement on the named
        # test line. Substrings in unrelated log text are not evidence.
        need(camera_output_exact(out),"exact camera test and marker placement")
    else:
        need(re.findall(r"^test (.+) \.\.\. ok$",out,re.M)==[test],"exact native test name/outcome")
    need(re.findall(r"^running (\d+) tests?$",out,re.M)==["1"],"native run count")
    summary=re.findall(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;",out,re.M)
    need(len(summary)==1,"native summary")
    return {"name":test,"passed":1,"filtered":int(summary[0])}
for n in COMMANDS:command(n)
raw=exact("test-wasm-native",WASM);camera=exact("test-r84-control",CAMERA)
need(camera_output_exact(s("test-r84-control.stdout")),"exact camera control marker")
need(not (O/"test-text.command").exists(),"unexpected V2 healthy native text rerun")
print(json.dumps({"status":"NATIVE_V2_RECOVERY_GO","source":source,"nativeRawActual":raw,"r84CameraActual":camera,
 "commandReceipts":{k:command(k) for k in COMMANDS},"claim":"actual native raw and affected control only; historical V1 native text separately retained; no generated Web binding, source/installed package, or release GO"},sort_keys=True))
