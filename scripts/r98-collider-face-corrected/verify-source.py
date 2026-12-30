#!/usr/bin/env python3
"""Bind exact corrected focused sources, with root-admitted formatter bytes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

P = Path(__file__).resolve().parent
R = Path.cwd()
mraw = (P / "source-pins.json").read_bytes()
m = json.loads(mraw)
H = lambda b: hashlib.sha256(b).hexdigest()
pin = lambda b: {"bytes": len(b), "sha256": H(b)}
def need(v, msg):
    if not v:
        raise AssertionError(msg)
env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
def git(*args):
    return subprocess.check_output(["git", *args], env=env)
def selector(n):
    return n in {"Cargo.toml", "Cargo.lock", "rust-toolchain.toml", "crates/tria-math/Cargo.toml", "crates/tria-geometry/Cargo.toml", "crates/tria-scene/Cargo.toml"} or n.startswith(("crates/tria-physics/", "crates/tria-math/src/", "crates/tria-geometry/src/", "crates/tria-scene/src/"))
def ident(c, t, parents):
    raw = git("cat-file", "commit", c)
    hdr = raw.split(b"\n\n", 1)[0].splitlines()
    need(hashlib.sha1(b"commit " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == c, "exact commit object")
    need(hdr[0] == b"tree " + t.encode() and [x[7:].decode() for x in hdr if x.startswith(b"parent ")] == parents, "exact tree/parent closure")
    return {"commit": c, "tree": t, "parents": parents, "raw": pin(raw)}
def rows(ref, disk=False):
    result = []
    for record in git("ls-tree", "-rz", ref).decode().strip("\0").split("\0"):
        meta, n = record.split("\t", 1)
        mode, kind, blob = meta.split()
        if not selector(n):
            continue
        need(kind == "blob", "only actual focused blobs")
        b = git("show", ref + ":" + n)
        need(hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest() == blob, "exact focused blob")
        if disk:
            p = R / n
            need(p.is_file() and not p.is_symlink() and p.read_bytes() == b, "exact current focused disk")
        result.append(dict(path=n, mode=mode, blob=blob, bytes=len(b), sha256=H(b)))
    return result
def delta(a, b):
    before = {r["path"]: r for r in a}
    after = {r["path"]: r for r in b}
    need(set(before) <= set(after), "no focused source deletion")
    return sorted(n for n, v in after.items() if before.get(n) != v)

need(m["status"] == "BOUND", "unbound corrected source must fail closed")
previous = (P / "prior-source-pins.json").read_bytes()
need(pin(previous) == {"bytes": 67393, "sha256": "ed3238321bce549083a2cd7e938c5628c4d23079d46d1d7e6324716058e903a4"}, "exact independently admitted original source closure")
old = json.loads(previous)
base = m["acceptedMain"]
c = m["canonical"]
pre = m["preformat"]
norm = m["normalized"]
need(base["commit"] == old["base"] == "461e4883af1b18bb211d16abf94818899ffabd11" and base["tree"] == old["baseTree"], "accepted R97 base")
need(c == old["canonical"] == "072a357ee3d71b2f980ef3ae8e5e347e72c7f54d" and m["canonicalTree"] == old["canonicalTree"], "exact R98 test-only canonical")
bi = ident(base["commit"], base["tree"], base["parents"])
ci = ident(c, m["canonicalTree"], [base["commit"]])
pi = ident(pre["commit"], pre["tree"], pre["parents"])
ni = ident(norm["commit"], norm["tree"], norm["parents"])
need(pre["parents"] == [c] and norm["parents"] == [pre["commit"]], "preformat and normalized exact lineage")
head = git("rev-parse", "HEAD").decode().strip()
need(head == os.environ.get("GITHUB_SHA"), "exact hosted helper identity")
ht = git("rev-parse", "HEAD^{tree}").decode().strip()
hi = ident(head, ht, [norm["commit"]])
need(not git("status", "--porcelain", "--untracked-files=all"), "clean exact helper checkout")
root = R / "scripts/r98-corrected-root"
root_pins = m["rootEvidence"]
need("verify.sh" in root_pins and len(root_pins) >= 4, "complete root guard, formatter and old admission pins")
for name, expected in root_pins.items():
    need(Path(name).name == name and pin((root / name).read_bytes()) == expected, "exact actual root evidence file " + name)
base_rows = rows(base["commit"])
can_rows = rows(c)
pre_rows = rows(pre["commit"])
norm_rows = rows(norm["commit"], True)
need(base_rows == old["baseRows"] and len(base_rows) == 126, "exact accepted focused source")
need(can_rows == old["currentRows"] and len(can_rows) == 129, "exact original old focused source")
need(pre_rows == m["preformatRows"] and norm_rows == m["normalizedRows"] and rows(head, True) == norm_rows, "complete exact bound corrected focused source")
need(delta(can_rows, pre_rows) == m["preformatFocusedDelta"] and delta(pre_rows, norm_rows) == m["formatterFocusedDelta"], "exact focused delta and actual formatter scope")
pmap = {r["path"]: r for r in pre_rows}
cmap = {r["path"]: r for r in can_rows}
mesh = "crates/tria-physics/src/mesh.rs"
fixture = "crates/tria-physics/tests/r98_collider_face_admission.rs"
need(pmap[mesh] == m["ownedProductPreformat"] and pmap[mesh]["sha256"] == "7e98d2e6fe1e8d7957020f6bd4b2ab161efe5f9b8e293713f82439c199c59414", "exact approved own product patch")
need(pmap[fixture] == cmap[fixture] == old["fixture"] and cmap[fixture]["sha256"] == "56d5e39b7836e194dd4ca3e884dc988d261119e28f29270859563986444de385", "frozen fixture exact preformat")
need([n for n in delta(can_rows, pre_rows) if n.startswith("crates/tria-physics/")] == [mesh], "no other owned product or frozen fixture edit")
need(m["formatterFocusedRows"] == [{"before": pmap[n], "after": {r["path"]: r for r in norm_rows}[n]} for n in delta(pre_rows, norm_rows)], "exact actual admitted formatter focused rows")
print(json.dumps(dict(base=bi, canonical=c, canonicalTree=m["canonicalTree"], canonicalIdentity=ci, preformat=pi, normalized=ni, helper=hi, sourcePinSHA=H(mraw), oldSourcePinSHA=H(previous), baseRows=len(base_rows), canonicalRows=len(can_rows), preformatRows=len(pre_rows), normalizedRows=len(norm_rows), focusedBytes=sum(r["bytes"] for r in norm_rows), preformatFocusedDelta=delta(can_rows, pre_rows), formatterFocusedDelta=delta(pre_rows, norm_rows), rootEvidence=root_pins), indent=2, sort_keys=True))
