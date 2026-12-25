"""Reproduce independent audit of R40 actual native test-only baseline ZIPs.

No native execution: verify original provider archives, exact manifest and source
lineage, separate legacy success and expected additive-API compile diagnostic,
and replay the immutable owner guard. Inputs are original ZIPs and guard bytes.
"""
import base64
import hashlib
import io
import json
import re
import stat
import sys
import zipfile
from pathlib import Path

sha = lambda data: hashlib.sha256(data).hexdigest()
SOURCE = "d0555936863adf454fa232f2e0ae8fb04f06af80"
TREE = "acb109a1fde682b0c29e6d585cf1ccf61b9ec34d"
PARENT = "1f5a977e8ba2483683a30eb0477fcaf36140da16"
HELPER = "bb50786e0bc87689776e7613967d6ef58d1ca68c"
HELPER_TREE = "29c591845ffcad037201117e3bdf80be38667667"
HELPER_WORKFLOW_SHA256 = "08909b4d7ad938305a480706ec30f8cc2ea343a65efad7155d6de46f4dbd0157"
PINS = ["100644\t329651a0932b56b52be26c9a6a170cff9bdff1c1\t059deb4ed85d9d4fcc11e9c2c10694d20858603ed751c55450aa1e6eddc5a051\t15342\tcrates/tria-physics/tests/r40_filtered_raycast.rs","100644\t1b32ca8de1d5413e9ebfd9b6fb0eb42d24c653c1\te19e001b8fa3c5aca10960f693ca69f19ccb52a53b389c370b513fa9689a9bb3\t7154\tcrates/tria-physics/tests/r40_raycast_legacy_controls.rs","100644\tb82df669df4c29b9898fea29a35392fbf35a01e9\td87b7d0d86bbb94fe2b363bc1d23063fc943eae982467fff56e9de43c6430092\t24498\tcrates/tria-wgpu/tests/r40_orthographic_transparency_order.rs","100644\t4258f7ac3979023b3b1515fcf93f7ff175eea69c\t31607e91ce21a508a3cae3b8e778891e1b77f123dc0428150bd3df6eb0bfe89c\t33292\tcrates/tria/tests/r40_gltf_dual_uv_slots.rs","100644\t28cb8f80a6486f97e406864b34b2c6038625ff10\t17b65019acc220abadcf4ed4edd425b358b85eefc813f1ffce17f22634e09009\t4479\tdocs/R40_GENERATED_CRATE_MEMBER_CONTENT.md","100644\tf7cbcd00801ee8b558bc7262f105f7941c79cf01\tbb1e0830b68d5d9d974584654565239e67dd5e1d2bd4a2a3472c147e6d4a714f\t6496\tdocs/R40_ORTHOGRAPHIC_TRANSPARENCY_ORDER_DESIGN.md","100644\td4325d47f235bca4aace21e3e81805aa27b2eda4\t83a89e7ab69b05e90320122f2f9c5a9de8a68aa70cdeff0230987c8c6b7af6d5\t10862\tdocs/R40_TEMPORAL_ENGINE_OWNER.md","100644\t794f0348fddfe780f8bcb74fef2763c208492204\t6d6732d9bb82a683a31b157fecbe91c8291d20065161624b3282c2708dbc81d4\t8543\tdocs/R40_VIDEOFRAME_TEXTURE_INTEROP.md","100644\t1d49051837f02115ebe837b23560ef5dbd8bca98\tffcc10bbae57a7ac50fde45650ea3b76f5396a3406161541dd26259437e2d987\t6522\tdocs/evidence/r40-filtered-native-ray/README.md","100644\t80f5ec26e5c521075d0052aa6401a6c3d802bb87\t522e99ec10e772bb6c0bb1aee38fa4ec10625f8d3e19e0e51c344cad5ac9a61a\t7875\tdocs/evidence/r40-filtered-native-ray/guard-self-test.py","100644\t82f27598e5c486bf41a486ba1888853b8c15a748\t3a07fe86cf3a8acf0ea28e5e9f6ae90824b70129d384b0a66125765a61d669df\t15068\tdocs/evidence/r40-filtered-native-ray/guard.py","100644\te9078dbd48e875fe9fc73a2bb1616f09fa3d7965\t25bd63f8d30cc6d6554fd9b390ec76c078cfb72fbc47745b474c00ea00d3096b\t1155\tdocs/evidence/r40-filtered-native-ray/parser-only-preflight.json","100644\tb6a11a44a5e38a254d183b41c6c4e62088c4daac\tdb89a0e379955e95ff041336df153ca0c398c6f2b857fa535ff3ada60f65c870\t4796\tscripts/r40-videoframe-package.cjs","100644\t4c6d8f57e77012fb7128199ecb184e878025567c\t992f286ac34fbfbdde143e543da872587c06fed8edda146ca727f0d8468cb625\t15402\tscripts/r40-videoframe-texture-fixture.mjs","100644\t3cf83edf7940310880260c336027347446f2706c\t47a56044e1b40dc9e928e34c07e4a1127561154cf869c95df54d4308b87bf8b4\t22814\tscripts/verify-r40-generated-crate-member-content.py","100644\t0cb5c641f9fd2e44397fcef0d1c748979b6f86fd\tbb8fa658675b318d6724e72a5f2e9a79d7666d67369ed8c416d706bc21247b1e\t11507\tscripts/verify-r40-orthographic-transparency.py","100644\t0f3d1da5d301c4a237b340a5fc2feb5a6af61308\t511e4606923dcf6baf6ec63657b23d4140cd455b1c4e7097eabb22e7e407cfb5\t22626\tscripts/verify-r40-videoframe-receipt.py","100644\tbdd69f0c51f896c3e74a6bc09e911656ef83483e\tc9e617bb2667b3e36b49a17a6b38c63c662524d4af7aa72290eebcbfeebc8d47\t9146\tscripts/verify-videoframe-textures.cjs","100644\td5818efbe1e0157236b75810770644369ca1bf3a\t33a35e025be9125e6749627040083ddde34521644eae4123b1bc7424893bc1bf\t7911\tscripts/verify-videoframe-types.cjs","100644\t78f515192ed33a521c6c608bca2419f199ba0875\t8587f420d87484a3735f94d3b1dabbce7a15d329084c1323c870c9b20d1a2d24\t25790\tscripts/verify-webgpu-temporal-owner-receipt.py","100644\te2d9f0ecb7b9e0686ca2b914f460dd8acc51ffb9\tecb07a34818f13353c3fd31c94d670850d918ad84b9f09b7fb17458d9c29fff6\t29844\tscripts/verify-webgpu-temporal-owner.cjs"]
PATHS = sorted(row.split("\t")[-1] for row in PINS)
GUARD_SHA256 = "3a07fe86cf3a8acf0ea28e5e9f6ae90824b70129d384b0a66125765a61d669df"
PREFLIGHT_SHA256 = "25bd63f8d30cc6d6554fd9b390ec76c078cfb72fbc47745b474c00ea00d3096b"
ARTIFACTS = {
    "debug": (17819850446, 159856390323, 8521, "e7fd67b4708a11a7933afb0235c50a76b8c101e2c954a40c0063c6eb0e46af2e"),
    "release": (17819412304, 159856390231, 8523, "67b12c3dbdde2d0c70bda7246f461cc063706b3a7531a16e88255c9244cafa24"),
}


