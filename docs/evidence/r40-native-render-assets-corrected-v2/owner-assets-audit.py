import hashlib, json, pathlib, re, subprocess, zipfile
p=pathlib.Path("tria-evidence/tria-r40-assets-corrected-v2.zip")
raw=p.read_bytes();z=zipfile.ZipFile(p)
sha=lambda b:hashlib.sha256(b).hexdigest()
assert len(raw)==27919 and sha(raw)=="4684958e50e69fa365e28ffa90d1dcf308a7283bc08baf5ab237328af2e1db3a"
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
    "b99a58a61ed480d16ed3ede34c529710cc3cd140",
    "2a55a2c6b9821088d92bd0ca94ae822322b9b186",
    "42b72ee86f9f196d18907980d4de66056026e03c",
    "f959b0595333e811af9968dfc07052afda35e2da",
    "a9084e2a67371c96db82b94ed9f1f677ff85f446",
]
assert z.read("launch-head.txt").decode().strip()==helper
assert z.read("helper-paths.txt").decode().splitlines()==[
    ".github/workflows/ci.yml",".github/workflows/r40-corrected-native-v2.yml"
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
assert len(pins)==167
assert sorted(pins)==z.read("source-paths.txt").decode().splitlines()==sorted(git("diff","--name-only",base,source).decode().splitlines())
fixture="crates/tria/tests/r40_gltf_dual_uv_slots.rs"
assert pins[fixture]=="22ff8bb9ed9aaef85afd511757c218f56648ecea"
original=git("show",common+":"+fixture)
normalized=git("show",source+":"+fixture)
assert sha(original)=="31607e91ce21a508a3cae3b8e778891e1b77f123dc0428150bd3df6eb0bfe89c"
assert sha(normalized)=="991e24194528c35ab30bf88bfc8691ebe42ee218ca1238351a509aa84c48ed94"
# Independently retain exact invoked named tests and literal source data. Rustfmt
# may add grouping braces/trailing commas; no token-identity claim beyond data.
raw_strings=lambda b:re.findall(rb'r(#+)"(.*?)"\1',b,re.S)
assert raw_strings(original)==raw_strings(normalized)
named=lambda b:re.findall(rb'(?m)^fn (r40_dual_uv_\w+)\(',b)
assert named(original)==named(normalized) and len(named(normalized))==14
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
v1=zipfile.ZipFile("tria-evidence/tria-r40-assets-corrected.zip")
assert sha(pathlib.Path("tria-evidence/tria-r40-assets-corrected.zip").read_bytes())=="5c1c6e9c186acdb427975c4c3a1da0157b67bcf35194716acd47607b5acfa593"
same_members=["asset-guard.py","guard-self-test.json","classification.json","raw-host-regression.json"]
same_members += [n+".exit" for n in ("assets","prior-gltf","no-assets","raw-host")]
assert all(z.read(n)==v1.read(n) for n in same_members)
logs=["assets.log","prior-gltf.log","no-assets.log","raw-host.log"]
row_pattern=rb'(?m)^test [^\n]+? \.\.\. (?:ok|FAILED|ignored)$'
assert all(re.findall(row_pattern,z.read(n))==re.findall(row_pattern,v1.read(n)) for n in logs)
assert all(z.read(n)!=v1.read(n) for n in logs)
print(json.dumps({
    "scope":"Independent replay of actual normalized V2 corrected hosted native original; not a new native, lint, formatter or GPU run.",
    "outer_bytes":len(raw),"outer_sha256":sha(raw),"zip_members":len(names),
    "verified_manifest":len(hashes),"immutable_source_pins":len(pins),
    "helper":helper,"source":source,"tree":stree,"normalized_fixture_blob":pins[fixture],
    "original_fixture_blob":"4258f7ac3979023b3b1515fcf93f7ff175eea69c",
    "v1_equal_semantic_members":same_members,"v1_same_named_rows_different_raw_logs":logs,
    "guard_sha256":hashes["asset-guard.py"],"synthetic_guard_controls":json.loads(selftest)["passed"],
    "replay_byte_identical_sha256":sha(replay),"actual_status":result["status"],"rc":result["exit"],
    "original_fixture_passed":14,"original_fixture_names":[row[0] for row in result["rows"]],
    "native":native,"new_raw_exact_names":sorted(new_raw),"raw_host_receipt_sha256":sha(z.read("raw-host-regression.json")),
    "toolchain":z.read("toolchain.txt").decode(),
},indent=2))
