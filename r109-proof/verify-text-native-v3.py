"""Fail closed on any source delta beyond the three actual V2 Clippy fixes."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import tarfile

B="d2ce05970fe1e72fd85031e0190c756adf1bfb98"
BT="4714661f803ed381b5c853979b78e7e261266b55"
V2T="3a73d85c56456da3448b5bfe21cf64f84768060c"
V3T="e44046501c27e4da7be5991bef5fa8d73c969eb9"
CHANGES={
 "crates/tria-text/src/web.rs":(
  "6100341c1b6cbdf2516ac8d62bc89c9e88e98f03c45ce7bbd7413b9046482053",
  "8ff80cd15efa19c59d0e9e29b501eddc3835d5e377c5badd501991a9ae416b82",
  [(b"    if n < 3 || n > MERGED_POINTS {\n",b"    if !(3..=MERGED_POINTS).contains(&n) {\n")]),
 "crates/tria-text/src/web_tests.rs":(
  "a49ed02c08b29fb7c3ff7a5246dca3fbab62b82183116cf704952ef6fe6e4c32",
  "9cb3ffd2982d2f506f89980ccba23c330b52092226099bbf6fbded5bde6e3918",
  [(b"    assert!(short.units.iter().sum::<usize>() <= exact - 1);\n",b"    assert!(short.units.iter().sum::<usize>() < exact);\n")]),
 "crates/tria-wasm/src/geometry/r109_text_tests.rs":(
  "52f7c326b422944a6ccdb0f676d0ad24e6806f8ca511e1df5111b15428fd2d28",
  "f636a813865347807c1dc6e6bd92c44373436191584352eaf9d4657bf258f49e",
  [(b"    let mut next = anchor + 1;\n    for (font, text, opt, bytes) in [\n",b"    for (next, (font, text, opt, bytes)) in (anchor + 1..).zip([\n"),
   (b'        (FONT, "", good, 912.0),\n    ] {\n',b'        (FONT, "", good, 912.0),\n    ]) {\n'),
   (b"        next += 1;\n",b"")]),
}
RAW="geometry::r109_text_tests::r109_text_rejection_is_atomic_across_registry_and_mesh_store"
CAMERA="controls::r84_view_matrix_controls::r84_view_matrix_native_existing_camera_controls"
MARKER="R84_VIEW_MATRIX_NATIVE controls=5 full_crop_exact=true near_far=true rolled=true resize=true complete_rgba=true json_exact=true representation_denial=true no_render_query=true"
WEB={
 "web::tests::r109_web_classification_pair_and_containment_accounting","web::tests::r109_web_flatten_bridge_ear_limits",
 "web::tests::r109_web_native_i_o_and_exact_output_caps","web::tests::r109_web_source_glyf_complexity_rejected_before_draw",
 "web::tests::r109_web_work_budget_exact_and_one_under",
}
LEGACY={"tests::a_glyph_with_too_many_points_is_named","tests::extrude_text_handles_holes_bevels_and_multiline_via_skrifa","tests::extrude_text_rejects_invalid_font_and_options"}
COMMANDS={
 "rust-components":["rustup","component","add","rustfmt","clippy"],
 "fmt-check-text":["cargo","fmt","--manifest-path","Cargo.toml","--package","tria-text","--","--check"],
 "fmt-check-wasm":["cargo","fmt","--manifest-path","crates/tria-wasm/Cargo.toml","--package","tria-wasm","--","--check"],
 "test-text-web":["cargo","test","--locked","-p","tria-text","--lib","web::tests::","--","--nocapture","--test-threads=1"],
 "test-wasm-native":["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib",RAW,"--","--exact","--nocapture","--test-threads=1"],
 "clippy-text":["cargo","clippy","--locked","-p","tria-text","--all-targets","--","-D","warnings"],
 "clippy-wasm-native":["cargo","clippy","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--tests","--","-D","warnings"],
}
def need(ok,msg):
    if not ok: raise SystemExit(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser();p.add_argument("--phase",choices=["source","actual"],required=True)
p.add_argument("--repo",type=pathlib.Path,required=True);p.add_argument("--out",type=pathlib.Path,required=True)
p.add_argument("--replayed",required=True);p.add_argument("--corrected",required=True)
a=p.parse_args();R=a.repo.resolve();O=a.out.resolve();C=a.replayed;F=a.corrected
g=lambda *args:subprocess.check_output(["git","-C",str(R),*args])
d=lambda n:(O/n).read_bytes()
s=lambda n:d(n).decode()
need(g("rev-parse",B+"^{tree}").decode().strip()==BT,"base tree")
need(g("rev-parse",C+"^{tree}",C+"^").decode().split()==[V2T,B],"V2 replay tree or parent")
need(g("rev-parse","HEAD","HEAD^{tree}","HEAD^").decode().split()==[F,V3T,C],"V3 tree or parent")
need(s("replayed-source.txt").splitlines()==[C,V2T,B] and s("corrected-source.txt").splitlines()==[F,V3T,C],"source receipt")
need(not g("status","--porcelain","--untracked-files=all"),"dirty worktree")
diffs=g("diff","--name-status",C,F).decode().splitlines()
need(len(diffs)==3 and set(diffs)=={"M\t"+path for path in CHANGES},"not exactly three scoped files")
for path,(before,after,replacements) in CHANGES.items():
    old=g("show",C+":"+path);new=g("show",F+":"+path)
    need(sha(old)==before and sha(new)==after,"source sha "+path)
    for a1,b1 in replacements:
        need(old.count(a1)==1,"nonunique approved change "+path);old=old.replace(a1,b1)
    need(old==new,"not exact approved equivalent changes "+path)
need(d("clippy-only.patch")==g("diff","--binary",C,F) and d("corrected-full.patch")==g("diff","--binary",B,F),"patch literal mismatch")
def manifest(name):
    out={}
    for line in s(name).splitlines():
        h,path=line.split("  ",1);need(path not in out,"duplicate manifest path");out[path]=h
    return out
prior=manifest("historical/v2-corrected-source.sha256")
need(len(prior)==15,"prior source count")
for path,h in prior.items():
    need(sha(g("show",C+":"+path))==h,"V2 byte mismatch")
    if path not in CHANGES:need(sha(g("show",F+":"+path))==h,"unexpected source change")
current=manifest("corrected-source.sha256")
need(set(current)==set(prior)==set(g("diff","--name-only",B,F).decode().splitlines()),"corrected source path closure")
with tarfile.open(O/"corrected-source.tar","r:") as t:
    files=[m for m in t.getmembers() if m.isfile()]
    need(len(files)==15 and {m.name for m in files}==set(current),"archive path closure")
    need(all(m.isfile() or m.isdir() for m in t.getmembers()),"nonregular archive member")
    for m in files:
        b=t.extractfile(m).read();need(sha(b)==current[m.name] and b==g("show",F+":"+m.name)==(R/m.name).read_bytes(),"archive byte mismatch")
hist="historical/"
historical=json.loads(s(hist+"v2-original-receipt.json"))
need(historical["run"]==53126233780 and historical["job"]==164512377573 and historical["artifact"]==18394944935
 and historical["artifactSha256"]=="f04e8d61a8aa44122154330a0258670f1a4f8d4771eaaf4cd2dccc9e5c2d6b35"
 and historical["outerLogSha256"]=="825521bfcd28896a1f98c5030a33969bfff5fd2ac53a9fb8484873f6685a3cbd","V2 provenance")
for name,digest in {
    "v1-test-text.stdout":"5100b67f72f5aff63585620bd7dad0c7a12adfd66ca08935fa7920795324f704",
    "v2-raw.stdout":"5d4d71d71c49b83db9d664c879115c13f816ead332d7ba8e5f467c8de1784feb",
    "v2-camera.stdout":"b93e27e962aa855c08eb5282acd79bda9a4d098c5c04471ea268ea78842b0355",
    "v2-clippy-text.stderr":"74798459fe37614061baa87a586f8be587dd9dcf03467132b254098a57c76be4",
    "v2-clippy-wasm.stderr":"7bba7ab808ac07b9e72bc9b89d77ec49175582404dfeb935537c9c754ce4ac59",
}.items():need(sha(d(hist+name))==digest,"historical exact hash "+name)
for name in ["v1-test-text","v2-raw","v2-camera","v2-fmt-wasm"]:need(d(hist+name+".exit")==b"0\n","historical success exit")
for name in ["v2-clippy-text","v2-clippy-wasm"]:need(d(hist+name+".exit")==b"101\n","historical failed lint exit")
matches=re.findall(r"^test (.+) \.\.\. ok$",s(hist+"v1-test-text.stdout"),re.M)
need(len(matches)==8 and set(matches)==WEB|LEGACY,"historical V1 names/outcomes")
need("8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out" in s(hist+"v1-test-text.stdout"),"historical V1 summary")
need("test "+RAW+" ... ok\n" in s(hist+"v2-raw.stdout"),"historical V2 raw outcome")
need("test "+CAMERA+" ... "+MARKER+"\nok\n" in s(hist+"v2-camera.stdout"),"historical exact camera marker")
for name in ["v2-raw.stdout","v2-camera.stdout"]:need("1 passed; 0 failed; 0 ignored; 0 measured; 283 filtered out" in s(hist+name),"historical V2 summary")
source={"status":"V3_SOURCE_GO","base":B,"replayedV2":C,"replayedV2Tree":V2T,"corrected":F,"correctedTree":V3T,
 "changedPaths":sorted(CHANGES),"sourceArchiveSha256":sha(d("corrected-source.tar")),"fullPatchSha256":sha(d("corrected-full.patch")),
 "historicalV1NativeTextPassed":8,"historicalV2RawPassed":1,"historicalV2CameraPassed":1,"historicalV2ClippyFailed":2,
 "claim":"historical results not relabelled as V3 runs"}
if a.phase=="source":
    print(json.dumps(source,sort_keys=True));raise SystemExit(0)
need(json.loads(s("source-receipt.json"))==source,"source receipt mismatch")
def command(name):
    need(s(name+".command").splitlines()==COMMANDS[name] and d(name+".exit")==b"0\n","command/exit mismatch "+name)
    return {"stdout":sha(d(name+".stdout")),"stderr":sha(d(name+".stderr"))}
def exact(name,names,filtered):
    command(name);out=s(name+".stdout")
    m=re.findall(r"^test (.+) \.\.\. ok$",out,re.M)
    need(len(m)==len(names) and set(m)==names,"actual native names or outcomes")
    summary=re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;",out,re.M)
    need(summary==[(str(len(names)),str(filtered))],"actual native exact summary")
    need(re.findall(r"^running (\d+) tests?$",out,re.M)==[str(len(names))],"actual native run count")
    return {"names":m,"passed":len(m),"filtered":filtered}
for n in COMMANDS:command(n)
native=exact("test-text-web",WEB,3);raw=exact("test-wasm-native",{RAW},283)
need(not (O/"test-r84-control.command").exists() and not (O/"test-text.command").exists(),"unexpected duplicate historical runtime")
print(json.dumps({"status":"NATIVE_V3_RECOVERY_GO","source":source,"actualNativeWeb":native,"actualNativeRaw":raw,
 "commandReceipts":{k:command(k) for k in COMMANDS},
 "claim":"actual affected native and scoped lint/format gates only; legacy native and camera historical; no generated Web binding/runtime/installed package claim"},sort_keys=True))
