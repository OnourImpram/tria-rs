#!/usr/bin/env python3
"""Independent archive-only audit of one genuine R42 cold vendor provider artifact."""
import argparse
import hashlib
import json
import pathlib
import re
import stat
import subprocess
import tempfile
import tomllib
import zipfile

p=argparse.ArgumentParser()
p.add_argument("archive",type=pathlib.Path)
p.add_argument("archive_sha")
p.add_argument("archive_bytes",type=int)
p.add_argument("artifact_id",type=int)
p.add_argument("repo",type=pathlib.Path)
p.add_argument("conclusion",choices=("success","failure","cancelled","timed_out"))
a=p.parse_args()
SOURCE="b22349b6b7ebc1eccd8b2c56a3c695fff0964f9e"
TREE="3eb4b16c448f11515ce714fec7aed9f95cfeda85"
PARENT="4ebf794943e9264361b0d315de9578185a9e42a3"
HELPER="642f221dd4a89f674d46058b67a16621007d3215"
HELPER_TREE="8de27c72079547cd2036561d851d7273e8f2806a"
HELPER_SHA="1afa12bc7fd296a9f48de3a4c13ddfc4eecaaa33099a241daa0d4b8108e76cc3"
GUARD_SHA="c68c017fefbedb916173def5d22f73948a111a1749a1b5775fb44c1cb56696cc"
RUN=51736185282
JOB=159936253830
def sha(data):return hashlib.sha256(data).hexdigest()
def digest(value):return sha(json.dumps(value,sort_keys=True,separators=(",",":")).encode())
def g(*args):return subprocess.check_output(["git","-C",str(a.repo),*args])
def t(*args):return g(*args).decode().strip()
assert t("rev-parse",SOURCE+"^{tree}")==TREE
assert t("rev-parse",SOURCE+"^")==PARENT
raw=a.archive.read_bytes()
assert len(raw)==a.archive_bytes and sha(raw)==a.archive_sha
with zipfile.ZipFile(a.archive) as z:
    infos=z.infolist()
    paths=[x.filename for x in infos]
    assert len(paths)==len(set(paths)) and z.testzip() is None
    for row in infos:
        path=pathlib.PurePosixPath(row.filename)
        assert not row.is_dir() and not path.is_absolute() and path.as_posix()==row.filename
        assert all(part not in ("..",".") for part in path.parts)
        assert stat.S_IFMT(row.external_attr>>16) in (0,stat.S_IFREG),row
    data={name:z.read(name) for name in paths}
assert "SHA256SUMS" in data
manifest={}
for line in data["SHA256SUMS"].decode().splitlines():
    match=re.fullmatch(r"([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)",line)
    assert match,line
    value,name=match.groups()
    assert name not in manifest
    manifest[name]=value
assert set(manifest)==set(data)-{"SHA256SUMS"}
for name,value in manifest.items():
    assert sha(data[name])==value,name
result=dict(source=SOURCE,tree=TREE,helper=HELPER,helperTree=HELPER_TREE,helperSha256=HELPER_SHA,
            runId=RUN,jobId=JOB,artifactId=a.artifact_id,providerConclusion=a.conclusion,
            archiveBytes=len(raw),archiveSha256=sha(raw),zipMembers=len(data),
            verifiedMemberHashes=len(manifest),manifestSha256=sha(data["SHA256SUMS"]))
def read(name):return json.loads(data[name])
def run_stage():
    assert data["source.txt"].decode().splitlines()==[HELPER,HELPER_TREE,SOURCE,TREE,PARENT]
    assert data["helper-paths.txt"].decode().splitlines()==[".github/workflows/ci.yml",".github/workflows/r42-cold-vendor.yml"]
    expected_names=["Cargo.toml","crates/tria-wgpu/Cargo.toml","crates/tria-wasm/Cargo.toml","apps/studio/Cargo.toml","apps/showcase-game/Cargo.toml"]
    expected_names += [p.replace("Cargo.toml","Cargo.lock") for p in expected_names]
    expected_names += ["rust-toolchain.toml","scripts/verify_offline.py","scripts/dependency_inventory.py","scripts/verify_bundle.py",".github/workflows/ci.yml"]
    pins = {}
    for line in data["source-pins.sha256"].decode().splitlines():
        d,name=line.split("  ",1)
        assert name not in pins and sha(g("show",SOURCE+":"+name))==d
        pins[name]=d
    assert list(pins)==expected_names
    assert data["source-before.log"].decode().splitlines()==[name+": OK" for name in expected_names]
    result["actualSourcePins"]=len(pins)
    guard=data["independent-guard.py"]
    assert sha(guard)==GUARD_SHA
    namespace={"__name__":"independent_archive_guard"}
    exec(compile(guard,"exact-independent-guard.py","exec"),namespace)
    with tempfile.TemporaryDirectory(prefix="tria-r42-locked-audit-") as loc:
        scratch=pathlib.Path(loc)
        for name in expected_names:
            if not name.endswith("Cargo.lock"):continue
            f=scratch/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(g("show",SOURCE+":"+name))
        exp=namespace["expected"](scratch)
    assert read("expected-lock-inventory.json")==exp
    result["lockUnionSha256"]=digest(exp)
    result["registryPackages"]=len(exp["packages"])
    result["workspaceCounts"]=[r["registry_packages"] for r in exp["workspaces"].values()]
    return namespace,exp

