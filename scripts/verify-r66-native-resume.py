#!/usr/bin/env python3
"""Validate immutable R66 V1 actual partial evidence and derive a resume-only continuation.

Original V1 files are never modified. The two failed wrapper records are preserved under
explicit provenance names; the derived wrapper exit is the actual offline replay exit.
The original full-profile runtime is not repeated. Only the original runner suffix runs.
"""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

V1 = "e56557134f676f370ea675725a9eaf42e8877002"
V1_TREE = "1a9de296c38070faeb5372977220d9f012d40668"
PRODUCT = "a7363f69890e6ec1c6b93aa88b340a1c51c60e7f"
PRODUCT_TREE = "5c2778c256a0ad6c46c0cd38761af92e6360e934"
BASE = "7d3a5a56d7a3a470e930f78ccfe04a30d96c20cd"
MANIFEST = "9d2c0b7ec72d3aa5c4a7577404f2b51c1a69c9b60747415d326bea9ca9e2d927"
SUMS = "b2a4046d11762a05dc3fafd8dda56095a4252c155065fe5a21046676e6a940ca"
ORIGINAL = {"artifact": 17902354663, "run": 51923393998, "job": 160535739886,
            "zip_bytes": 2179906, "zip_sha256": "42d1ead60b954d05eae3c40438a1870a7f18c96f03626f1efd52404813c5f0c8",
            "helper": V1, "helper_tree": V1_TREE, "product": PRODUCT, "product_tree": PRODUCT_TREE}
PINS = "39a8f01f2e54964c515cfabb31ae01c2b090afa6047f3b669de3b6120cc04a0c"
RUNNER = "21e4de7f60d49a30010b5b3e7b6ec7d958f6acd69151042d0b9999f53c90b084"
R62 = "bfd58348a14d02c58cf68c0f650e875d2d3e2b8d3e1b5e01170b70d7ab76b012"
R62_JOIN_OLD = "f132d2103cf6dd4471c61260f5e54faef490e7a27c148ff95ed95ea95004a490"
R62_JOIN_NEW = "dbc0f4e23d80df74ba63112872ee1bbf109dab1465b644ce74721769191843fe"
R62_SUMMARY = "f38bfa5f44fb145dd649f8d8b39a28ad2512d16986c14d7a5fe174e42696491e"
FAILED_LOG = "prior-r65/r62-obj-corrected.log"
FAILED_EXIT = "prior-r65/r62-obj-corrected.exit"
RENAMED = {
    "manifest.json": "resume-v1-manifest.json",
    "SHA256SUMS": "resume-v1-SHA256SUMS.txt",
    FAILED_LOG: "resume-v1-failed-r62-wrapper.log",
    FAILED_EXIT: "resume-v1-failed-r62-wrapper.status.txt",
}
ADDED_CRATES = {
    "crates/tria-animation/tests/r66_clip_retime_desired.rs",
    "crates/tria-animation/tests/r66_clip_retime_legacy.rs",
    "crates/tria-animation/tests/r66_clip_retime_support/mod.rs",
    "crates/tria-geometry/tests/r66_ply_face_colors.rs",
    "crates/tria-render/src/display_lut.rs",
    "crates/tria-render/tests/r66_cpu_display_lut_desired.rs",
    "crates/tria-render/tests/r66_cpu_display_lut_legacy.rs",
    "crates/tria-render/tests/r66_display_lut_support/mod.rs",
    "crates/tria-wasm/src/geometry/r66_merge_controls.rs",
    "crates/tria-wasm/src/geometry/r66_merge_tests.rs",
    "crates/tria-wgpu/tests/r66_punctual_authored_range.rs",
    "crates/tria/tests/r66_ply_face_colors.rs",
}


def require(ok, why):
    if not ok:
        raise AssertionError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def record(data):
    return {"bytes": len(data), "sha256": sha(data)}


