#!/usr/bin/env python3
"""Exact corrected R85 hull source closure, admitted old lineage and doc-only fixture exception."""
import hashlib,json,subprocess
from pathlib import Path
if not __debug__:raise RuntimeError("strict assertions required")
BASE="457442ffcc8a72b912d4af3f8e7e06dae65bce15"
BASE_TREE="1655d5948d62fb8326de259f311009637efb0588"
OLD_CANONICAL="d4a97a71d3aaa5f911c4e623ef005029332725a1"
OLD_TREE="3bc3f66da7b0ac0abd646fcc685ae059e9917091"
OLD_HELPER="0590b44a1d9a356136768d2c247557d5631804d4"
OLD_HELPER_TREE="ca3e53d9bb4f6acb9f853c286aaddf23d31b3938"
V2="e00dd0023de51a1d83e3312cd6192a28834837be"
V2_TREE="417aad37655f39eddec0a234da9860e6936208c7"
PREFORMAT="e9b6f91d554ab22b00fb6ad5c50f388f8f7a118c"
PREFORMAT_TREE="e707d4afac9db2af8e5086febde669b8e310994c"
NORMALIZED="80863cc3e589a73a95315fab0b5e708a4095ed23"
NORMALIZED_TREE="a7bc42b0de77e129a7faee25ae201b96f87d50ab"
NORMALIZED_SCOPE_SHA="543db42882564e7bf7e9d7053b55673fa2b791830e8f74b815248b8f91dc6756"
FIXTURE="crates/tria-geometry/tests/r85_convex_hull_grid_translation.rs"
TOOLS="crates/tria-geometry/src/tools.rs"
SDK_FIXTURE="crates/tria-wasm/src/graph/r85_draw_surface_tests.rs"
ROOTS=("Cargo.toml","Cargo.lock","rust-toolchain.toml","rustfmt.toml","crates/tria-geometry","crates/tria-math")
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*args):return subprocess.check_output(["git",*args])
def oid(x):return git("rev-parse",x).decode().strip()
def parent(c,p):
    assert git("show","-s","--format=%P",c).decode().strip()==p
def rows(c):
    raw=git("ls-tree","-r",c,"--",*ROOTS)
    d={}
    for line in raw.decode().splitlines():
        meta,name=line.split("\t",1);mode,kind,blob=meta.split()
        assert mode in ("100644","100755") and kind=="blob" and name not in d
        d[name]=(mode,blob)
    return raw,d
def modpaths(a,b,*scope):
    return git("diff","--name-only",a,b,"--",*scope).decode().splitlines()
def file_record(c,p):
    b=git("show",c+":"+p)
    return {"bytes":len(b),"sha256":sha(b)}
