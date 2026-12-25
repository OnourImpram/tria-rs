import hashlib, json, pathlib, re, subprocess, zipfile
p=pathlib.Path("tria-evidence/tria-r40-assets-corrected.zip")
raw=p.read_bytes();z=zipfile.ZipFile(p)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert len(raw)==26340 and sha(raw)=="5c1c6e9c186acdb427975c4c3a1da0157b67bcf35194716acd47607b5acfa593"
assert z.testzip() is None
names=z.namelist();assert len(names)==len(set(names))==19
hashes={}
for line in z.read("SHA256SUMS").decode().splitlines():
    h,n=line.split("  ./");assert n not in hashes and sha(z.read(n))==h
    hashes[n]=h
assert set(hashes)==set(names)-{"SHA256SUMS"} and len(hashes)==18
assert hashes["asset-guard.py"]=="ec3a789e7d8bee38b1184128ee95d0cbb142a81e8bb687e46211ac6dbd71b972"
assert z.read("asset-guard.py")==pathlib.Path("tria-evidence/r40-dual-uv-guard.py").read_bytes()
with zipfile.ZipFile("tria-evidence/tria-r40-assets-baseline.zip") as old:
    assert old.read("asset-guard.py")==z.read("asset-guard.py")
    assert old.read("guard-self-test.json")==z.read("guard-self-test.json")
helper,htree,source,stree,parent=z.read("source.txt").decode().splitlines()
assert [helper,htree,source,stree,parent]==[
    "165f32de07ae485e5b6243abe89110f9707e742a",
    "3faf51231c67e48aa1cb07dd7e3409fe89170d3e",
    "3e4497620c6d8baa21d9a3b6942c5156c993fb45",
    "eaac6c88f90c4159f94ac5be26b8586b26fe5dde",
    "5060469085c23c2f6dc7837f748bd9cce11c2cad",
]
assert z.read("launch-head.txt").decode().strip()==helper
assert z.read("helper-paths.txt").decode().splitlines()==[
    ".github/workflows/ci.yml",".github/workflows/r40-corrected-native.yml"
]
def git(*a):
    return subprocess.check_output(["git","-C","tria-r40-source-integrated",*a])
base="1f5a977e8ba2483683a30eb0477fcaf36140da16"
common="d0555936863adf454fa232f2e0ae8fb04f06af80"
assert git("rev-parse",source+"^{tree}").decode().strip()==stree
assert git("cat-file","-p",source).decode().splitlines()[:2]==["tree "+stree,"parent "+parent]
pins={}
for line in z.read("source-pins.tsv").decode().splitlines():
    mode,blob,h,n,f=line.split("\t");b=git("show",source+":"+f)
    assert f not in pins and len(b)==int(n) and sha(b)==h
    assert hashlib.sha1(f"blob {n}\0".encode()+b).hexdigest()==blob
    assert git("ls-tree",source,"--",f).decode().strip()==f"{mode} blob {blob}\t{f}"
    pins[f]=blob
assert len(pins)==147
assert sorted(pins)==z.read("source-paths.txt").decode().splitlines()==sorted(git("diff","--name-only",base,source).decode().splitlines())
fixture="crates/tria/tests/r40_gltf_dual_uv_slots.rs"
assert pins[fixture]=="4258f7ac3979023b3b1515fcf93f7ff175eea69c"
assert git("show",source+":"+fixture)==git("show",common+":"+fixture)
ns={"__name__":"audit"};exec(compile(z.read("asset-guard.py"),"asset-guard.py","exec"),ns)
selftest=(json.dumps(ns["self_test"](),indent=2)+"\n").encode()
assert selftest==z.read("guard-self-test.json")
result=ns["classify_native"](z.read("assets.log").decode(),int(z.read("assets.exit")))
replay=(json.dumps(result,indent=2)+"\n").encode()
assert replay==z.read("classification.json")
assert result["status"]=="observed_no_gap" and result["exit"]==0
assert len(result["rows"])==14 and all(row[1]=="ok" for row in result["rows"])
native={}
gltf_expected={
    "a_map_never_reads_the_wrong_uv_set",
    "a_refused_resource_is_named_and_a_large_one_is_bounded",
    "data_uris_never_reach_the_callback",
    "external_resources_come_from_the_callback",
    "incompatible_uvs_only_affect_the_primitive_that_uses_them",
    "non_base_map_referencing_a_missing_primary_set_is_rejected",
}
new_raw={
    "engine_tests::r40_secondary_uv_view_survives_raw_texture_and_geometry_updates",
    "tests::temporal_owner_only_commits_submitted_engines",
    "tests::temporal_owner_is_move_stable_and_does_not_keep_engine_alive",
}
for label,count in [("prior-gltf",6),("no-assets",0),("raw-host",70)]:
    log=z.read(label+".log").decode()
    assert z.read(label+".exit")==b"0\n"
    assert re.findall(r"(?m)^running (\d+) tests?$",log)==[str(count)]
    assert re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",log)==[(str(count),"0","0","0","0")]
    rows=re.findall(r"(?m)^test ([^\n]+?) \.\.\. (\S+)$",log)
    assert len(rows)==count and len({n for n,_ in rows})==count and all(v=="ok" for _,v in rows)
    assert "panicked at" not in log and "test result: FAILED" not in log
    case_names={n for n,_ in rows}
    if label=="prior-gltf":assert case_names==gltf_expected
    if label=="raw-host":assert new_raw<=case_names
    native[label]={"exit":0,"passed":count,"namesSha256":sha(("\n".join(sorted(case_names))+"\n").encode()),"logSha256":hashes[label+".log"]}
receipt={"noAssetsFixture":0,"hostFull":70,"newExactNames":3}
assert (json.dumps(receipt,indent=2)+"\n").encode()==z.read("raw-host-regression.json")
print(json.dumps({
    "scope":"Independent replay of actual corrected hosted native original; not a new native, lint, formatter or GPU run.",
    "outer_bytes":len(raw),"outer_sha256":sha(raw),"zip_members":len(names),
    "verified_manifest":len(hashes),"immutable_source_pins":len(pins),
    "helper":helper,"source":source,"tree":stree,"original_fixture_blob":pins[fixture],
    "guard_sha256":hashes["asset-guard.py"],"synthetic_guard_controls":json.loads(selftest)["passed"],
    "replay_byte_identical_sha256":sha(replay),"actual_status":result["status"],"rc":result["exit"],
    "original_fixture_passed":14,"original_fixture_names":[row[0] for row in result["rows"]],
    "native":native,"new_raw_exact_names":sorted(new_raw),"raw_host_receipt_sha256":sha(z.read("raw-host-regression.json")),
    "toolchain":z.read("toolchain.txt").decode(),
},indent=2))
