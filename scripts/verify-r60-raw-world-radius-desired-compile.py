#!/usr/bin/env python3
"""Strict compile-only R60 additive API absence guard, using Cargo JSON diagnostics.

Usage: verify-r60-raw-world-radius-desired-compile.py LOG EXIT SOURCE RECEIPT
No runtime result is claimed. Only the new type imports and exact method
call sites may be rejected. Unexpected compiler/setup errors fail closed.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

assert len(sys.argv) == 5
log_path, exit_path, source_path, out_path = map(Path, sys.argv[1:])
raw = log_path.read_bytes()
source = source_path.read_bytes()
assert int(exit_path.read_text().strip()) == 101
assert len(source) == 20295
assert hashlib.sha256(source).hexdigest() == "b25e9444377bfb4317b040155b8f702de854d0c55e049abba7d71f42c7fcc815"
target = "r60_raw_world_radius_desired"
filename = "crates/tria-render/tests/" + target + ".rs"
lines = source.decode().splitlines()
method_sites = [i for i, line in enumerate(lines, 1) if ".pick_raw_ray(" in line]
import_sites = [i for i, line in enumerate(lines, 1)
                if "RawRayPickSettings, RawRayPrimitive," in line]
assert method_sites == [160, 441, 458, 484] and import_sites == [107]

objects = []
plain = []
for line in raw.decode("utf-8").splitlines():
    if line.startswith("{"):
        objects.append(json.loads(line))
    else:
        plain.append(line)
assert [o.get("success") for o in objects if o.get("reason") == "build-finished"] == [False]
assert not any(o.get("reason") == "compiler-artifact"
               and o.get("target", {}).get("name") == target for o in objects)
errors = []
terminal = []
for obj in objects:
    if obj.get("reason") != "compiler-message":
        continue
    m = obj["message"]
    if m.get("level") != "error":
        continue
    assert obj.get("target", {}).get("name") == target, obj.get("target")
    code = m.get("code")
    if code is None:
        assert re.fullmatch(r"aborting due to \d+ previous errors?", m["message"]), m
        assert not m["spans"], m
        terminal.append(m["message"])
        continue
    errors.append(m)
assert errors and len(terminal) <= 1

imports = set()
methods = []
import_errors = 0
details = []
for m in errors:
    code = m["code"]["code"]
    spans = [s for s in m["spans"] if s.get("is_primary")]
    assert spans and all(s["file_name"].replace("\\", "/").endswith(filename) for s in spans), m
    sites = [s["line_start"] for s in spans]
    if code == "E0432":
        assert re.match(r"unresolved imports? ", m["message"]), m
        names = set(re.findall(r"`([^\x60]+)`", m["message"]))
        expected = {"tria_render::RawRayPickSettings", "tria_render::RawRayPrimitive"}
        assert names and names.issubset(expected) and imports.isdisjoint(names), (names,imports,m)
        assert all(i == 107 for i in sites), m
        imports.update(names)
        import_errors += 1
    elif code == "E0599":
        assert re.fullmatch(r"no method named `pick_raw_ray` found for (?:struct `Frame`|reference `&Frame`) in the current scope",m["message"]), m
        assert len(sites) == 1 and sites[0] in method_sites, m
        methods.extend(sites)
    else:
        raise AssertionError(("unrelated compiler error", code, m["message"], sites))
    details.append(dict(code=code, message=m["message"], source_lines=sites))
assert imports == {"tria_render::RawRayPickSettings", "tria_render::RawRayPrimitive"}
assert sorted(methods) == method_sites and len(methods) == len(set(methods))
assert import_errors in (1,2)
assert len(errors) == import_errors + len(method_sites)
if terminal:
    assert terminal == [f"aborting due to {len(errors)} previous errors"]
plain_errors = [line for line in plain if line.startswith("error:")]
assert len(plain_errors) == 1 and f'could not compile `tria-render` (test "{target}")' in plain_errors[0]
assert f"due to {len(errors)} previous errors" in plain_errors[0]
assert not re.search(r"(?m)^running \d+ tests$|^test result:", "\n".join(plain))
receipt = dict(
    classification="confirmed_additive_api_absent_compile_only",
    actual_exit=101, test_runtime_executed=False, desired_target=target,
    missing_imports=sorted(imports), import_diagnostic_count=import_errors,
    missing_method="Frame::pick_raw_ray", missing_method_count=len(methods),
    exact_method_lines=method_sites, diagnostic_count=len(errors),
    desired_source_sha256=hashlib.sha256(source).hexdigest(),
    actual_log_sha256=hashlib.sha256(raw).hexdigest(), diagnostics=details,
)
out_path.write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
print(json.dumps(receipt, sort_keys=True))
