#!/usr/bin/env python3
"""Self-test for scripts/wiring_gate.py with BOTH negative and positive controls.

- Negative control: runs wiring_gate.py against the real repository (or an
  unwired synthetic fixture) and verifies it exits nonzero and reports specific
  unwired shaders, uniform structs, crates, and fake Canvas2D studio files.
- Positive control: runs wiring_gate.py against a clean synthetic fixture where
  every shader, uniform struct, crate, and studio file is genuinely wired in
  non-test production code, and verifies it exits zero.
- Test-only bypass guard: runs wiring_gate.py against a fixture where a shader
  and struct are referenced ONLY inside #[cfg(test)] and asserts nonzero exit.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "wiring_gate.py"


def run_cli(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(GATE), "--json", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"wiring_gate.py did not emit valid JSON (rc={proc.returncode}):\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        ) from exc
    return proc.returncode, payload


def test_negative_control_baseline_repo() -> None:
    """Negative control: must catch current v0.5.0 unwired shaders, structs, crates, and studio fakes."""
    rc, data = run_cli("--root", str(ROOT))
    assert rc != 0, "Expected nonzero exit on unwired v0.5.0 baseline repo"
    assert data["passed"] is False

    by_cat: dict[str, set[str]] = {}
    for f in data["findings"]:
        by_cat.setdefault(f["category"], set()).add(f["target"])

    expected_shaders = {
        "crates/tria-wgpu/shaders/pbr_v4.wgsl",
        "crates/tria-wgpu/shaders/post_v4.wgsl",
        "crates/tria-wgpu/shaders/particles_v4.wgsl",
        "crates/tria-wgpu/shaders/csm_shadow_v5.wgsl",
        "crates/tria-wgpu/shaders/gaussian_splat_v5.wgsl",
        "crates/tria-wgpu/shaders/clustered_pbr_v5.wgsl",
    }
    missing_shaders = expected_shaders - by_cat.get("unwired_shader", set())
    assert not missing_shaders, f"Negative control missed unwired shaders: {missing_shaders}"

    expected_structs = {
        "crates/tria-wgpu/src/gpu_types_v4.rs::CameraUniformV4",
        "crates/tria-wgpu/src/gpu_types_v4.rs::MaterialUniformV4",
        "crates/tria-wgpu/src/gpu_types_v4.rs::GpuLightV4",
        "crates/tria-wgpu/src/gpu_types_v4.rs::PostUniformV4",
        "crates/tria-wgpu/src/gpu_types_v5.rs::CsmUniformV5",
        "crates/tria-wgpu/src/gpu_types_v5.rs::PhysicalMaterialUniformV5",
    }
    missing_structs = expected_structs - by_cat.get("unwired_uniform_struct", set())
    assert not missing_structs, f"Negative control missed unwired structs: {missing_structs}"

    expected_crates = {
        "crates/tria-lod",
        "crates/tria-particles",
        "crates/tria-physics",
        "crates/tria-shader",
        "crates/tria-shadows",
        "crates/tria-splats",
    }
    missing_crates = expected_crates - by_cat.get("unwired_crate", set())
    assert not missing_crates, f"Negative control missed unwired crates: {missing_crates}"

    # Wired baseline core crates/shaders must NOT be false positives
    assert "crates/tria-wgpu/src/forward.wgsl" not in by_cat.get("unwired_shader", set())
    assert "crates/tria-wgpu/src/present.wgsl" not in by_cat.get("unwired_shader", set())
    assert "crates/tria-math" not in by_cat.get("unwired_crate", set())
    assert "crates/tria-render" not in by_cat.get("unwired_crate", set())

    expected_studio = {
        "apps/studio/index_v4.html",
        "apps/studio/index_v5.html",
    }
    missing_studio = expected_studio - by_cat.get("fake_canvas2d_renderer", set())
    assert not missing_studio, f"Negative control missed fake Canvas2D studio files: {missing_studio}"
    assert "apps/studio/index.html" not in by_cat.get("fake_canvas2d_renderer", set())

    # Verify --allow-baseline-studio suppresses only studio findings
    rc_allow, data_allow = run_cli("--root", str(ROOT), "--allow-baseline-studio")
    assert rc_allow != 0, "Expected nonzero exit even with --allow-baseline-studio"
    assert not any(f["category"] == "fake_canvas2d_renderer" for f in data_allow["findings"])

    print(
        f"[PASS] negative_control_baseline_repo: caught {data['finding_count']} findings "
        f"({ {k: len(v) for k, v in sorted(by_cat.items())} })"
    )


def test_positive_control_clean_fixture() -> None:
    """Positive control: cleanly wired shader, uniform struct, crate, and WebGPU studio exits 0."""
    with tempfile.TemporaryDirectory(prefix="tria_wiring_pos_") as tmp:
        root = Path(tmp)
        (root / "crates/tria-core/src").mkdir(parents=True)
        (root / "crates/tria-wgpu/src").mkdir(parents=True)
        (root / "crates/tria-wgpu/shaders").mkdir(parents=True)
        (root / "apps/studio/src").mkdir(parents=True)

        (root / "crates/tria-core/Cargo.toml").write_text(
            '[package]\nname = "tria-core"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-core/src/lib.rs").write_text(
            "pub fn answer() -> u32 { 42 }\n",
            encoding="utf-8",
        )

        (root / "crates/tria-wgpu/Cargo.toml").write_text(
            '[package]\nname = "tria-wgpu"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/shaders/main.wgsl").write_text(
            "@vertex fn vs() -> @builtin(position) vec4f { return vec4f(0.0); }\n",
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/src/gpu_types_v1.rs").write_text(
            'pub const MAIN_WGSL: &str = include_str!("../shaders/main.wgsl");\n'
            "pub struct MainUniform { pub value: [f32; 4] }\n",
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/src/pipeline.rs").write_text(
            "use crate::gpu_types_v1::{MAIN_WGSL, MainUniform};\n"
            "pub fn init() -> (usize, &'static str, u32) {\n"
            "    let _u = MainUniform { value: [0.0; 4] };\n"
            "    (std::mem::size_of::<MainUniform>(), MAIN_WGSL, tria_core::answer())\n"
            "}\n",
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/src/lib.rs").write_text(
            "pub mod gpu_types_v1;\npub mod pipeline;\n",
            encoding="utf-8",
        )

        (root / "apps/studio/Cargo.toml").write_text(
            '[package]\nname = "tria-studio"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "apps/studio/src/lib.rs").write_text(
            "pub fn boot() { let _ = tria_wgpu::pipeline::init(); }\n",
            encoding="utf-8",
        )
        (root / "apps/studio/index.html").write_text(
            "<canvas id='gpu'></canvas><script>navigator.gpu.requestAdapter();</script>\n",
            encoding="utf-8",
        )

        rc, data = run_cli("--root", str(root))
        assert rc == 0, f"Positive control failed unexpectedly: {data}"
        assert data["passed"] is True and data["finding_count"] == 0
        print("[PASS] positive_control_clean_fixture: 0 findings, exit 0")


def test_cfg_test_only_is_rejected() -> None:
    """Guard: references inside #[cfg(test)] or comments MUST NOT satisfy the gate."""
    with tempfile.TemporaryDirectory(prefix="tria_wiring_cfgtest_") as tmp:
        root = Path(tmp)
        (root / "crates/tria-dead/src").mkdir(parents=True)
        (root / "crates/tria-wgpu/src").mkdir(parents=True)
        (root / "crates/tria-wgpu/shaders").mkdir(parents=True)

        (root / "crates/tria-dead/Cargo.toml").write_text(
            '[package]\nname = "tria-dead"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-dead/src/lib.rs").write_text("pub fn noop() {}\n", encoding="utf-8")

        (root / "crates/tria-wgpu/Cargo.toml").write_text(
            '[package]\nname = "tria-wgpu"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/shaders/fake.wgsl").write_text("// fake\n", encoding="utf-8")
        (root / "crates/tria-wgpu/src/gpu_types_v9.rs").write_text(
            'pub const FAKE_WGSL: &str = include_str!("../shaders/fake.wgsl");\n'
            "pub struct FakeUniform { pub a: f32 }\n",
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/src/lib.rs").write_text(
            "pub mod gpu_types_v9;\n"
            "// Commented out: FakeUniform FAKE_WGSL tria_dead::noop();\n"
            "#[cfg(test)]\n"
            "mod tests {\n"
            "    use crate::gpu_types_v9::{FAKE_WGSL, FakeUniform};\n"
            "    #[test] fn t() { let _ = (FAKE_WGSL, FakeUniform { a: 0.0 }); tria_dead::noop(); }\n"
            "}\n",
            encoding="utf-8",
        )

        rc, data = run_cli("--root", str(root))
        assert rc != 0, f"Expected nonzero exit when references are test/comment-only: {data}"
        cats = {f["category"] for f in data["findings"]}
        assert {"unwired_shader", "unwired_uniform_struct", "unwired_crate"} <= cats, (
            f"Expected all 3 unwired categories, got {cats}: {data}"
        )
        print(f"[PASS] cfg_test_only_is_rejected: caught {data['finding_count']} findings across {sorted(cats)}")


def main() -> int:
    test_negative_control_baseline_repo()
    test_positive_control_clean_fixture()
    test_cfg_test_only_is_rejected()
    print("All wiring_gate self-tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