def audit(raws, guard, preflight):
    assert sha(guard) == GUARD_SHA256 and sha(preflight) == PREFLIGHT_SHA256
    expected_preflight = json.loads(preflight)
    assert expected_preflight["positive"] == 3 and expected_preflight["negative"] == 22
    ns = {"__name__": "original_guard_replay"}
    exec(compile(guard, "<exact original pinned guard>", "exec"), ns)
    profiles, common, markers = {}, {}, {}
    names_expected = {
        "SHA256SUMS", "api.exit", "api.jsonl", "api.stderr",
        "classification.json", "guard-self-test.log", "helper-paths.txt",
        "launch-head.txt", "legacy.exit", "legacy.log", "profile.txt",
        "source-paths.txt", "source-pins.tsv", "source.txt", "toolchain.txt",
    }
    for profile, raw in raws.items():
        artifact, job, length, digest = ARTIFACTS[profile]
        assert len(raw) == length and sha(raw) == digest
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = z.namelist()
            assert z.testzip() is None and len(names) == len(set(names)) == 15
            assert set(names) == names_expected
            assert all(
                not x.is_dir() and stat.S_IFMT(x.external_attr >> 16) in (0, stat.S_IFREG)
                and not x.filename.startswith("/") and ".." not in x.filename.split("/")
                for x in z.infolist()
            )
            manifest = {}
            for line in z.read("SHA256SUMS").decode("utf-8").splitlines():
                h, name = line.split("  ./")
                assert name not in manifest and sha(z.read(name)) == h
                manifest[name] = h
            assert len(manifest) == 14 and set(manifest) == set(names) - {"SHA256SUMS"}
            assert z.read("source.txt").decode().splitlines() == [
                HELPER, HELPER_TREE, SOURCE, TREE, PARENT
            ]
            assert z.read("launch-head.txt").decode().strip() == HELPER
            assert z.read("helper-paths.txt").decode().splitlines() == [
                ".github/workflows/ci.yml", ".github/workflows/r40-guarded-native-baselines.yml"
            ]
            assert z.read("source-pins.tsv").decode().splitlines() == PINS and len(PINS) == 21
            assert z.read("source-paths.txt").decode().splitlines() == PATHS
            assert z.read("profile.txt").decode().strip() == profile
            assert json.loads(z.read("guard-self-test.log")) == expected_preflight
            toolchain = z.read("toolchain.txt").decode()
            assert "rustc 1.101.0 (4fe83d837 2026-12-22)" in toolchain
            assert "cargo 1.101.0 (6b5fa4792 2026-12-16)" in toolchain
            lc, ac = int(z.read("legacy.exit")), int(z.read("api.exit"))
            assert (lc, ac) == (0, 101)
            ll = z.read("legacy.log").decode("utf-8")
            ao = z.read("api.jsonl").decode("utf-8")
            ae = z.read("api.stderr").decode("utf-8")
            receipt = ns["classify"]("baseline", ll, lc, ao, ae, ac)
            b = (json.dumps(receipt, indent=2) + "\n").encode()
            assert b == z.read("classification.json")
            assert receipt["verdict"] == "legacy_positive_api_absent"
            assert receipt["legacy"]["runtime_exit"] == 0
            assert receipt["legacy"]["tests"] == list(ns["LEGACY_TESTS"])
            assert len(receipt["legacy"]["controller_rows"]) == 24
            assert len(receipt["legacy"]["precise_controls"]) == 3
            assert len(receipt["legacy"]["surface_rows"]) == 4
            assert receipt["legacy"]["invalid_controls"] == 6
            assert receipt["api"]["status"] == "expected_additive_method_absent"
            assert receipt["api"]["code"] == "E0599" and receipt["api"]["primary_line"] == 15
            events = [json.loads(line) for line in ao.splitlines() if line.strip()]
            e0599 = [
                event for event in events
                if event["reason"] == "compiler-message"
                and (event.get("message", {}).get("code") or {}).get("code") == "E0599"
            ]
            assert len(e0599) == 1
            target = e0599[0]["target"]["name"]
            assert target == "r40_filtered_raycast"
            diagnostic = e0599[0]["message"]
            assert diagnostic["level"] == "error"
            primary = [span for span in diagnostic["spans"] if span.get("is_primary")]
            assert len(primary) == 1 and primary[0]["line_start"] == 15
            assert primary[0]["text"][0]["text"] == "    world.raycast_filtered(origin, direction, limit, include)"
            assert [event["success"] for event in events if event["reason"] == "build-finished"] == [False]
            assert not any(event["reason"] == "compiler-artifact" and event.get("target",{}).get("name") == target for event in events)
            marks = re.findall(r"R40_LEGACY_[^\n]+", ll)
            assert len(marks) == 34
            markers[profile] = marks
            common[profile] = {
                "legacy": {k: v for k, v in receipt["legacy"].items() if not k.endswith("sha256")},
                "api": {k: v for k, v in receipt["api"].items() if not k.endswith("sha256")},
                "verdict": receipt["verdict"],
            }
            profiles[profile] = {
                "artifact": artifact, "job": job, "bytes": length, "sha256": digest,
                "members": 15, "manifest_members": 14, "crc": True, "source_pins": 21,
                "manifest_sha256": sha(z.read("SHA256SUMS")),
                "classification_sha256": sha(b), "replay_byte_exact": True,
                "legacy_runtime_exit": lc, "legacy_test_counts": [3, 0, 0],
                "controller_rows": 24, "precise_controls": 3, "surface_rows": 4,
                "invalid_controls": 6, "legacy_raw_log_sha256": sha(z.read("legacy.log")),
                "api_compile_exit": ac, "api_stdout_sha256": sha(z.read("api.jsonl")),
                "api_stderr_sha256": sha(z.read("api.stderr")),
                "diagnostic": {"code": "E0599", "target": target,
                               "primary_line": 15, "message": diagnostic["message"]},
                "marker_rows": len(marks), "all_member_hashes": manifest,
            }
    assert profiles.keys() == ARTIFACTS.keys()
    assert common["debug"] == common["release"]
    assert markers["debug"] == markers["release"]
    return {
        "run": 51711464604, "source": SOURCE, "tree": TREE, "parent": PARENT,
        "helper": HELPER, "helper_tree": HELPER_TREE, "helper_workflow_sha256": HELPER_WORKFLOW_SHA256,
        "guard_sha256": GUARD_SHA256, "preflight_sha256": PREFLIGHT_SHA256,
        "profiles": profiles, "common_result": common["debug"],
        "all_34_legacy_markers_identical": True,
        "legacy_marker_sha256": sha((json.dumps(markers["debug"], indent=2) + "\n").encode()),
        "scope": "Actual positive legacy runtime and exact separate missing additive API observation; no legacy runtime defect, no new API runtime or fix claim.",
    }


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("usage: audit.py DEBUG_ZIP RELEASE_ZIP GUARD_PY PREFLIGHT_JSON")
    print(json.dumps(audit({"debug": Path(sys.argv[1]).read_bytes(),
                            "release": Path(sys.argv[2]).read_bytes()},
                           Path(sys.argv[3]).read_bytes(), Path(sys.argv[4]).read_bytes()), indent=2))