try:
    guard,exp=run_stage()
    result["sourceGuardExact"]=True
    exits={k:int(data[k+".exit"]) for k in ("vendor","offline","inventory-after") if k+".exit" in data}
    result["actualOriginalExits"]=exits
    if "offline.json" in data:
        o=read("offline.json")
        result["actualOfficialStatus"]=o["status"]
        result["actualGateRows"]=[dict(name=r["name"],command=r["command"],exit=r["exit"]) for r in o["gates"]]
        result["actualVendorSummary"]=o.get("vendor")
    if a.conclusion=="success":
        expected_files = {
            "source.txt","helper-paths.txt","source-pins.sha256","source-before.log",
            "independent-guard.py","expected-lock-inventory.json","disk-before.txt",
            "apt-update.log","apt-install.log","rustup-target.log","rustc.txt","cargo.txt",
            "targets.txt","vendor.log","vendor.exit","cargo-config.toml",
            "vendor-metadata-before.json","vendor-disk.txt","disk-before-offline.txt",
            "offline.json","offline.log","offline.exit","inventory-after.json",
            "inventory-after.log","inventory-after.exit","vendor-metadata-after.json",
            "untracked-after.txt","source-after.log","disk-after.txt","independent-receipt.json",
            "SHA256SUMS",
        }
        assert set(data)==expected_files,(sorted(set(data)-expected_files),sorted(expected_files-set(data)))
        assert data["source-after.log"]==data["source-before.log"]
        assert data["untracked-after.txt"].decode().splitlines()==[".cargo/config.toml"]
        assert "wasm32-unknown-unknown" in data["targets.txt"].decode().splitlines()
        pre=read("vendor-metadata-before.json");post=read("vendor-metadata-after.json")
        assert data["vendor-metadata-before.json"]==data["vendor-metadata-after.json"]
        assert sha(data["cargo-config.toml"])==pre["configSha256"]
        assert tomllib.loads(data["cargo-config.toml"].decode())==guard["CONFIG"]
        replay=guard["validate"](exp,pre,post,read("offline.json"),read("inventory-after.json"),exits,
                                 data["offline.log"].decode(),data["rustc.txt"].decode().strip(),
                                 data["cargo.txt"].decode().strip())
        assert (json.dumps(replay,indent=2)+"\n").encode()==data["independent-receipt.json"]
        assert replay["status"]=="passed" and len(replay["verified_gates"])==9
        result.update(status="verified_actual_cold_vendor",allExact=True,
                      officialReportSha256=sha(data["offline.json"]),
                      officialPostInventorySha256=sha(data["inventory-after.json"]),
                      cargoConfigSha256=pre["configSha256"],metadataSnapshotSha256=digest(pre),
                      actualIndependentReceiptSha256=sha(data["independent-receipt.json"]),guardReplayByteExact=True,
                      toolchain=read("offline.json")["toolchain"],emptyCargoHome=True,emptyTargetDir=True,
                      cargoOffline=True,actualRawOfficialLogSha256=sha(data["offline.log"]),
                      scope=replay["scope"])
    else:
        result.update(status="provider_not_green_preserved",allExact=False,
                      scope="Incomplete/failed actual provider attempt preserved. No offline or vendor release claim.")
except (AssertionError,KeyError,ValueError,TypeError,RuntimeError) as exc:
    result.update(status="artifact_validation_incomplete",allExact=False,reason=str(exc))
    if a.conclusion=="success":
        print(json.dumps(result,indent=2));raise
print(json.dumps(result,indent=2))