def write_json(path, data):
    require(not path.exists(), f"fresh output {path.name}")
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def names(root):
    result = set()
    for p in root.rglob("*"):
        require(not p.is_symlink(), f"no symlink {p}")
        if p.is_file():
            result.add(p.relative_to(root).as_posix())
        else:
            require(p.is_dir(), f"no special file {p}")
    return result


def read_manifest(root):
    raw = (root / "manifest.json").read_bytes()
    require(sha(raw) == MANIFEST, "immutable original manifest")
    m = json.loads(raw)
    require(m["scope"] == "complete or partial actual R66 cumulative native evidence", "actual V1 scope")
    files = m["files"]
    require(len(files) == 1641 and names(root) == set(files) | {"manifest.json"}, "complete original file inventory")
    for rel, entry in files.items():
        require(record((root / rel).read_bytes()) == entry, f"immutable original {rel}")
    sums = (root / "SHA256SUMS").read_bytes()
    require(sha(sums) == SUMS, "immutable independent SHA256SUMS")
    pairs = re.findall(r"^([0-9a-f]{64})  \./([^\n]+)$", sums.decode(), re.M)
    require(len(pairs) == len(sums.splitlines()) == 1640 and len(dict((n,h) for h,n in pairs)) == 1640,
            "complete unique SHA256SUMS")
    require({n:h for h,n in pairs} == {n:r["sha256"] for n,r in files.items() if n != "SHA256SUMS"}, "both original manifests exact")
    exits = {p:(root / p).read_bytes() for p in files if p.endswith(".exit")}
    require(len(exits) == 128 and exits[FAILED_EXIT] == b"1\n" and all(b == b"0\n" for p,b in exits.items() if p != FAILED_EXIT),
            "exact sole actual failed wrapper, all 127 prior exit records green")
    fail = (root / FAILED_LOG).read_bytes()
    require(sha(fail) == "80d02d5ec7188f227f3f364bb66c740d53f8165cfe6c58924973c67ad659fe1e" and
            b'File "<stdin>", line 17, in <module>' in fail and fail.endswith(b"AssertionError\n"), "exact original first failure")
    require((root / "checkout-status-after.txt").read_bytes() == b"", "original tracked tree clean")
    return files