def main():
    for c,t in ((BASE,BASE_TREE),(OLD_CANONICAL,OLD_TREE),(OLD_HELPER,OLD_HELPER_TREE),(V2,V2_TREE),(PREFORMAT,PREFORMAT_TREE),(NORMALIZED,NORMALIZED_TREE)):
        assert oid(c+"^{tree}")==t
    parent(OLD_CANONICAL,BASE);parent(V2,BASE);parent(OLD_HELPER,OLD_CANONICAL)
    parent(PREFORMAT,V2);parent(NORMALIZED,PREFORMAT);parent("HEAD",NORMALIZED)
    assert not git("status","--porcelain","--untracked-files=no")
    assert modpaths(OLD_CANONICAL,V2)==[FIXTURE,SDK_FIXTURE]
    assert modpaths(OLD_CANONICAL,V2,*ROOTS)==[FIXTURE]
    old=git("show",OLD_CANONICAL+":"+FIXTURE);new=git("show",V2+":"+FIXTURE)
    assert len(old)==13298 and sha(old)=="c2baf6345564232abdba3a9b23a84998d3d99b1aeaa4567b913530c75deb4af5"
    assert len(new)==13301 and sha(new)=="fad593d9c62e116e8393762f9aa33ad5c9b405247eb7db89cca52c2a9c22065c"
    a=old.splitlines(True);b=new.splitlines(True)
    assert len(a)==len(b)==328 and a[3:]==b[3:] and all(b[i]==b"//! "+a[i][3:] for i in range(3))
    assert sha(b"".join(a[3:]))=="a5dc4755d73ee8c4618adb452fd1e0daf38c5ce078f030689b5b2dff77951a25"
    a=git("show",OLD_CANONICAL+":"+SDK_FIXTURE).splitlines(True);b=git("show",V2+":"+SDK_FIXTURE).splitlines(True)
    assert len(a)==len(b) and a[:33]==b[:33] and a[34:]==b[34:]
    assert a[33].count(b"posed()")==1 and b[33]==a[33].replace(b"posed()",b"super::r85_draw_surface_controls::posed()")
    base_raw,base=rows(BASE);old_raw,old_scope=rows(OLD_CANONICAL);v2_raw,v2_scope=rows(V2)
    assert len(base)==88 and sha(base_raw)=="95cc7d94cbfc292ac222f08c7bc6a5901e144d9c72bf4248b6afd81aa1e3c570"
    assert len(old_scope)==89 and sha(old_raw)=="cb44dbdd252e9421978804af0fc36161b40df12985045f04246717309788efc7"
    assert rows(OLD_HELPER)[0]==old_raw
    assert set(old_scope)-set(base)=={FIXTURE} and not set(base)-set(old_scope) and all(base[k]==old_scope[k] for k in base)
    assert set(v2_scope)==set(old_scope) and all(v2_scope[k]==old_scope[k] for k in old_scope if k!=FIXTURE)
    assert modpaths(V2,PREFORMAT,*ROOTS)==[TOOLS]
    assert file_record(PREFORMAT,TOOLS)=={"bytes":35104,"sha256":"bfbdf1a0e46ba780729f858432b839967a4e0c6ac204ca5eace4a43f94ebe4db"}
    assert file_record(PREFORMAT,FIXTURE)=={"bytes":13301,"sha256":"fad593d9c62e116e8393762f9aa33ad5c9b405247eb7db89cca52c2a9c22065c"}
    norm_raw,norm=rows(NORMALIZED)
    assert len(norm)==89 and set(norm)==set(v2_scope) and sha(norm_raw)==NORMALIZED_SCOPE_SHA
    assert set(modpaths(PREFORMAT,NORMALIZED,*ROOTS))<= {FIXTURE,TOOLS}
    assert file_record(NORMALIZED,TOOLS)=={"bytes":35104,"sha256":"bfbdf1a0e46ba780729f858432b839967a4e0c6ac204ca5eace4a43f94ebe4db"}
    assert file_record(NORMALIZED,FIXTURE)=={"bytes":14006,"sha256":"37a0f8790d647bb3da9e7ae007862e6b28c92c73cf84050ced9cfc40cad1ba6c"}
    assert rows("HEAD")[0]==norm_raw and not modpaths(NORMALIZED,"HEAD",*ROOTS)
    files={}
    for name,(mode,blob) in norm.items():
        p=Path(name);assert p.is_file() and not p.is_symlink()
        data=p.read_bytes();assert data==git("cat-file","blob",blob)
        assert git("hash-object",name).decode().strip()==blob
        files[name]={"bytes":len(data),"sha256":sha(data),"blob":blob,"mode":mode}
    print(json.dumps({"classification":"exact_R85_corrected_source","base":BASE,"base_tree":BASE_TREE,"old_canonical":OLD_CANONICAL,"old_tree":OLD_TREE,"old_helper":OLD_HELPER,"old_helper_tree":OLD_HELPER_TREE,"v2":V2,"v2_tree":V2_TREE,"preformat":PREFORMAT,"preformat_tree":PREFORMAT_TREE,"normalized":NORMALIZED,"normalized_tree":NORMALIZED_TREE,"helper":oid("HEAD"),"helper_tree":oid("HEAD^{tree}"),"old_source_scope_sha256":sha(old_raw),"normalized_source_scope_sha256":sha(norm_raw),"source_entries":89,"v1_v2_fixture_doc_only_executable_literal":True,"v1_v2_sdk_single_qualification":True,"preformat_owner_scope_only":True,"source":files},sort_keys=True,indent=2))
if __name__=="__main__":main()
