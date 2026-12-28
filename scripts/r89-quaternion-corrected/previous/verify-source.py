#!/usr/bin/env python3
"""Exact focused old source preflight. Bind the canonical only after root supplies its identity."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE / "source-pins.json").read_bytes())
BASE = "6ed7ff8397fcfb49ac061867947e83d28545a8fa"
BT = "44542958b40ee8b7e568b28ce1d5b079bb2ef201"
CANON = "d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8"
CT = "a138bd11f7e29c1367d6334f38cf85deaedae2f7"

def git(*args):
    return subprocess.check_output(["git", *args], env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})

def info(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def commit(c, tree, parent=None):
    raw = git("cat-file", "commit", c)
    assert hashlib.sha1(b"commit " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == c
    head = raw.split(b"\n\n", 1)[0].splitlines()
    assert head[0] == b"tree " + tree.encode()
    if parent is not None:
        assert [x for x in head if x.startswith(b"parent ")] == [b"parent " + parent.encode()]

def closure(c):
    return git("ls-tree", "-r", "-z", c, "--", *PINS["focus"])

def records(data):
    result = {}
    for row in data.rstrip(b"\0").split(b"\0"):
        header, path = row.split(b"\t", 1)
        mode, kind, oid = header.split()
        name = path.decode()
        assert kind == b"blob" and mode in (b"100644", b"100755") and name not in result
        result[name] = {"mode": mode.decode(), "git_blob": oid.decode()}
    return result

def main(predict=False):
    assert PINS["base"] == BASE and PINS["baseTree"] == BT
    commit(BASE, BT)
    base = closure(BASE)
    file_rows = records(base)
    assert {**info(base), "entries": len(file_rows)} == PINS["baseClosure"]
    assert set(file_rows) == set(PINS["baseFiles"])
    for name, row in file_rows.items():
        data = git("show", BASE + ":" + name)
        assert {**info(data), **row} == PINS["baseFiles"][name] and blob(data) == row["git_blob"]
    f = PINS["fixture"]
    name = f["path"]
    assert name not in file_rows
    insert = b"100644 blob " + f["git_blob"].encode() + b"\t" + name.encode()
    predicted = b"\0".join(sorted(base.rstrip(b"\0").split(b"\0") + [insert],
                                     key=lambda row: row.split(b"\t", 1)[1])) + b"\0"
    pred_rows = records(predicted)
    assert {**info(predicted), "entries": len(pred_rows)} == PINS["projectedCanonicalClosure"]
    assert len(pred_rows) == 40
    for pinned_name in ("oracle", "expected"):
        file = "oracle.py" if pinned_name == "oracle" else "expected.json"
        assert info((HERE / file).read_bytes()) == PINS[pinned_name]
    if predict:
        print(json.dumps(dict(classification="pure_unbound_source_projection_only", base=BASE,
                              baseTree=BT, projectedCanonicalClosure=PINS["projectedCanonicalClosure"],
                              actualHostedSource=False), sort_keys=True, indent=2))
        return
    commit(CANON, CT, BASE)
    assert closure(CANON) == predicted
    head = git("rev-parse", "HEAD").decode().strip()
    ht = git("rev-parse", "HEAD^{tree}").decode().strip()
    assert head == os.environ["GITHUB_SHA"]
    commit(head, ht, CANON)
    assert not git("status", "--porcelain", "--untracked-files=no")
    assert closure(head) == predicted
    focused = {}
    for name, row in pred_rows.items():
        path = Path(name)
        data = path.read_bytes()
        assert path.is_file() and not path.is_symlink() and path.resolve() == Path.cwd().resolve() / name
        assert data == git("show", CANON + ":" + name) == git("show", head + ":" + name)
        assert blob(data) == row["git_blob"]
        focused[name] = {**info(data), **row}
    wanted = {**PINS["baseFiles"], f["path"]: {k: f[k] for k in ("bytes", "sha256", "git_blob")} | {"mode": "100644"}}
    assert focused == wanted
    print(json.dumps(dict(classification="actual_old_exact_focused_source", base=BASE, baseTree=BT,
                          canonical=CANON, canonicalTree=CT, helper=head, helperTree=ht,
                          focusedClosure=PINS["projectedCanonicalClosure"], focusedFiles=focused,
                          fixture=f, actualHostedSource=True), sort_keys=True, indent=2))

if __name__ == "__main__":
    assert sys.argv[1:] in ([], ["--predict"])
    main(sys.argv[1:] == ["--predict"])