def source_check(repo, prior, offline):
    git = lambda *args: subprocess.check_output(["git", "-C", str(repo), *args])
    head = git("rev-parse", "HEAD").decode().strip()
    if offline:
        require(head == V1, "offline audit exact V1 helper")
    else:
        require(git("rev-parse", "HEAD^").decode().strip() == V1, "resume helper must directly extend exact V1")
    require(git("rev-parse", V1 + "^{tree}").decode().strip() == V1_TREE and
            git("rev-parse", V1 + "^").decode().strip() == PRODUCT and
            git("rev-parse", PRODUCT + "^{tree}").decode().strip() == PRODUCT_TREE, "exact original source objects")
    require(git("status", "--porcelain", "--untracked-files=no") == b"", "current source clean")
    require(git("log", "-4", "--format=%H %T %P", V1) == (prior / "checkout.txt").read_bytes(), "original actual checkout")
    require(git("diff", "--name-status", PRODUCT, V1) == (prior / "helper-delta.txt").read_bytes(), "original helper delta")
    pin = repo / "scripts/r66-native-helper/source-helper.sha256"
    require(sha(pin.read_bytes()) == PINS, "immutable exact 141 helper pins")
    pairs = re.findall(r"^([0-9a-f]{64})  ([^\n]+)$", pin.read_text(), re.M)
    require(len(pairs) == 141 and len({p for _,p in pairs}) == 141, "exact pinned helper inventory")
    for digest, rel in pairs:
        require(sha((repo / rel).read_bytes()) == digest, f"unchanged helper source {rel}")
    require((prior / "helper-source-pins.log").read_text().splitlines() == [p + ": OK" for _,p in pairs], "actual prior source pin output")
    require((prior / "cargo.txt").read_bytes() == b"cargo 1.101.0 (6b5fa4792 2026-12-16)\n" and
            sha((prior / "rustc.txt").read_bytes()) == "e582bc0c85af96820a08c387aa34d86f27326eb54e3679012f364798ec954770",
            "exact original Rust1.101 toolchain receipt")
    old = set(git("ls-tree", "-r", "--name-only", BASE, "--", "crates/").decode().splitlines())
    new = set(git("ls-tree", "-r", "--name-only", PRODUCT, "--", "crates/").decode().splitlines())
    require((len(old),len(new)) == (621,633) and not old-new and new-old == ADDED_CRATES, "exact 12 additional crate inputs")
    require(git("show", BASE + ":scripts/artifact_inputs.py") == git("show", PRODUCT + ":scripts/artifact_inputs.py"), "unchanged input closure definition")
    # The actual source preflight is pure: no compiler or build execution.
    actual_preflight = subprocess.check_output([sys.executable, "-B", "scripts/crate_bundle.py", "--preflight"], cwd=repo)
    require(json.loads(actual_preflight) == json.loads((prior/"source-preflight.json").read_bytes()) ==
            json.loads((prior/"prior-r65/assets-r62/preflight.log").read_bytes()), "unchanged current/preflight exact actual records")
    pf = json.loads(actual_preflight)
    require((pf["local_literal_includes"],pf["external_literal_includes"],len(pf["shared_destinations"]),pf["bound_source_files"]) ==
            (76,33,17,645), "exact approved source bound count")
    return {"head":head, "tree":git("rev-parse","HEAD^{tree}").decode().strip(),
        "added_crate_inputs": {rel:record(git("show",PRODUCT+":"+rel)) for rel in sorted(new-old)},
        "current_source_preflight":pf, "original_helper_pins":len(pairs)}


def replay_splitter(repo, prior):
    results = {}
    with tempfile.TemporaryDirectory() as temp:
        t = pathlib.Path(temp)
        for mode,stem,pview,profile in (("debug","r66-actual","r65-actual","debug-full"), ("release","r66-release-six","r65-release-six","release-six")):
            inv = t / f"r66-{mode}-inventory.json"
            cmd=[sys.executable,"-B","scripts/verify-r66-native-full.py",str(prior/(stem+".log")),str(prior/(stem+".exit")),
                 "--profile",profile,"--extract",str(t/"r66-targets"),"--ply-slices",str(t/"r66-ply-slices"),
                 "--prior-view",str(t/(pview+".log")),"--prior-exit",str(t/(pview+".exit")),"--receipt",str(inv),
                 "--r63-guard","scripts/verify-r63-native-full.py","--r65-guard","scripts/verify-r65-native-full.py",
                 "--ply-guard","scripts/r66-native-helper/ply/verify-r66-ply-face-colors.py"]
            r=subprocess.run(cmd,cwd=repo,capture_output=True)
            require(r.returncode==0 and r.stderr==b"" and r.stdout==(prior/f"r66-{mode}-inventory.log").read_bytes(), f"{mode} exact original inventory stdout")
            require(inv.read_bytes()==(prior/inv.name).read_bytes(),f"{mode} exact original receipt")
            for ext in (".log",".exit"):
                require((t/(pview+ext)).read_bytes()==(prior/"prior-r65"/(pview+ext)).read_bytes(),f"{mode} prior full derived bytes")
            j=json.loads(inv.read_bytes())
            results[mode]={"actual_raw_sha256":j["actual_raw_sha256"],"full_counts":j["full_counts"],"groups":j["full_groups"],"markers":j["new_markers"],"receipt_sha256":sha(inv.read_bytes())}
        for dirname,n in (("r66-targets",11),("r66-ply-slices",12)):
            a,b=t/dirname,prior/dirname
            require(len(names(a))==n and names(a)==names(b),f"{dirname} exact full replay inventory")
            require(all((a/p).read_bytes()==(b/p).read_bytes() for p in names(a)),f"{dirname} exact full replay bytes")
    return results


