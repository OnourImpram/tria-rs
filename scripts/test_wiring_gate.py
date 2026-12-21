#!/usr/bin/env python3
"""Self-test for scripts/wiring_gate.py with BOTH negative and positive controls.

- Negative control: builds an unwired synthetic repo fixture containing dead WGSL
  shaders, unused GPU uniform structs, unreferenced crates (including an unwired
  WASM cdylib with comment-only/test-only package references), and fake Canvas2D
  studio HTMLs, and asserts nonzero exit catching every category.
- Positive control: builds a clean synthetic repo fixture where shaders, uniform
  structs, crates, a WASM cdylib imported by `packages/<pkg>/src/index.ts`, and
  a pure WebGPU+WASM putImageData studio HTML are genuinely wired, and asserts exit 0.
- Test-only bypass guard: verifies references inside `#[cfg(test)]` or comments
  NEVER satisfy the gate.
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


def test_negative_control_unwired_fixture() -> None:
    """Negative control: must catch unwired shaders, structs, crates, wasm cdylib, and Canvas2D fakes."""
    with tempfile.TemporaryDirectory(prefix="tria_wiring_neg_") as tmp:
        root = Path(tmp)
        (root / "crates/tria-core/src").mkdir(parents=True)
        (root / "crates/tria-unwired/src").mkdir(parents=True)
        (root / "crates/tria-wasm/src").mkdir(parents=True)
        (root / "crates/tria-wgpu/src").mkdir(parents=True)
        (root / "crates/tria-wgpu/shaders").mkdir(parents=True)
        (root / "apps/studio/src").mkdir(parents=True)
        (root / "packages/tria-web/src").mkdir(parents=True)
        (root / "packages/tria-web/wasm").mkdir(parents=True)

        (root / "crates/tria-core/Cargo.toml").write_text(
            '[package]\nname = "tria-core"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-core/src/lib.rs").write_text("pub fn live() -> u32 { 1 }\n", encoding="utf-8")

        (root / "crates/tria-unwired/Cargo.toml").write_text(
            '[package]\nname = "tria-unwired"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-unwired/src/lib.rs").write_text("pub fn dead() {}\n", encoding="utf-8")

        (root / "crates/tria-wasm/Cargo.toml").write_text(
            '[package]\nname = "tria-wasm"\nversion = "1.0.0"\nedition = "2024"\n'
            '[lib]\ncrate-type = ["cdylib", "rlib"]\n'
            '[dependencies]\nwasm-bindgen = "=0.2.105"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-wasm/src/lib.rs").write_text(
            "#[wasm_bindgen]\npub fn version() -> &'static str { \"1.0.0\" }\n",
            encoding="utf-8",
        )
        # Comment-only / generated-wasm / test-file mentions MUST NOT satisfy the gate!
        (root / "packages/tria-web/wasm/tria_wasm.js").write_text(
            "export function version() { return '1.0.0'; }\n",
            encoding="utf-8",
        )
        (root / "packages/tria-web/src/index.ts").write_text(
            "// import { version } from '../wasm/tria_wasm.js';\nexport const stub = 1;\n",
            encoding="utf-8",
        )
        (root / "packages/tria-web/src/index.test.ts").write_text(
            "import { version } from '../wasm/tria_wasm.js';\nconsole.log(version());\n",
            encoding="utf-8",
        )

        (root / "crates/tria-wgpu/Cargo.toml").write_text(
            '[package]\nname = "tria-wgpu"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/shaders/live.wgsl").write_text("// live\n", encoding="utf-8")
        (root / "crates/tria-wgpu/shaders/dead_v4.wgsl").write_text("// dead\n", encoding="utf-8")
        (root / "crates/tria-wgpu/src/gpu_types_v4.rs").write_text(
            'pub const LIVE_WGSL: &str = include_str!("../shaders/live.wgsl");\n'
            'pub const DEAD_WGSL: &str = include_str!("../shaders/dead_v4.wgsl");\n'
            "pub struct LiveUniform { pub v: f32 }\n"
            "pub struct DeadUniform { pub v: f32 }\n",
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/src/pipeline.rs").write_text(
            "use crate::gpu_types_v4::{LIVE_WGSL, LiveUniform};\n"
            "pub fn run() -> (usize, &'static str, u32) {\n"
            "    let _u = LiveUniform { v: 1.0 };\n"
            "    (std::mem::size_of::<LiveUniform>(), LIVE_WGSL, tria_core::live())\n"
            "}\n",
            encoding="utf-8",
        )
        (root / "crates/tria-wgpu/src/lib.rs").write_text(
            "pub mod gpu_types_v4;\npub mod pipeline;\n",
            encoding="utf-8",
        )

        (root / "apps/studio/Cargo.toml").write_text(
            '[package]\nname = "tria-studio"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "apps/studio/src/lib.rs").write_text(
            "pub fn boot() { let _ = tria_wgpu::pipeline::run(); }\n",
            encoding="utf-8",
        )
        (root / "apps/studio/index.html").write_text(
            "<canvas id='gpu'></canvas><canvas id='cpu'></canvas>"
            "<script>const c=cpu.getContext('2d');wasm_bindgen();c.putImageData(img,0,0);</script>\n",
            encoding="utf-8",
        )
        (root / "apps/studio/index_v4.html").write_text(
            "<canvas id='c'></canvas><script>const ctx=c.getContext('2d');ctx.fillRect(0,0,10,10);</script>\n",
            encoding="utf-8",
        )
        (root / "apps/studio/index_v5.html").write_text(
            "<canvas id='c'></canvas><script>const ctx=c.getContext('2d');ctx.beginPath();ctx.arc(0,0,5,0,6);ctx.fill();</script>\n",
            encoding="utf-8",
        )

        rc, data = run_cli("--root", str(root))
        assert rc != 0, "Expected nonzero exit on unwired negative-control fixture"
        assert data["passed"] is False

        by_cat: dict[str, set[str]] = {}
        for f in data["findings"]:
            by_cat.setdefault(f["category"], set()).add(f["target"])

        assert "crates/tria-wgpu/shaders/dead_v4.wgsl" in by_cat.get("unwired_shader", set())
        assert "crates/tria-wgpu/shaders/live.wgsl" not in by_cat.get("unwired_shader", set())
        assert "crates/tria-wgpu/src/gpu_types_v4.rs::DeadUniform" in by_cat.get("unwired_uniform_struct", set())
        assert "crates/tria-wgpu/src/gpu_types_v4.rs::LiveUniform" not in by_cat.get("unwired_uniform_struct", set())
        assert {"crates/tria-unwired", "crates/tria-wasm"} <= by_cat.get("unwired_crate", set())
        assert "crates/tria-core" not in by_cat.get("unwired_crate", set())
        assert {"apps/studio/index_v4.html", "apps/studio/index_v5.html"} <= by_cat.get(
            "fake_canvas2d_renderer", set()
        )
        assert "apps/studio/index.html" not in by_cat.get("fake_canvas2d_renderer", set())

        rc_allow, data_allow = run_cli("--root", str(root), "--allow-baseline-studio")
        assert rc_allow != 0, "Expected nonzero exit even with --allow-baseline-studio"
        assert not any(f["category"] == "fake_canvas2d_renderer" for f in data_allow["findings"])

        print(
            f"[PASS] negative_control_unwired_fixture: caught {data['finding_count']} findings "
            f"({ {k: len(v) for k, v in sorted(by_cat.items())} })"
        )


def test_positive_control_clean_fixture() -> None:
    """Positive control: cleanly wired shader, uniform struct, crates, wasm package, and studio exits 0."""
    with tempfile.TemporaryDirectory(prefix="tria_wiring_pos_") as tmp:
        root = Path(tmp)
        (root / "crates/tria-core/src").mkdir(parents=True)
        (root / "crates/tria-wasm/src").mkdir(parents=True)
        (root / "crates/tria-wgpu/src").mkdir(parents=True)
        (root / "crates/tria-wgpu/shaders").mkdir(parents=True)
        (root / "apps/studio/src").mkdir(parents=True)
        (root / "packages/tria-web/src").mkdir(parents=True)

        (root / "crates/tria-core/Cargo.toml").write_text(
            '[package]\nname = "tria-core"\nversion = "1.0.0"\nedition = "2024"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-core/src/lib.rs").write_text(
            "pub fn answer() -> u32 { 42 }\n",
            encoding="utf-8",
        )

        (root / "crates/tria-wasm/Cargo.toml").write_text(
            '[package]\nname = "tria-wasm"\nversion = "1.0.0"\nedition = "2024"\n'
            '[lib]\ncrate-type = ["cdylib", "rlib"]\n'
            '[dependencies]\nwasm-bindgen = "=0.2.105"\n',
            encoding="utf-8",
        )
        (root / "crates/tria-wasm/src/lib.rs").write_text(
            "#[wasm_bindgen]\npub fn tria_wasm_version() -> &'static str { \"1.0.0\" }\n",
            encoding="utf-8",
        )
        (root / "packages/tria-web/src/index.ts").write_text(
            "import init, { tria_wasm_version } from '../wasm/tria_wasm.js';\n"
            "export { init, tria_wasm_version };\n",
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
            "<canvas id='gpu'></canvas><canvas id='cpu'></canvas>"
            "<script>const c=cpu.getContext('2d');wasm_bindgen();c.putImageData(img,0,0);</script>\n",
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
    test_negative_control_unwired_fixture()
    test_positive_control_clean_fixture()
    test_cfg_test_only_is_rejected()
    print("All wiring_gate self-tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
