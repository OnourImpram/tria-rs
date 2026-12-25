#!/usr/bin/env python3
"""Independent read-only R39 fresh asset, package binding and native receipt replay."""
import ast
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import zipfile

archive, repository, helper_file = map(Path, sys.argv[1:4])
expected_size, expected_hash = int(sys.argv[4]), sys.argv[5]
source = "04ffe8631f285cbea4fd8d1aba6966dad6e6412f"
source_tree = "4acee80649a232c4eacc0783bcbe9b39323d15ea"
helper = "d1b3d5ac2f95aa2b04ffbba5c185bc3d7886f723"
helper_tree = "196aeb786fc6dcc491025e85399e47ec02269450"
def sha(data):
    return hashlib.sha256(data).hexdigest()
def git(*args):
    return subprocess.check_output(["git", "-C", str(repository), *args])
def src(path):
    return git("show", source + ":" + path)
helper_bytes = helper_file.read_bytes()
assert len(helper_bytes) == 153523
assert sha(helper_bytes) == "d59d8c784b5ddf429fe45e8d175ee79f27e819d867ec9a34ef5ad29c4729d31e"
assert git("show", helper + ":.github/workflows/r39-clippy-first-web.yml") == helper_bytes
assert ("parent " + source + "\n") in git("cat-file", "-p", helper).decode()
assert git("rev-parse", source + "^{tree}").decode().strip() == source_tree
helper_text = helper_bytes.decode()
blob = archive.read_bytes()
assert (len(blob), sha(blob)) == (expected_size, expected_hash)
guard_path = "docs/evidence/r38-joint-web-baselines/asset-material-guard.py"
guard_src = src(guard_path)
assert sha(guard_src) == "b39da4619e2ac2048e25a681dc86b9da80266bb1a628f47aa6d9c14143023b2f"
guard = {"__name__": "audit_only"}
exec(compile(guard_src, guard_path, "exec"), guard)

def pins_from_bytes(data):
    out = {}
    for line in data.decode().splitlines():
        h, p = line.strip().split("  ", 1)
        assert p not in out and re.fullmatch("[0-9a-f]{64}", h)
        out[p] = h
    return out

def extract_const(report_label, variable):
    m = re.search(r"(?ms)python3 -B - <<'PY' \| tee \"\$e/" + re.escape(report_label) + r"\.json\"\n(.*?)^          PY\s*$", helper_text)
    assert m, report_label
    from textwrap import dedent
    body = ast.parse(dedent(m[1]))
    return next(ast.literal_eval(t.value) for t in body.body if isinstance(t, ast.Assign) and any(isinstance(n, ast.Name) and n.id == variable for n in t.targets))

def exports(wasm):
    assert wasm[:8] == b"\0asm\1\0\0\0"
    def leb(pos, end):
        n = shift = 0
        while pos < end and shift <= 28:
            b = wasm[pos]; pos += 1; n |= (b & 127) << shift
            if b < 128:
                return n, pos
            shift += 7
        raise ValueError("invalid u32 LEB128")
    pos = 8
    while pos < len(wasm):
        section = wasm[pos]; pos += 1
        size, pos = leb(pos, len(wasm)); end = pos + size
        assert end <= len(wasm)
        if section == 7:
            n, i = leb(pos, end); found = set()
            for _ in range(n):
                count, i = leb(i, end); name = wasm[i:i+count].decode(); i += count
                assert i < end; kind = wasm[i]; i += 1
                _, i = leb(i, end)
                assert name not in found; found.add(name)
                assert kind in (0, 1, 2, 3, 4)
            assert i == end
            return found
        pos = end
    raise AssertionError("missing export section")

