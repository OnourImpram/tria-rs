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

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps/studio"
TARGET = "wasm32-unknown-unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/Tria-Studio.html")
    parser.add_argument("--no-build", action="store_true", help="Use current release Wasm")
    options = parser.parse_args()
    manifest = ["--manifest-path", str(APP / "Cargo.toml"), "--locked"]
    if not options.no_build:
        env = dict(os.environ)
        home = str(Path.home())
        remap = f"--remap-path-prefix={ROOT}=/tria --remap-path-prefix={home}=/home"
        env["RUSTFLAGS"] = (env.get("RUSTFLAGS", "") + " " + remap).strip()
        subprocess.run(
            ["cargo", "build", *manifest, "--lib", "--release", "--target", TARGET],
            check=True,
            env=env,
        )
    target = Path(
        json.loads(
            subprocess.check_output(
                ["cargo", "metadata", *manifest, "--format-version", "1", "--no-deps"]
            )
        )["target_directory"]
    )
    wasm = target / TARGET / "release/tria_studio.wasm"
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
    options.output.write_bytes(raw_bytes)
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    print(f"{options.output} {len(raw_bytes)} bytes sha256={sha256}")


if __name__ == "__main__":
    main()
