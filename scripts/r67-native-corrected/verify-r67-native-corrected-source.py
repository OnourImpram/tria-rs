#!/usr/bin/env python3
"""Bind the final normalized R67 product and exactly nine corrected native fixture bytes."""
import argparse,hashlib,json,pathlib,re,subprocess

OLD_TEST="b11485af3254bd2693e78420653e648a4bc44c1b"
OLD_TREE="ea04475370f078c5c9422d86e8d47b3e62924389"
OLD_HELPER="0ee8abadf1f18e93047dfa9b28106f545c653a8e"
FIXTURES={
    "crates/tria-camera/tests/r67_checked_framing_legacy.rs",
    "crates/tria-camera/tests/r67_checked_framing_desired.rs",
    "crates/tria-camera/tests/r67_checked_framing_support/mod.rs",
    "crates/tria-render/tests/r67_cpu_dof_odd_legacy.rs",
    "crates/tria-render/tests/r67_cpu_dof_odd_desired.rs",
    "crates/tria-render/tests/r67_dof_odd_support/mod.rs",
    "crates/tria/tests/r67_gltf_authored_camera_export_legacy.rs",
    "crates/tria/tests/r67_gltf_authored_camera_export_desired.rs",
    "crates/tria/tests/r67_authored_camera_support/mod.rs",
}
def H(b):return hashlib.sha256(b).hexdigest()
def require(ok,why):
    if not ok:raise AssertionError(why)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True)
    p.add_argument("--tree",required=True)
    p.add_argument("--fixture-pins",type=pathlib.Path,required=True)
    a=p.parse_args()
    git=lambda *args:subprocess.check_output(["git",*args])
    text=lambda *args:git(*args).decode().strip()
    head=text("rev-parse","HEAD")
    helper_tree=text("rev-parse","HEAD^{tree}")
    require(text("rev-parse",a.source+"^{tree}")==a.tree and text("rev-parse","HEAD^")==a.source,
            "exact normalized product direct helper parent")
    require(text("rev-parse",OLD_TEST+"^{tree}")==OLD_TREE and text("rev-parse",OLD_HELPER+"^")==OLD_TEST,
            "exact previous test-only source available")
    require(git("status","--porcelain","--untracked-files=no")==b"","clean corrected helper checkout")
    delta=git("diff","--name-status",a.source,head).decode().splitlines()
    require(delta and all(line=="M\t.github/workflows/ci.yml" or line.startswith("A\tscripts/") or
        line.startswith("A\t.github/workflows/r67-") for line in delta),"only new helper paths, no product delta")
    pins=a.fixture_pins.read_text().splitlines()
    pairs=[re.fullmatch(r"([0-9a-f]{64})  (.+)",line) for line in pins]
    require(len(pairs)==9 and all(pairs) and {m[2] for m in pairs}==FIXTURES,"exact nine normalized native fixture pins")
    records={}
    for m in pairs:
        digest,name=m.groups()
        data=git("show",a.source+":"+name)
        require(data==pathlib.Path(name).read_bytes() and H(data)==digest,"corrected frozen/formatter fixture "+name)
        records[name]={"sha256":digest,"bytes":len(data),"git_blob":text("rev-parse",a.source+":"+name),
            "previous_test_only_sha256":H(git("show",OLD_TEST+":"+name))}
    print(json.dumps({"classification":"exact_normalized_R67_corrected_source_and_fixtures",
        "product_source":a.source,"product_tree":a.tree,"helper":head,"helper_tree":helper_tree,
        "helper_delta":delta,"old_test_source":OLD_TEST,"old_test_tree":OLD_TREE,
        "fixture_pins":records,"fixture_pins_sha256":H(a.fixture_pins.read_bytes()),
        "scope":"Exact root-pinned normalized product and native fixture bytes before actual corrected runtime. Old fixture bytes separately retained."},sort_keys=True,indent=2))

if __name__=="__main__":main()
