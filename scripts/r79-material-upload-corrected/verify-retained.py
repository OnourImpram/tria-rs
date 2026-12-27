#!/usr/bin/env python3
"""Strict immutable old replay and selected actual retained native test controls."""
import argparse, hashlib, json, re
from pathlib import Path

H = lambda b: hashlib.sha256(b).hexdigest()

def need(ok, why):
    if not ok:
        raise AssertionError(why)

def old(folder):
    need(folder.is_dir() and not folder.is_symlink(), "old artifact directory")
    entries = list(folder.rglob("*"))
    need(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in entries), "old regular entries")
    names = {p.relative_to(folder).as_posix() for p in entries if p.is_file()}
    need(len(names) == 215, "old exact member count")
    manifest = (folder / "SHA256SUMS").read_bytes()
    need(H(manifest) == "2b3d54501df24c261f724e203a08e2ced3d1a6c38272de32c88b0be0d9212c6e", "immutable old manifest")
    listed = {}
    for line in manifest.decode().splitlines():
        digest, name = line.split("  ", 1)
        need(name.startswith("./") and not Path(name[2:]).is_absolute() and ".." not in Path(name[2:]).parts and name[2:] not in listed, "old manifest name")
        listed[name[2:]] = digest
    need(set(listed) == names - {"SHA256SUMS"} and len(listed) == 214, "old exact manifest set")
    need(all(H((folder / p).read_bytes()) == d for p, d in listed.items()), "immutable old complete contents")
    need(H((folder / "actual.log").read_bytes()) == "8bd4a917b66ca8a3b91bc1a76e96eef14c0ab7b7cef6bfce750f4d63dffd330a" and H((folder / "receipt.json").read_bytes()) == "d4d3454f096f208ce6929395822c064ce4a147bf3066cdfd2154573546cae6e4", "immutable actual old receipt and log")
    need((folder / "terminal.txt").read_bytes() == b"pure=0\nactual=101\nguard=0\n", "old exact actual red terminal")
    guard = (Path(__file__).parent / "verify.py").read_bytes()
    need(H(guard) == "d7dc3f255b27e5f33c5f8be98f2dbb4e53b82667bab9b3fcc4590d88a11a948b", "same frozen old guard")
    ns = {"__name__": "old_exact_replay"}
    exec(compile(guard, "verify.py", "exec"), ns)
    need((json.dumps(ns["pure"](), sort_keys=True) + "\n").encode() == (folder / "pure.log").read_bytes(), "literal old pure replay")
    log = (folder / "actual.log").read_bytes()
    raw = folder / "raw"
    result = ns["verify"](log.decode(), lambda name: (raw / name).read_bytes(), {p.name for p in raw.iterdir()}, "legacy", 101)
    result["actualLogSHA256"] = H(log)
    need((json.dumps(result, indent=2, sort_keys=True) + "\n").encode() == (folder / "receipt.json").read_bytes(), "literal host old full raw and receipt replay")
    need((json.dumps({k: v for k, v in result.items() if k not in ("raw", "adapters")}, sort_keys=True) + "\n").encode() == (folder / "guard.log").read_bytes(), "literal old guard output replay")
    return {"verified": True, "artifact": 17965776618, "run": 52083610760, "files": 215, "raw": 204, "manifestSHA256": H(manifest), "receiptSHA256": H((folder / "receipt.json").read_bytes()), "oldExit": 101, "targets": 18, "healthy": 33}

def adjacent(folder):
    groups = {
        "mirror": ("draw_upload::tests::sequential_id_prefix_reuses_shrink_and_growth_within_high_water", "draw_upload::tests::record_mirror_replays_exactly_one_dirty_span_into_simulated_gpu_memory", "draw_upload::tests::randomized_dirty_records_never_leave_stale_bytes_or_split_writes"),
        "draw-uploads": ("incremental_draw_uploads_match_fully_invalidated_reference",),
        "material-interning": ("shared_and_unique_texture_bindings_draw_identical_full_and_downlevel_pixels",),
        "rejected-backend": ("gpu::post_residency_tests::rejected_backend_frame_does_not_advance_temporal_history",),
        "consumed-backend": ("gpu::post_residency_tests::consumed_backend_diagnostic_still_invalidates_temporal_history",),
    }
    result = {}
    for name, tests in groups.items():
        data = (folder / (name + ".log")).read_bytes()
        log = data.decode()
        need((folder / (name + ".exit")).read_bytes() == b"0\n" and "panicked at" not in log, "actual adjacent successful exit " + name)
        # --nocapture can print witness lines after the test name but before
        # the terminal 'ok'; exact selected function and final summary are required.
        need(len(re.findall(r"(?m)^running " + str(len(tests)) + " tests?$", log)) == 1, "actual adjacent selected nonzero count " + name)
        need(all(len(re.findall(r"(?m)^test " + re.escape(t) + r" \.\.\. ", log)) == 1 for t in tests), "exact adjacent selected names " + name)
        need(len(re.findall(r"(?m)^test result: ok\. " + str(len(tests)) + r" passed; 0 failed; 0 ignored;", log)) == 1, "adjacent actual success summary " + name)
        if name == "material-interning":
            need(log.count("shared vs unique binding exact pixel parity") == 3, "three actual existing material modes")
        if name == "consumed-backend":
            need(re.search(r"actual real backend callback drained by public diagnostic, adapter .*device_type: Cpu.*backend: Vulkan.*next valid after consumed fault differs 0 pixels", log), "actual consumed callback exact final pixels")
        result[name] = {"logSHA256": H(data), "logBytes": len(data), "tests": list(tests)}
    return {"verified": True, "groups": result, "tests": sum(len(v) for v in groups.values()), "qualification": "Actual existing independent native assertions; no historical raw byte claim or hardware speed inference."}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("kind", choices=("old", "adjacent"))
    p.add_argument("folder", type=Path)
    a = p.parse_args()
    print(json.dumps((old if a.kind == "old" else adjacent)(a.folder), sort_keys=True))

if __name__ == "__main__":
    main()
