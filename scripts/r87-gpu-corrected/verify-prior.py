#!/usr/bin/env python3
"""Verify the complete downloaded prior actual archive contents, not a replacement run."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

MANIFEST = (51873, "c21b0add5bdb4aa98bceb73d29ae6a91d1a1aac3d002c5011bf3fa8d4cf0efb8")
PRIMARY = (24862, "cd9abbfd37552e4babc3ec036d7b8f31897a24168c336afa3979569011b67ae7")
R65 = (52788, "e5333f39fd20b3f902171c59e7f6df110d988aea34d56ff46978bfb7a7173ff6")


def digest(b):
    return len(b), hashlib.sha256(b).hexdigest()


def literal(file, want):
    data = file.read_bytes()
    assert digest(data) == want, file
    return data


def main():
    assert len(sys.argv) == 3
    root, out = map(Path, sys.argv[1:])
    assert root.is_dir() and not root.is_symlink() and not out.exists()
    manifest = literal(root / "SHA256SUMS", MANIFEST)
    rows = {}
    for line in manifest.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  \./(.+)", line)
        assert match, line
        sha, name = match.groups()
        path = PurePosixPath(name)
        assert not path.is_absolute() and path.as_posix() == name and ".." not in path.parts
        assert name not in rows and name != "SHA256SUMS", name
        rows[name] = sha
    assert len(rows) == 482 and list(rows) == sorted(rows)
    items = list(root.rglob("*"))
    assert all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in items)
    files = {p.relative_to(root).as_posix(): p for p in items if p.is_file()}
    assert set(files) == {*rows, "SHA256SUMS"}
    for name, sha in rows.items():
        assert digest(files[name].read_bytes())[1] == sha, name
    primary = json.loads(literal(root / "independent-receipt.json", PRIMARY))
    retained = json.loads(literal(root / "retained-r65.json", R65))
    assert primary["phase"] == "old" and primary["runtime_exit"] == 101
    assert primary["actual_raw_members"] == 156 and primary["actual_raw_bytes"] == 44126600
    assert primary["actual_backend_callbacks"] == primary["actual_portable_denials"] == 3
    assert retained["allExact"] and retained["same_adapter_as_primary"] and retained["red"] == 0
    assert retained["raw_members"] == 264 and retained["raw_bytes"] == 69747744
    assert (retained["rows"], retained["targets"], retained["controls"], retained["analytic_rows"]) == (66, 42, 24, 22)
    assert primary["adapter"] == retained["adapter"] and "llvmpipe" in primary["adapter"]
    for receipt, prefix in ((primary, "raw"), (retained, "retained-r65-raw")):
        assert set(receipt["raw"]) == {x.removeprefix(prefix + "/") for x in rows if x.startswith(prefix + "/")}
        for n, v in receipt["raw"].items():
            p = root / prefix / n
            assert digest(p.read_bytes()) == (v["bytes"], v["sha256"]), p
    for stage in ("root-guard", "setup", "runner", "guard", "retained-guard", "retained-r65-analytic", "retained-r65-runtime", "source-before", "source-after"):
        assert (root / (stage + ".exit")).read_bytes() == b"0\n"
    assert (root / "runtime.exit").read_bytes() == b"101\n"
    source = (root / "source-before.json").read_bytes()
    assert source == (root / "source-after.json").read_bytes()
    identity = json.loads(source)
    assert identity["canonical"]["commit"] == "29de6b10a490806515af308d08c1f45a199c6707"
    assert identity["canonical"]["tree"] == "b8ec40f58e573b6f1b6355322b6727271290923e"
    assert identity["helper"]["commit"] == "758ad1982d4414b66e5e156eab6db813b94ee16b"
    assert identity["helper"]["tree"] == "0368508b17db6e0537765396910b6ae8c8bab54b"
    assert identity["native_closure"] == {"count": 829, "bytes": 11641203, "sha256": "43ce518f798d75c5b4227792724a4ac76f6afa06a0b751c76d8ec59d2537e1d3"}
    result = {
        "schema": "tria-r87-prior-gpu-actual-v1",
        "prior_run": 52329903512,
        "prior_job": 161845985000,
        "prior_artifact": 18064237076,
        "prior_outer_zip_previously_admitted": {"bytes": 539700, "sha256": "5452398f5aced44a3b3c42fafb9977e1183b3b16ffcccf55f84165658f7d7da4"},
        "prior_independent_receipt_previously_admitted": {"bytes": 96148, "sha256": "e4bad60a03a1bf566922f5c23332ff77ae135cb84d42c91554593b9b9fcfcfd0"},
        "current_download_outer_zip_observed": False,
        "all_downloaded_inner_members_verified": len(files),
        "all_manifest_rows": len(rows),
        "manifest": {"bytes": MANIFEST[0], "sha256": MANIFEST[1]},
        "primary": {"bytes": PRIMARY[0], "sha256": PRIMARY[1]},
        "retained_r65": {"bytes": R65[0], "sha256": R65[1]},
        "actual_adapter": primary["adapter"],
        "prior_intentional_runtime_exit": 101,
    }
    out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print("R87_PRIOR_COMPLETE_PASS inner=483 rows=482 raw=420 original_runtime=101")


if __name__ == "__main__":
    main()