def stage(repo, prior, root, runner_path, offline):
    files=read_manifest(prior)
    source=source_check(repo,prior,offline)
    splits=replay_splitter(repo,prior)
    require(not root.exists(), "fresh derived resume directory")
    root.mkdir(parents=True)
    for rel in sorted(set(files)|{"manifest.json"}):
        target=root/RENAMED.get(rel,rel)
        target.parent.mkdir(parents=True,exist_ok=True)
        require(not target.exists(),"no resume path collision")
        shutil.copyfile(prior/rel,target)
    # Re-run the four frozen guards over V1 actual scoped raw logs. They are
    # not executions of the native targets, and their output must be byte-exact.
    e=root/"prior-r65/assets-r62"
    old=repo/"scripts/r62-obj-baseline-receipts"
    guard=repo/"scripts/verify-r62-obj-writer.py"
    replays={}
    for lane in ("geometry","facade"):
        for profile in ("debug","release"):
            name=lane+"-"+profile
            cmd=[sys.executable,"-B",str(guard),lane,str(e/(name+".log")),"0","--baseline",str(old/(name+"-receipt.json"))]
            r=subprocess.run(cmd,capture_output=True)
            require(r.returncode==0 and r.stderr==b"" and r.stdout==(e/(name+"-receipt.json")).read_bytes(),f"{name} exact immutable actual guard replay")
            replays[name]=record(r.stdout)
    original=(repo/"scripts/run-r62-obj-writer-corrected.sh").read_bytes()
    require(sha(original)==R62,"exact original R62 wrapper source")
    body=original.split(b"""python3 -B - "$E" "$old" <<'PY'\n""",1)[1].split(b"\nPY\n",1)[0]+b"\n"
    require(sha(body)==R62_JOIN_OLD,"exact old inline join source")
    fixed=body.replace(b'assert preflight["bound_source_files"] == 633',b'assert preflight["bound_source_files"] == 645')
    require(sha(fixed)==R62_JOIN_NEW,"sole approved numeric pin correction")
    cmd=[sys.executable,"-B","-",str(e),str(old)]
    first=subprocess.run(cmd,input=body,capture_output=True)
    require(first.returncode==1 and not first.stdout and b'File "<stdin>", line 17' in first.stderr and b"AssertionError" in first.stderr,"exact original failure independently replayed")
    require(not (e/"corrected-asset-summary.json").exists(),"original failed join produced no summary")
    second=subprocess.run(cmd,input=fixed,capture_output=True)
    require(second.returncode==0 and not second.stderr and sha(second.stdout)==R62_SUMMARY and
            second.stdout==(e/"corrected-asset-summary.json").read_bytes(),"corrected pure actual R62 join passes")
    # These paths are an explicitly derived continuation. The replacement exit
    # is an actual offline join exit, never a replacement for the failed V1 raw.
    (root/FAILED_LOG).write_bytes(second.stdout)
    (root/FAILED_EXIT).write_bytes(f"{second.returncode}\n".encode())
    (root/"resume-r62-original-replay.stderr").write_bytes(first.stderr)
    (root/"resume-r62-corrected-join.py.txt").write_bytes(fixed)
    write_json(root/"resume-v1-audit.json", {
        "schema":"tria-r66-resume-only-v1",
        "classification":"exact_v1_actual_inputs_and_offline_r62_pin_replay_pass",
        "original":ORIGINAL, "original_manifest_sha256":MANIFEST, "original_sums_sha256":SUMS,
        "original_member_count":1642, "original_exit_records":128, "original_green_exits":127,
        "original_failed_wrapper":FAILED_EXIT,"original_failed_wrapper_exit":1,
        "raw_retained_with_explicit_renames":RENAMED,"source":source,"complete_full_profile_replays":splits,
        "offline_only":{"old_join_sha256":R62_JOIN_OLD,"old_join_actual_replay_exit":first.returncode,
            "new_join_sha256":R62_JOIN_NEW,"new_join_actual_replay_exit":second.returncode,
            "new_join_summary_sha256":sha(second.stdout),"four_actual_scoped_receipts_byte_exact":replays},
        "scope":"Derived continuation of immutable V1 actual evidence. No full or R62 native runtime repeated. Subsequent original suffix runs in this new host."
    })
    raw=(repo/"scripts/run-r66-combined-native.sh").read_bytes()
    require(sha(raw)==RUNNER,"exact original cumulative runner")
    lines=raw.splitlines(keepends=True)
    require(len(lines)==279 and lines[158].startswith(b"capture r62-obj-corrected ") and lines[159].startswith(b"receipt r62-old-new-bind ") and lines[-1].startswith(b"receipt_root r66-joined-guard "), "exact resume boundaries")
    # Repeat no previous runtime. Keep the verbatim function definitions, a
    # fresh independently digest-pinned official tar for remaining reference
    # checks, and every original command after the failed wrapper.
    resumed=b"".join(lines[:8]+lines[11:41]+lines[81:86]+lines[159:])
    require(not runner_path.exists(),"fresh derived suffix runner")
    runner_path.write_bytes(resumed)
    write_json(root/"resume-runner-binding.json",{
        "original_runner_sha256":RUNNER,"derived_runner_sha256":sha(resumed),
        "exact_original_line_intervals_in_order":[[1,8],[12,41],[82,86],[160,279]],
        "excluded_previous_full_and_scoped_native_runtime":True,
        "reacquired_official_reference_only_for_remaining_controls":True,
    })
    verify_retention(prior,root,False)


