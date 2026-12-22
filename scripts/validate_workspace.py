#!/usr/bin/env python3
"""Check the three Cargo workspaces and repository metadata without building.

Requires Python 3.11+ and Cargo. Run cargo check/test --locked separately for
full dependency resolution, compilation and behavior checks.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
WORKSPACES = (
    ROOT,
    ROOT / "crates/tria-wgpu",
    ROOT / "crates/tria-wasm",
    ROOT / "apps/studio",
    ROOT / "apps/showcase-game",
)
EXCLUDE = {".git", "target", "vendor", "node_modules", "__pycache__"}


def source_files():
    """Prune build trees before descent, including nested workspaces."""
    for parent, directories, files in os.walk(ROOT, followlinks=False):
        directories[:] = sorted(d for d in directories if d not in EXCLUDE)
        for name in sorted(files):
            yield Path(parent, name)


def read_workspace(directory: Path):
    manifest = directory / "Cargo.toml"
    with (directory / "Cargo.lock").open("rb") as lock:
        packages = tomllib.load(lock)["package"]
    local_lock = {(pkg["name"], pkg["version"]) for pkg in packages if "source" not in pkg}
    command = ["cargo", "metadata", "--no-deps", "--locked", "--format-version", "1",
               "--manifest-path", str(manifest)]
    metadata = json.loads(subprocess.check_output(command, cwd=directory, text=True))
    if Path(metadata["workspace_root"]).resolve() != directory:
        raise ValueError(f"Cargo resolved an unexpected workspace for {manifest}")
    members = set(metadata["workspace_members"])
    if not members or not set(metadata["workspace_default_members"]) <= members:
        raise ValueError(f"invalid workspace membership in {manifest}")
    discovered = {pkg["id"] for pkg in metadata["packages"]}
    if discovered != members:
        raise ValueError(f"missing Cargo metadata for a member of {manifest}")
    for package in metadata["packages"]:
        if (package["name"], package["version"]) not in local_lock:
            raise ValueError(f"{package['name']} {package['version']} missing from {directory / 'Cargo.lock'}")
        for target in package["targets"]:
            if not Path(target["src_path"]).is_file():
                raise ValueError(f"missing declared target {target['src_path']}")
    print(f"{directory.relative_to(ROOT)}: {len(members)} member(s), lockfile member versions verified")
    return metadata["packages"]


def main() -> int:
    packages = {}
    for workspace in WORKSPACES:
        for package in read_workspace(workspace):
            path = Path(package["manifest_path"]).resolve()
            if path in packages:
                raise ValueError(f"manifest occurs in more than one workspace: {path}")
            packages[path] = package
    edges = 0
    for package in packages.values():
        for dependency in package["dependencies"]:
            if "path" not in dependency:
                continue
            path = (Path(dependency["path"]) / "Cargo.toml").resolve()
            if path not in packages or packages[path]["name"] != dependency["name"]:
                raise ValueError(f"{package['name']}: unresolved path dependency {dependency['name']} at {path}")
            edges += 1

    rust = tests = metadata = 0
    for path in source_files():
        if path.suffix == ".json":
            json.loads(path.read_text(encoding="utf-8"))
            metadata += 1
        elif path.suffix == ".rs":
            tests += len(re.findall(r"(?m)^\s*#\[test\]", path.read_text(encoding="utf-8")))
            rust += 1
    print(f"Checked {len(packages)} local packages, {edges} path dependencies and {metadata} JSON files.")
    print(f"Found {rust} Rust files with {tests} #[test] annotations. No compilation or tests were run.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Structural validation failed: {error}")