with zipfile.ZipFile(io.BytesIO(blob)) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) and z.testzip() is None
    manifest = pins_from_bytes(z.read("SHA256SUMS"))
    manifest = {p.removeprefix("./"): h for p, h in manifest.items()}
    assert len(manifest) == len(names)-1 and set(manifest) == set(names)-{"SHA256SUMS"}
    assert all(sha(z.read(n)) == h for n,h in manifest.items())
    def ev(n): return z.read("evidence/" + n)
    def js(n): return json.loads(ev(n + ".json"))
    assert ev("source.txt").decode().splitlines()[:4] == [helper, helper_tree, source, source_tree]
    assert z.read("source-commit.txt").decode().strip() == source
    pins = pins_from_bytes(ev("source-sha256.txt"))
    joined = pins_from_bytes(ev("joined-source-pins.sha256"))
    assert len(joined) == 116 and all(pins[p] == h for p,h in joined.items())
    match = re.search(r"(?ms)cat <<'PINS' > dist/r39-clippy-first-web/joined-source-pins.sha256\n(.*?)^\s*PINS\s*$", helper_text)
    assert match and pins_from_bytes(match[1].encode()) == joined
    assert all(sha(src(n)) == h for n,h in pins.items())
    assert set(ev("source-after.log").decode().splitlines()) == {p+": OK" for p in pins}
    assert pins["crates/tria/tests/r39_obj_smoothing_material_seam.rs"] == "859ee6aaaa211160edc85e0d197a885c28ddf57c7f999a78299eca4a3b8987ed"
    assert pins["crates/tria/tests/r39_obj_smoothing_unequal_area.rs"] == "17ce3b1033f9271ce65e76ad4af88406519bfc9c7a74803bb70cdabc46afda4b"
    for label in ("core", "tria-wgpu", "tria-wasm", "studio", "showcase-game"):
        assert ev("format-" + label + ".log") == b""
    r39_guard_bytes = ev("r39-obj-smoothing-guard.py")
    assert sha(r39_guard_bytes) == "063ba24557d53f0ab1abd55f16c23c2b87b500ffaec584aeaaa26027c83603bc"
    r39_guard = {"__name__": "audit_only"}
    exec(compile(r39_guard_bytes, "r39-obj-smoothing-guard.py", "exec"), r39_guard)
    assert r39_guard["self_test"]()["passed"] == 12
    pat = r"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;"
    def extract_harness(raw, name):
        start = list(re.finditer(r"(?m)^\s*Running tests/" + name + r"\.rs \([^\n]+\)\s*$", raw))
        assert len(start) == 1
        i = start[0].start()
        end = re.search(pat, raw[i:], re.M); assert end
        line_end = raw.find("\n", i+end.end()); assert line_end >= 0
        return raw[i:line_end+1]
    def checked_test_profiles(report_name, labels, counts, harnesses, ignored, log_prefix):
        report = js(report_name); out = {}
        expected_names = extract_const(report_name, "names")
        expected_vectors = extract_const(report_name, "expected")
        assert len(expected_names) == len(set(expected_names)) == (46 if harnesses == 36 else 19)
        for label, total in zip(labels, counts):
            raw = ev(log_prefix + "-suite-" + label + ".log").decode()
            rows = [tuple(map(int,g)) for g in re.findall(pat,raw,re.M)]
            assert len(rows) == harnesses and sum(r[0] for r in rows) == total
            assert sum(r[2] for r in rows) == ignored and all(r[1] == r[3] == r[4] == 0 for r in rows)
            assert sorted(r[0] for r in rows) == sorted(expected_vectors[label])
            assert not re.search(r"^test result: FAILED\.",raw,re.M)
            assert all(len(re.findall(r"^test " + re.escape(n) + r" \.\.\. ok\s*$", raw,re.M)) == 1 for n in expected_names)
            entry = report["profiles"][label]
            assert entry["passed"] == total and entry["namedCases"] == expected_names and entry["namedPasses"] == len(expected_names)
            assert entry["suitePassCounts"] == [r[0] for r in rows] and entry["suiteIgnoredCounts"] == [r[2] for r in rows] and entry["strictClippyExit"] == 0
            assert "Finished `dev` profile" in ev(log_prefix + "-clippy-" + label + ".log").decode()
            out[label] = {"total": total,"harnesses": harnesses,"ignored":ignored,"named":len(expected_names),"strict":True}
            if harnesses == 36:
                r38 = guard["classify_native"](extract_harness(raw,"r38_gltf_default_material"),0)
                r39 = r39_guard["classify_native"](extract_harness(raw,"r39_obj_smoothing_material_seam"),0)
                assert r38["status"] == r39["status"] == "observed_no_gap"
                assert len(r38["rows"]) == 8 and len(r39["rows"]) == 10
                assert json.loads(json.dumps(r38)) == entry["r38ImplicitMaterialGuard"]
                assert json.loads(json.dumps(r39)) == entry["r39ObjSmoothingGuard"]
                extra = extract_harness(raw,"r39_obj_smoothing_unequal_area")
                assert re.findall(pat,extra,re.M) == [("1","0","0","0","0")]
                assert re.findall(r"(?m)^test (\w+) \.\.\. ok\s*$",extra) == ["r39_obj_unequal_area_nonadjacent_smoothing_groups"]
                assert entry["r39UnequalAreaSupplemental"] == "r39_obj_unequal_area_nonadjacent_smoothing_groups"
                out[label].update(r38Guard=r38["status"],r38Named=8,r39Guard=r39["status"],r39Named=10,r39Supplemental=1)
        return out
    assets = checked_test_profiles("r36-assets-feature-inventory", ("default","no-default","all-features"), (103,97,112),17,0,"r33-assets")
    facade = checked_test_profiles("r35-facade-inventory", ("minimal","default"), (216,225),36,1,"r34-facade")
    for n in ["r34-facade-no-assets","r35-facade-no-assets","r37-facade-no-assets","r38-facade-no-assets","r39-smoothing-no-assets","r39-unequal-area-no-assets"]:
        disabled = ev(n + ".log").decode()
        assert re.findall(pat,disabled,re.M)==[("0","0","0","0","0")] and not re.search(r"^test \w+ \.\.\.",disabled,re.M)
    for n in ["r35-facade-no-assets-clippy","r35-host-raw-nearest-clippy"]:
        assert "Finished `dev` profile" in ev(n + ".log").decode()
    host = ev("r35-host-raw-nearest.log").decode()
    assert re.findall(pat,host,re.M)==[("1","0","0","0","66")]
    assert "test engine_tests::r35_exact_nearest_raw_model_adoption ... ok" in host
    extras = js("r36-raw-mesh-extras-seam")
    assert len(ev("r36-raw-mesh-extras-seam.mjs")) == 7894 and sha(ev("r36-raw-mesh-extras-seam.mjs")) == "476d05755a9c7855e53c23e55a9483e3a31db381e40858744e817c4fbe82eff5"
    assert ev("r36-raw-mesh-extras-seam.stderr.log") == b""
    assert extras["baseAbsence"] is True and len(extras["positiveRows"]) == 16
    assert extras["rejectedWithoutResolveOrSceneChange"] == ["old malformed targetNames","metadata depth","declared external budget"]
    assert len({(r["label"],r["route"]) for r in extras["positiveRows"]}) == 16
    for r in extras["positiveRows"]:
        assert r["vertices"] == r["indices"] == 3 and r["pick"] is True
        assert r["center"] == [255,0,0,255] and r["sha256"] == extras["frameSha256"]
        assert r["route"] in ("external-json","embedded-glb")
        assert r["dependencies"] == r["calls"] == (["mesh.bin"] if r["route"] == "external-json" else [])
    raw = {}
    for label,receipt in [("focused","focused-r38-guard-receipt"),("installed","installed-r38-corrected-classification")]:
        rc=int(ev(label+"-r38-default-material.exit"))
        log=ev(label+"-r38-default-material.log").decode()
        rr=guard["classify_raw"](log,rc)
        assert rr["status"]=="observed_no_gap" and rc==0 and len(rr["rows"])==4 and len(rr["witness"])==2 and json.loads(json.dumps(rr))==js(receipt)["asset"]
        assert all(x["actual"]==x["reference"]==[1,1] for x in rr["witness"])
        raw[label]={"status":rr["status"],"rows":rr["rows"],"witnesses":rr["witness"],"logSha256":sha(log.encode()),"receiptSha256":sha(ev(receipt+".json"))}
    adapt=next(x for x in js("installed-r38-adaptation")["tests"] if x["name"]=="default-material")
    s=src(adapt["path"])
    assert len(s)==5263 and sha(s)==adapt["sourceSha256"]=="144080a0dd006be0a700474c4bfd0e9f126e31e01eb5f2463c3062789c2ebf0d"
    a=s
    for old,new in adapt["pairs"]:
        old,new=old.encode(),new.encode(); assert a.count(old)==1 and new not in a; a=a.replace(old,new)
    assert len(a)==5298 and sha(a)==adapt["adaptedSha256"]=="c2f2311f024a89ecbfeeafa95a3d5e7daae0240e1343ba945a81a6f6e0891a5f"
    assert [i+1 for i,(x,y) in enumerate(zip(s.splitlines(),a.splitlines())) if x!=y]==adapt["changedLines"]==[6,7,8,9,67,68] and a==ev(adapt["adapted"])
    for old,new in reversed(adapt["pairs"]): a=a.replace(new.encode(),old.encode())
    assert a==s
    binding=json.loads(z.read("wasm/BUILD_BINDING.json"))
    before=js("web-inputs-before")
    assert binding["mode"]=="fresh_build" and binding["inputs"]==before["source_snapshot"]
    assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11
    assert binding["inputs"]["sha256"]=="acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c"
    assert all(sha(src(p))==h for p,h in binding["inputs"]["files"].items())
    assert all(sha(z.read(p.removeprefix("packages/tria-web/")))==h for p,h in binding["outputs"].items())
    assert pins_from_bytes(z.read("wasm/SOURCES.sha256"))=={**binding["inputs"]["files"],**binding["outputs"]}
    raw_abi=js("r32-glb-raw-exports")
    for row in raw_abi["rows"]:
        data=z.read(row["path"].removeprefix("./"))
        assert (len(data),sha(data))==(row["bytes"],row["sha256"])
        exported=exports(data)
        cap=row["path"].endswith("_gpu_bg.wasm")
        for fn in ("triaengine_gltf_dependency_names","triaengine_glb_dependency_names","triaengine_load_glb_with"):
            assert (fn in exported)==cap
        assert all(x["present"]==(x["name"] in exported)==cap for x in row["exports"])
    report=json.loads(z.read("npm/web-package-report.json")); tgz=z.read("npm/"+report["archive"])
    assert (len(tgz),sha(tgz))==(report["archiveBytes"],report["archiveSha256"])
    with tarfile.open(fileobj=io.BytesIO(tgz),mode="r:gz") as t:
        fs=[m for m in t.getmembers() if m.isfile()]
        files={m.name.removeprefix("package/"):(m.size,sha(t.extractfile(m).read())) for m in fs}
        assert len(files)==len(fs)==65 and files=={x["path"]:(x["bytes"],x["sha256"]) for x in report["files"]}
        assert all(files[k.removeprefix("packages/tria-web/")][1]==v for k,v in binding["outputs"].items())
    print(json.dumps({"scope":"independent offline audit existing hosted result; no native/browser/GPU runtime","run":51703811442,"job":159831301524,"archiveBytes":len(blob),"archiveSha256":sha(blob),"uniqueMembers":len(names),"memberDigests":len(manifest),"zipCrc":True,"source":source,"helper":helper,"joinedPins":len(joined),"allSourcePins":len(pins),"formatsEmpty":5,"assets":assets,"facade":facade,"noAssetsFixtures":6,"hostRawNearest":{"passed":1,"filtered":66,"strict":True},"rawExtras":{"positive":16,"negative":3,"cpuFrameSha256":extras["frameSha256"],"sourceSha256":sha(ev("r36-raw-mesh-extras-seam.mjs"))},"rawDefaultMaterial":raw,"installedAdaptedInverse":True,"binding":{"inputCount":208,"outputCount":11,"sha256":binding["inputs"]["sha256"]},"rawWasmActualExportSplit":raw_abi,"npm":{"bytes":len(tgz),"sha256":sha(tgz),"members":len(files)}},indent=2))
