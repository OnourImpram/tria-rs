#!/usr/bin/env python3
"""Verify R75 test-only geometry/math/Cargo closure and exact helper ancestry."""
import argparse
import hashlib
import json
import pathlib
import subprocess

H = lambda b: hashlib.sha256(b).hexdigest()
BASE = "a36f07a7518b4dc631627225895ff6f54f23f13c"
BASE_TREE = "7b8f113a5c4f366cd998b1acbb37eab0e4617496"
BASE_PARENT = "5e122ade9efb7abe5ef9bd2a938e724250654223"
BASE_CLOSURE = "15543bd26b9cd17dbee16d41a382c79dfe98e9e7cb0865ff40666172d4593a2f"
CLOSURE = ("Cargo.toml", "Cargo.lock", "crates/tria-math", "crates/tria-geometry")
FIXTURE = "crates/tria-geometry/tests/r75_wide_ray_nearest.rs"
FIXTURE_BLOB = "490cb79890cf7a66e5a32ccf2fafd17dedde4453"
FIXTURE_SHA = "0bffd2d6a48666f5ee724481eaf703153dcdefdc890375434cb1b68759b82e11"
OTHER_TESTS = {"crates/tria-geometry/tests/r75_ply_bounded.rs"}


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def closure(repo, at):
    return git(repo, "ls-tree", "-r", at, "--", *CLOSURE)


def entries(rows):
    return {x.split(b"\t", 1)[1].decode(): x for x in rows.splitlines()}


def bind(repo, test, test_tree, hd):
    assert git(repo, "rev-parse", BASE + "^{tree}", test + "^{tree}").decode().splitlines() == [BASE_TREE, test_tree]
    assert git(repo, "show", "-s", "--format=%P", BASE).decode().split() == [BASE_PARENT]
    assert git(repo, "show", "-s", "--format=%P", test).decode().split() == [BASE]
    source_pins = json.loads((hd / "accepted-source-pins.json").read_bytes())
    assert source_pins["accepted_main"] == BASE and source_pins["accepted_tree"] == BASE_TREE
    before, after = closure(repo, BASE), closure(repo, test)
    assert len(before.splitlines()) == 67 and H(before) == BASE_CLOSURE
    old, new = entries(before), entries(after)
    assert all(new.get(n) == row for n, row in old.items())
    added = set(new) - set(old)
    assert added == {FIXTURE} | OTHER_TESTS, added
    assert git(repo, "rev-parse", test + ":" + FIXTURE).decode().strip() == FIXTURE_BLOB
    assert H(git(repo, "show", test + ":" + FIXTURE)) == FIXTURE_SHA
    for name, pin in source_pins["unchanged_source_pins"].items():
        assert H(git(repo, "show", test + ":" + name)) == pin["sha256"]
        assert git(repo, "rev-parse", test + ":" + name).decode().strip() == pin["blob"]
    return {
        "accepted_main": BASE, "accepted_tree": BASE_TREE, "accepted_parent": BASE_PARENT,
        "test_only": test, "test_only_tree": test_tree,
        "old_closure_entries": len(old), "old_closure_sha256": H(before),
        "test_closure_entries": len(new), "test_closure_sha256": H(after),
        "added_test_only_rows": {n: new[n].decode() for n in sorted(added)},
        "fixture_blob": FIXTURE_BLOB, "fixture_sha256": FIXTURE_SHA,
        "unchanged_source_pins": source_pins["unchanged_source_pins"],
        "accepted_source_pin_sha256": H((hd / "accepted-source-pins.json").read_bytes()),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=pathlib.Path, required=True)
    p.add_argument("--helper-dir", type=pathlib.Path, required=True)
    p.add_argument("--test", required=True)
    p.add_argument("--test-tree", required=True)
    p.add_argument("--helper")
    p.add_argument("--out", type=pathlib.Path, required=True)
    a = p.parse_args()
    result = bind(a.repo, a.test, a.test_tree, a.helper_dir)
    if a.helper:
        assert json.loads((a.helper_dir / "test-only-source-pins.json").read_bytes()) == result
        assert git(a.repo, "rev-parse", "HEAD", "HEAD^", "HEAD~1^{tree}").decode().splitlines() == [a.helper, a.test, a.test_tree]
        assert git(a.repo, "show", "-s", "--format=%P", "HEAD").decode().split() == [a.test]
        assert not git(a.repo, "status", "--porcelain", "--untracked-files=no")
        assert closure(a.repo, "HEAD") == closure(a.repo, a.test)
        delta = git(a.repo, "diff", "--name-status", "HEAD^", "HEAD").decode().splitlines()
        assert delta and all(len(x.split("\t")) == 2 and (x.split("\t")[1] == ".github/workflows/ci.yml" or x.split("\t")[1].startswith((".github/workflows/r75-", "scripts/r75-", "scripts/verify-r75-"))) for x in delta), delta
        result.update(actual_helper=a.helper, actual_helper_tree=git(a.repo, "rev-parse", "HEAD^{tree}").decode().strip(), helper_only_delta=delta)
    a.out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
