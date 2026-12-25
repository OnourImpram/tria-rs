#!/usr/bin/env python3
"""Create a self-contained offline WebGPU and CPU Studio HTML with embedded Rust/Wasm (v1.0.0)."""
from pathlib import Path
import argparse
import base64
import gzip
import hashlib
import html
import json
import os
import subprocess
import tempfile

from package import ROOT, STUDIO, project
from artifact_inputs import input_snapshot, build_options, tool_versions, make_binding, file_sha

APP = ROOT / "apps/studio"
TARGET = "wasm32-unknown-unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/Tria-Studio.html")
    parser.add_argument("--no-build", action="store_true", help="Use current Wasm for preview; not a release binding")
    parser.add_argument("--report", type=Path, help="Build binding report (default: <output>.build.json)")
    options = parser.parse_args()
    manifest = ["--manifest-path", str(APP / "Cargo.toml"), "--locked"]
    sources = list(project())
    prepared_inputs = input_snapshot(ROOT, {name for name, _ in sources}, "studio")
    report_path = options.report or options.output.with_name(options.output.name + ".build.json")
    tracked_paths = {path for _, path in sources}
    if options.output.resolve() in tracked_paths or report_path.resolve() in tracked_paths or report_path.resolve()==options.output.resolve():
        raise ValueError("Studio output or binding overlaps a source or each other")
    env = dict(os.environ)
    home = str(Path.home())
    # Cargo's encoded flags keep remap paths with spaces as single arguments.
    encoded = env.get("CARGO_ENCODED_RUSTFLAGS")
    flags = encoded.split("\x1f") if encoded else env.get("RUSTFLAGS", "").split()
    flags.extend([f"--remap-path-prefix={ROOT}=/tria", f"--remap-path-prefix={home}=/home"])
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(flags)
    env.pop("RUSTFLAGS", None)
    recorded_options = build_options(ROOT, env, "studio")
    versions = tool_versions(ROOT, env, "studio")
    if not options.no_build:
        subprocess.run(
            ["cargo", "build", *manifest, "--lib", "--release", "--target", TARGET],
            check=True,
            env=env,
            cwd=ROOT,
        )
    target = Path(
        json.loads(
            subprocess.check_output(
                ["cargo", "metadata", *manifest, "--format-version", "1", "--no-deps"], cwd=ROOT, env=env
            )
        )["target_directory"]
    )
    wasm = target / TARGET / "release/tria_studio.wasm"
    compiled_wasm_sha = file_sha(wasm)
    with tempfile.TemporaryDirectory() as pkg:
        subprocess.run(
            [
                "wasm-bindgen",
                "--target",
                "no-modules",
                "--no-typescript",
                "--out-dir",
                pkg,
                "--out-name",
                "studio",
                str(wasm),
            ],
            check=True,
            cwd=ROOT,
            env=env,
        )
        js = (Path(pkg) / "studio.js").read_text(encoding="utf8")
        raw_wasm = (Path(pkg) / "studio_bg.wasm").read_bytes()
        gz_wasm = gzip.compress(raw_wasm, compresslevel=9, mtime=0)
        data = base64.b64encode(gz_wasm).decode("ascii")
    template = (APP / "index.html").read_text(encoding="utf8")
    node_editor_js = (APP / "node_editor.js").read_text(encoding="utf8")
    assert template.count("/*GLUE*/") == template.count("__WASM__") == 1
    assert template.count("/*NODE_EDITOR*/") == 1
    content = (
        template.replace("/*GLUE*/", js.replace("</script", r"<\/script"))
        .replace("/*NODE_EDITOR*/", node_editor_js.replace("</script", r"<\/script"))
        .replace("__WASM__", data)
    )
    content = content.replace(
        "__NOTICES__",
        html.escape((ROOT / "docs/STUDIO-LICENSES.txt").read_text(encoding="utf8")),
    )
    options.output.parent.mkdir(parents=True, exist_ok=True)
    raw_bytes = content.encode("utf8")
    max_bundle_bytes = 8 * 1024 * 1024  # Hard Wave C.3 8.0 MiB Studio bundle cap
    if len(raw_bytes) > max_bundle_bytes:
        raise SystemExit(
            f"Studio bundle {len(raw_bytes)} bytes exceeds 8.0 MiB budget ({max_bundle_bytes} bytes)"
        )
    inputs_after = input_snapshot(ROOT, {name for name, _ in project()}, "studio")
    if prepared_inputs != inputs_after or file_sha(wasm) != compiled_wasm_sha or build_options(ROOT, env, "studio") != recorded_options:
        raise ValueError("Studio build inputs changed while generating artifact; rerun")
    options.output.write_bytes(raw_bytes)
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    binding = make_binding("studio", prepared_inputs, {STUDIO: sha256}, versions, recorded_options,
                           mode="reused_wasm_unverified" if options.no_build else "fresh_build")
    binding["compiled_wasm_sha256"] = compiled_wasm_sha
    binding["embedded_wasm_sha256"] = hashlib.sha256(raw_wasm).hexdigest()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(binding, indent=2) + "\n", encoding="utf8", newline="\n")
    print(f"{options.output} {len(raw_bytes)} bytes sha256={sha256}")


if __name__ == "__main__":
    main()
