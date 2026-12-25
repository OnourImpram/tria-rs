#!/usr/bin/env python3
"""Independently replay genuine R42 local producer and hosted native receipts.
Read immutable archives and exact local source anchors; temporary extracts only.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile
import zipfile

LOCAL_SHA = "8929c4a5cf532427fa34f310e09c806f41d6a3bb93750b8840a5ea7ef5224df6"
HOST_SHA = "3a49ca3c6fe04feea042f5136962c4e36e02c51033f6f27c75d72e0e7c6b02f0"
SOURCE = "3a8b5d6b5b1d90404e927c8458432b07c508cd1a"
TREE = "beb35e3a445bb71d76314e043018ab9ed35c9475"
HELPER = "8175e9f358af555059c89800d010c42ab0e2ac7f"
DRAFT_PREFIX = "docs/evidence/r42-pinned-niantic-writer/"
NATIVE_TEST_SHA = "da56a01f8c0301e53540419e2e073f553ce83d67450859f448356709fc405fa2"
NATIVE_TEST_BLOB = "4b9c519461fb8092b1188b735eefa949a755ddaf"
NATIVE_PINS = {
    "Cargo.toml": "cc47c0b371b5af04b23445564ec1113103682f83",
    "Cargo.lock": "ecb4a66cbb1ae4138acc9175e62bf8e5a34a8c71",
    "rust-toolchain.toml": "739032b74bb408ea4e18bef969c3ed5b6c5024c6",
    "crates/tria-splats/Cargo.toml": "808876ae5e2442bf4a9d90dd276b1d592060bcaa",
    "crates/tria-splats/src/lib.rs": "cb427619e7bf0bc1e7a51bea7b7922c9f71c4d07",
    "crates/tria-splats/src/ply.rs": "aea051ba944f77113956c46169407367e60bf02b",
    "crates/tria-splats/src/ply/strict.rs": "6921fb3444e65a23b571bdd5d13669507262a878",
    "crates/tria-splats/src/spz.rs": "4bf44a126e9a11d6d78520d7cc56387c5eeee795",
    "crates/tria-math/Cargo.toml": "428525e8d3ad12e5cf4f5a7d913c604b92557daf",
    DRAFT_PREFIX + "README.md": "1de573642d89dd0085949d34bbc42b0657a4e52c",
    DRAFT_PREFIX + "r42_pinned_niantic_spz_interop.rs": NATIVE_TEST_BLOB,
    DRAFT_PREFIX + "run-authorized.sh": "d1dce0bc50a885f51113d233bdfcfd8077c76ca2",
    DRAFT_PREFIX + "witness.py": "6fb33994b762282dd14bbe0478d3856ffa3f8094",
    DRAFT_PREFIX + "writer.cc": "bc2415d61dddaa10f19775361b6c0581c6d1025e",
}
# exact data/receipt member inventory, not chosen from a successful subset
HOST_NAMES = {
    "SHA256SUMS", "cargo-fetch.exit", "cargo-fetch.log", "cargo.txt", "helper.sha",
    "local-input-archive-receipt.json", "local-input-manifest-replay.log", "local-replay-status.txt",
    "native-guard.exit", "native-guard.stderr", "native-probe.sha256", "native-receipt.json",
    "native.exit", "native.log", "replayed-writer-receipt.json", "rustc.txt", "source-pins.json",
    "source.sha", "source.tree", "tria.after", "tria.before", "tria.expected",
    "tria.status.after", "tria.status.before",
}
# The local captured source/license, compile/log/exit, synthetic inputs and four outputs.
LOCAL_NAMES = {
    "NIANTIC-LICENSE", "SHA256SUMS", "common-source.txt", "common-tree.txt", "compile.exit",
    "compile.log", "compiler.txt", "draft-inputs.sha256", "fixtures/input.ply",
    "fixtures/reference-raw.ply", "fixtures/reference-rdf.ply", "libraries.txt",
    "outputs/v3-raw-aa.spz", "outputs/v3-raw-noaa.spz", "outputs/v3-rdf-aa.spz",
    "outputs/v4-default.spz", "prepare.json", "source-pins.after.json", "source-pins.json",
    "writer-guard.exit", "writer-guard.stderr", "writer-receipt.json", "writer.exit",
    "writer.log", "writer.sha256",
}
def sha(b):
    return hashlib.sha256(b).hexdigest()

def blob(b):
    return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()

def archive(path, length, digest, expected):
    raw=path.read_bytes()
    assert len(raw)==length and sha(raw)==digest
    with zipfile.ZipFile(path) as z:
        assert len(z.infolist())==len(expected) and set(z.namelist())==expected
        assert z.testzip() is None
        assert all(x.file_size<=512*1024 and not x.is_dir() for x in z.infolist())
        data={n:z.read(n) for n in expected}
    manifest={}
    for line in data["SHA256SUMS"].decode().splitlines():
        expected_sha, name=line.split("  ",1)
        assert name.startswith("./")
        name=name[2:]
        assert name not in manifest and name in data and name!="SHA256SUMS"
        assert sha(data[name])==expected_sha
        manifest[name]=expected_sha
    assert set(manifest)==expected-{"SHA256SUMS"}
    return data, {"bytes":length,"sha256":digest,"git_blob":blob(raw),
                  "members":len(data),"manifest_rows":len(manifest),"crc":"pass"}

base,draft,source_checkout=map(Path,sys.argv[1:4])
local,lrec=archive(base/"r42-niantic-local-writer-original.zip",9727,LOCAL_SHA,LOCAL_NAMES)
host,hrec=archive(base/"r42-niantic-native-witness-original.zip",10630,HOST_SHA,HOST_NAMES)
assert local["common-source.txt"]==host["source.sha"]==f"{SOURCE}\n".encode()
assert local["common-tree.txt"]==host["source.tree"]==f"{TREE}\n".encode()
assert host["helper.sha"]==f"{HELPER}\n".encode()
for n in ("compile.exit","writer.exit","writer-guard.exit"):
    assert local[n]==b"0\n"
for n in ("cargo-fetch.exit","native.exit","native-guard.exit"):
    assert host[n]==b"0\n"
assert local["compile.log"]==local["writer-guard.stderr"]==host["native-guard.stderr"]==b""
assert host["tria.before"]==host["tria.after"]==host["tria.expected"]==f"{SOURCE}\n".encode()
assert host["tria.status.before"]==host["tria.status.after"]==b""
assert local["source-pins.json"]==local["source-pins.after.json"]
assert host["replayed-writer-receipt.json"]==local["writer-receipt.json"]
assert host["native-probe.sha256"].decode().split()[0]==NATIVE_TEST_SHA
assert "no producer execution" in host["local-replay-status.txt"].decode()
assert blob(local["NIANTIC-LICENSE"])=="0a161ebec334e83539b823c56ae15a90942326ab"
input_receipt=json.loads(host["local-input-archive-receipt.json"])
assert input_receipt["archive_bytes"]==9727 and input_receipt["archive_sha256"]==LOCAL_SHA
assert input_receipt["members_verified"]==25 and input_receipt["writer_rerun"] is False
assert input_receipt["members"]=={
    n:{"bytes":len(data),"sha256":sha(data)} for n,data in local.items()
}
actual_pins=json.loads(host["source-pins.json"])
assert set(actual_pins)==set(NATIVE_PINS)
for name, expected in NATIVE_PINS.items():
    path=(draft/name[len(DRAFT_PREFIX):]) if name.startswith(DRAFT_PREFIX) else source_checkout/name
    data=path.read_bytes()
    assert blob(data)==expected
    assert actual_pins[name]=={"blob":expected,"bytes":len(data),"sha256":sha(data)}
# Direct same original guard code, independent read-only source anchor verified above.
g=runpy.run_path(str(draft/"witness.py"))
with tempfile.TemporaryDirectory(prefix="r42-niantic-native-replay-") as name:
    root=Path(name)
    for filename,data in local.items():
        path=root/filename
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    writer=g["verify_writer"](root)
    writer_bytes=(json.dumps(writer,indent=2,sort_keys=True)+"\n").encode()
    assert writer_bytes==local["writer-receipt.json"]
    for filename in ("tria.expected","tria.before","tria.after","tria.status.before",
                     "tria.status.after","native.log","native.exit"):
        (root/filename).write_bytes(host[filename])
    receipt=g["verify_native"](root,SOURCE)
    receipt_bytes=(json.dumps(receipt,indent=2,sort_keys=True)+"\n").encode()
    assert receipt_bytes==host["native-receipt.json"]
    assert receipt["classification"]=="confirmed_pinned_niantic_spz_v3_writer"
    assert receipt["native"]["passed"]==4 and len(receipt["native"]["markers"])==6
result={
    "scope":"genuine pinned MIT upstream writer output + actual hosted native data/projection; no Apple code/model/sample or renderer parity",
    "workflow":{"run":51734562656,"job":159931093949,"artifact":17828950830,
                "helper":HELPER,"source":SOURCE,"tree":TREE},
    "local_capture":lrec,"hosted_capture":hrec,
    "actual_native":{"passed":4,"failed":0,"ignored":0,"markers":receipt["native"]["markers"],
                     "tests":receipt["native"]["tests"],"cargo_fetch_exit":0,"native_exit":0,
                     "native_guard_exit":0,"rustc":host["rustc.txt"].decode().splitlines()[0],
                     "cargo":host["cargo.txt"].decode().strip()},
    "exact_source_pins":len(actual_pins),"clean_before_after":True,"writer_rerun_hosted":False,
    "local_writer_receipt_sha256":sha(writer_bytes),
    "host_native_receipt_sha256":sha(receipt_bytes),"both_guard_replays_byte_identical":True,
    "local_fixture_manifest_replayed":True,"host_manifest_replayed":True,
    "class":receipt["classification"],
}
print(json.dumps(result,indent=2,sort_keys=True))
