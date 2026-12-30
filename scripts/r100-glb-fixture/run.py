#!/usr/bin/env python3
"""One test-only proof against exact ordinary V2; never build or rebind Web."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HOST = Path(__file__).resolve().parents[2]
SOURCE = "ced370b814494be4f4d18af7566dee84c81375c0"
TREE = "022fcc91b6e57a5c467b50282fa64d3f65901506"
PARENT = "6c4ca8b91596c63e7fdd111d4c52e3d1835b9aa0"
FIXTURE = "crates/tria/tests/glb_round_trip.rs"
EXPORTER = "crates/tria/src/export.rs"
FOCUSED = "crates/tria/tests/r100_unlit_glb.rs"
EXPECTED = {
    FIXTURE: "aa6483f2a8961eeda365365ca7ce698a4a0ed03f58ce117a5dfa12fa66bf02a1",
    EXPORTER: "0621920ea38078eeffd0260f45b39d1298ce194f0613f54a0856bb18f9c88446",
    FOCUSED: "351ea33f82f5b2d4614f5da907511d940e418cc2997c5002d0d0e0ab628acee2",
}
PATCH = "scripts/r100-glb-fixture/fixture.patch"
PATCH_SHA = "5907839b93d041d8938a677e68cd60e4019c9dff767c4ddb699e336d62a163c2"
PROPOSED_SHA = "787d5434a2f23dd4fe3907521fe8bbfa9216ef3134efa75868bc9f23f4710cdf"
WEB_DIGEST = "8b2aa69098e7683b125a47801f650db5fa5d5318ffc419eefb0e50aecf8151b3"
CONTROL = {".github/workflows/ci.yml", "scripts/r100-glb-fixture/run.py", PATCH}
TESTS = {
    "a_bad_value_is_either_named_or_written_in_a_valid_form",
    "a_hard_spot_edge_and_a_right_angle_stay_within_the_rules",
    "a_mesh_without_normals_opens_at_any_size",
    "a_node_that_cannot_be_placed_is_named",
    "a_texture_transform_moves_its_own_map_and_no_other",
    "images_are_written_in_the_color_space_of_their_slot",
    "joints_of_a_skin_share_a_root",
    "light_errors_name_the_light_the_field_and_the_limit",
    "original_mixed_material_stages_have_explicit_unlit_wire_boundaries",
    "varied_stages_come_back_the_same",
}


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def txt(repo, *args):
    return git(repo, *args).decode().strip()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_row(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")


def capture(repo, out, label, argv):
    env = {**os.environ, "CARGO_TERM_COLOR": "never"}
    print("R100_GLB_FIXTURE_COMMAND", label, json.dumps(argv), flush=True)
    result = subprocess.run(argv, cwd=repo, env=env, capture_output=True)
    (out / f"{label}.stdout").write_bytes(result.stdout)
    (out / f"{label}.stderr").write_bytes(result.stderr)
    (out / f"{label}.exit").write_text(f"{result.returncode}\n")
    row = {"command": argv, "exit": result.returncode,
           "stdout": file_row(out / f"{label}.stdout"),
           "stderr": file_row(out / f"{label}.stderr")}
    dump(out / f"{label}.json", row)
    print(result.stdout.decode(errors="replace"), end="", flush=True)
    print(result.stderr.decode(errors="replace"), end="", flush=True)
    print("R100_GLB_FIXTURE_EXIT", label, result.returncode, flush=True)
    return row


def check_snapshot(repo, out, label):
    # Use the actual source-controlled closure implementation, not an assumed
    # path-prefix shortcut. Inventory identical before/after fixture-only diff.
    sys.path.insert(0, str(repo / "scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    names = {name for name, _ in project(root=repo)}
    snaps = {kind: input_snapshot(repo, names, kind) for kind in ("web", "studio", "crates")}
    assert len(snaps["web"]["files"]) == 440 and snaps["web"]["sha256"] == WEB_DIGEST
    assert len(snaps["studio"]["files"]) == 332
    assert FIXTURE not in snaps["web"]["files"] and FIXTURE not in snaps["studio"]["files"]
    assert FIXTURE in snaps["crates"]["files"]
    # Keep full original input manifests for independent readback, not just totals.
    dump(out / f"{label}-input-snapshots.json", snaps)
    return snaps


def parsed_test(out, label, row):
    assert row["exit"] == 0, f"{label}: test command did not pass"
    text = (out / f"{label}.stdout").read_text()
    assert re.findall(r"(?m)^running (\d+) tests$", text) == ["10"]
    names = re.findall(r"(?m)^test ([a-zA-Z0-9_]+) \.\.\. ", text)
    assert len(names) == 10 and set(names) == TESTS, names
    assert re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", text) == [("10","0","0","0","0")]
    # Successful nocapture libtest prefixes the first printed line with the
    # test name. Every original positive seed must have actually been visited.
    seeds = [int(n) for n in re.findall(r"(?m)^(?:test varied_stages_come_back_the_same \.\.\. )?seed (\d+)$", text)]
    assert seeds == list(range(1, 601)), (label, len(seeds))
    hostile = re.findall(r"hostile GLB seeds: export rejected (\d+), valid write/read (\d+), named ingestion rejection (\d+)", text)
    assert len(hostile) == 1
    named, written, ingest = map(int, hostile[0])
    assert named > 500 and written > 500 and ingest > 0 and named + written + ingest == 3000
    observed = re.findall(r"original material seeds: transmission (\d+), emissive (\d+), accepted (\d+) \(unlit (\d+), physical (\d+)\)", text)
    assert len(observed) == 1
    transmission, emissive, accepted, unlit, physical = map(int, observed[0])
    assert min(transmission, emissive, accepted, unlit, physical) > 0
    assert transmission + emissive + accepted == 600
    return {"actualTests": sorted(names), "actualPassed": 10, "legalSeedIndices": seeds,
            "hostile": {"namedExportDenials": named, "validWriteRead": written, "typedIngestionDenials": ingest},
            "original": {"typedTransmissionDenials": transmission, "typedEmissiveDenials": emissive,
                         "acceptedStages": accepted, "acceptedUnlitDraws": unlit, "acceptedPhysicalDraws": physical}}


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: run.py EXACT_V2_CHECKOUT FRESH_EVIDENCE_DIR")
    repo, out = (Path(v).resolve() for v in sys.argv[1:])
    out.mkdir(parents=True, exist_ok=False)
    rows = {}
    try:
        head = os.environ["GITHUB_SHA"]
        assert os.environ["GITHUB_REF"] == "refs/heads/proof/r100-glb-fixture-v3"
        assert os.environ["SOURCE_COMMIT"] == SOURCE and os.environ["SOURCE_TREE"] == TREE
        assert txt(HOST,"rev-parse","HEAD") == head
        assert txt(HOST,"show","-s","--format=%P","HEAD").split() == [SOURCE]
        assert set(txt(HOST,"diff","--name-only",SOURCE,"HEAD").splitlines()) == CONTROL
        assert txt(repo,"rev-parse","HEAD") == SOURCE
        assert txt(repo,"rev-parse","HEAD^{tree}") == TREE
        assert txt(repo,"show","-s","--format=%P","HEAD").split() == [PARENT]
        assert not txt(repo,"status","--porcelain","--untracked-files=all")
        assert sha((HOST / PATCH).read_bytes()) == PATCH_SHA
        controls = {}
        for name in sorted(CONTROL):
            raw=(HOST/name).read_bytes()
            assert raw == git(HOST,"show",head+":"+name)
            controls[name]={**file_row(HOST/name), "gitBlob": txt(HOST,"rev-parse",head+":"+name)}
        for name, expected in EXPECTED.items():
            assert sha((repo/name).read_bytes()) == expected
            assert (repo/name).read_bytes() == git(repo,"show",SOURCE+":"+name)
        dump(out/"source-before.json", {"hostCommit":head,"hostTree":txt(HOST,"rev-parse","HEAD^{tree}"),
             "sourceCommit":SOURCE,"sourceTree":TREE,"sourceParent":PARENT,"sourceInputs":EXPECTED,
             "controlFiles":controls,"scope":"fixture only; actual stable format, targeted strict lint, native tests and MSRV; no Web/Studio build or ordinary release"})
        shutil.copyfile(repo/FIXTURE,out/"fixture-original.rs")
        shutil.copyfile(HOST/PATCH,out/"fixture-input.patch")
        pre=check_snapshot(repo,out,"before")
        rows["web-before"]=capture(repo,out,"web-before",["python3","-B","scripts/web_sources.py"])
        assert rows["web-before"]["exit"] == 0
        assert b"Fresh Web binding matches current sources and both module output inventories." in (out/"web-before.stdout").read_bytes()
        subprocess.run(["git","apply","--check",str(HOST/PATCH)],cwd=repo,check=True)
        subprocess.run(["git","apply",str(HOST/PATCH)],cwd=repo,check=True)
        assert txt(repo,"diff","--name-only") == FIXTURE
        assert sha((repo/FIXTURE).read_bytes()) == PROPOSED_SHA
        shutil.copyfile(repo/FIXTURE,out/"fixture-proposed.rs")
        rows["rust-version"]=capture(repo,out,"rust-version",["rustc","-Vv"])
        rows["format-version"]=capture(repo,out,"format-version",["rustfmt","-V"])
        rows["clippy-version"]=capture(repo,out,"clippy-version",["cargo","clippy","-V"])
        rows["msrv-version"]=capture(repo,out,"msrv-version",["rustc","+1.88.0","-Vv"])
        rows["format"]=capture(repo,out,"format",["rustfmt","--edition","2024",FIXTURE])
        assert all(rows[label]["exit"] == 0 for label in ("rust-version","format-version","clippy-version","msrv-version","format"))
        assert b"rustc 1.88.0" in (out/"msrv-version.stdout").read_bytes()
        assert txt(repo,"diff","--name-only") == FIXTURE
        shutil.copyfile(repo/FIXTURE,out/"fixture-formatted.rs")
        (out/"fixture-formatted.patch").write_bytes(git(repo,"diff","--binary","--",FIXTURE))
        subprocess.run(["git","add","--",FIXTURE],cwd=repo,check=True)
        # Commit only the isolated test-only source to bind the exact tree.
        # Existing source release metadata is intentionally unchanged, since this
        # is not a package or candidate. Root refreshes BUNDLE/SHA when integrating.
        subprocess.run(["git","-c","user.name=Tria proof","-c","user.email=proof@tria.invalid",
                        "commit","--no-gpg-sign","-m","R100 GLB test-only fixture proof"],cwd=repo,check=True)
        proof=txt(repo,"rev-parse","HEAD")
        proof_tree=txt(repo,"rev-parse","HEAD^{tree}")
        assert txt(repo,"show","-s","--format=%P","HEAD").split() == [SOURCE]
        assert txt(repo,"diff","--name-only",SOURCE,proof) == FIXTURE
        assert not txt(repo,"status","--porcelain","--untracked-files=all")
        formatted=file_row(repo/FIXTURE)
        dump(out/"source-after.json",{"parent":SOURCE,"proofCommit":proof,"proofTree":proof_tree,
              "onlyChangedFile":FIXTURE,"formatted":{**formatted,"gitBlob":txt(repo,"rev-parse","HEAD:"+FIXTURE)},
              "exporter":EXPECTED[EXPORTER],"focusedR100Test":EXPECTED[FOCUSED]})
        post=check_snapshot(repo,out,"after")
        assert pre["web"]==post["web"] and pre["studio"]==post["studio"]
        assert set(pre["crates"]["files"])==set(post["crates"]["files"])
        assert {name for name in pre["crates"]["files"] if pre["crates"]["files"][name]!=post["crates"]["files"][name]}=={FIXTURE}
        assert post["crates"]["files"][FIXTURE]==formatted["sha256"]
        assert json.loads((repo/"packages/tria-web/wasm/BUILD_BINDING.json").read_text())["inputs"]==post["web"]
        rows["web-after"]=capture(repo,out,"web-after",["python3","-B","scripts/web_sources.py"])
        assert rows["web-after"]["exit"] == 0
        assert b"Fresh Web binding matches current sources and both module output inventories." in (out/"web-after.stdout").read_bytes()
        commands={
            "format-check":["rustfmt","--edition","2024", "--check",FIXTURE],
            "strict-clippy":["cargo","clippy","--locked","-p","tria","--all-features","--test","glb_round_trip","--","-D","warnings"],
            "debug":["cargo","test","--locked","-p","tria","--all-features","--test","glb_round_trip","--","--nocapture","--test-threads=1"],
            "release":["cargo","test","--locked","-p","tria","--all-features","--release","--test","glb_round_trip","--","--nocapture","--test-threads=1"],
            "msrv-check":["cargo","+1.88.0","check","--locked","-p","tria","--all-features","--test","glb_round_trip"],
        }
        # Preserve all actual command receipts even when one fails; validation
        # takes place only after the commands (no retry and no second test run).
        for label,argv in commands.items():
            rows[label]=capture(repo,out,label,argv)
        assert all(row["exit"]==0 for row in rows.values())
        debug=parsed_test(out,"debug",rows["debug"])
        release=parsed_test(out,"release",rows["release"])
        assert debug==release, "fixture observations differ across native profiles"
        assert not txt(repo,"status","--porcelain","--untracked-files=no")
        assert file_row(repo/FIXTURE)==formatted
        for name in (EXPORTER,FOCUSED):
            assert sha((repo/name).read_bytes())==EXPECTED[name]
        actual={"proofCommit":proof,"proofTree":proof_tree,"sourceParent":SOURCE,"sourceParentTree":TREE,
                "formattedFixture":formatted,"actualNamedCommands":rows,"debug":debug,"release":release,
                "webInputsIdentical":True,"studioInputsIdentical":True,"crateClosureOnlyChangedTest":True,
                "webCompilerRan":False,"studioCompilerRan":False,"success":True}
        dump(out/"verification.json",actual)
        print("R100_GLB_FIXTURE_VERIFIED",json.dumps({k:v for k,v in actual.items() if k not in {"actualNamedCommands","debug","release"}},sort_keys=True),flush=True)
        print("R100_GLB_FIXTURE_COUNTS",json.dumps({k:v for k,v in debug.items() if k!="legalSeedIndices"},sort_keys=True),flush=True)
    except Exception as exc:
        dump(out/"integrity-error.json",{"type":type(exc).__name__,"message":str(exc),"actualNamedCommands":rows})
        raise
    finally:
        manifest=out/"SHA256SUMS"
        manifest.write_text("".join(f"{sha(p.read_bytes())}  ./{p.relative_to(out).as_posix()}\n"
            for p in sorted(out.rglob("*")) if p.is_file() and p!=manifest))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