def verify_retention(prior,root,final):
    files=read_manifest(prior)
    for rel in set(files)|{"manifest.json"}:
        stored=root/RENAMED.get(rel,rel)
        require(stored.is_file() and not stored.is_symlink() and stored.read_bytes()==(prior/rel).read_bytes(),f"original retained bytes {rel}")
    require((root/FAILED_EXIT).read_bytes()==b"0\n" and sha((root/FAILED_LOG).read_bytes())==R62_SUMMARY,"actual offline-only replacement wrapper")
    require((root/"prior-r65/assets-r62/corrected-asset-summary.json").read_bytes()==(root/FAILED_LOG).read_bytes(),"exact actual offline join summary")
    if final:
        exits={p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob("*.exit")}
        require(len(exits)==264 and all(v==b"0\n" for v in exits.values()),"exact final joined exit inventory")
        j=json.loads((root/"r66-joined-guard.json").read_bytes())
        require(j["classification"]=="all_r66_native_exact_scoped_controls_pass","unchanged final native joined guard")
        write_json(root/"resume-retention.json",{"classification":"exact_original_all_1642_files_and_final_264_exit_inventory",
                   "original_retained_files":1642,"explicit_original_path_renames":RENAMED,
                   "final_joined_guard_sha256":sha((root/"r66-joined-guard.json").read_bytes()),"final_actual_exit_records":264})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior",type=pathlib.Path,required=True)
    p.add_argument("--root",type=pathlib.Path,required=True)
    p.add_argument("--source",type=pathlib.Path)
    p.add_argument("--emit-runner",type=pathlib.Path)
    p.add_argument("--offline-audit",action="store_true")
    p.add_argument("--verify-retention",action="store_true")
    a=p.parse_args()
    if a.verify_retention:
        require(a.source is None and a.emit_runner is None and not a.offline_audit,"retention only")
        verify_retention(a.prior.resolve(),a.root.resolve(),True)
    else:
        require(a.source is not None and a.emit_runner is not None,"stage exact source and fresh runner")
        stage(a.source.resolve(),a.prior.resolve(),a.root.resolve(),a.emit_runner.resolve(),a.offline_audit)


if __name__=="__main__":
    main()
