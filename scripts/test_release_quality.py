"""Offline tests for attestation, not a substitute for pixel comparisons on a Vulkan adapter."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from parity_evidence import SCENE_LIMITS, parity_evidence
from package import project
from crate_bundle import prepare_shared_includes, verify_include_inventory
from verify_bundle import verify_archive


class TierEvidenceTests(unittest.TestCase):
    sample = ("running 1 test\ntest cpu_and_gpu_draw_the_same_picture ... Vulkan · 1× on llvmpipe\n"
              + "\n".join(f"{name:18} 0.100 {limit:.2f} 0.01 %" for name, limit in SCENE_LIMITS.items())
              + "\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")

    def test_exact_scene_contract(self):
        self.assertEqual(len(SCENE_LIMITS), 31)
        rows = self.sample.splitlines()
        stripped = "\n".join(s for s in rows if " %" not in s or s.split()[0] in {"clay", "aces", "agx"})
        for bad in [stripped, self.sample + "\nclay 0.100 0.30 0.01 %", self.sample.replace("0.30", "9.99", 1),
                    self.sample + "\nunknown 0.100 0.30 0.01 %", self.sample.replace("0.01 %", "200.00 %", 1)]:
            self.assertEqual(parity_evidence(bad, 0)["status"], "failed")

    def test_real_metrics_required(self):
        data = parity_evidence(self.sample, 0)
        self.assertEqual(data["adapter"], "llvmpipe")
        self.assertEqual(data["status"], "passed")
        self.assertEqual(data["scenes"]["agx"]["mean"], 0.1)

    def test_no_false_green(self):
        for needle, replacement in [
            ("Vulkan · 1×", "WebGL2 · GLES"),
            ("Vulkan · 1×", "Vulkan · Tier1"),
            ("1 passed;", "0 passed;"),
            ("agx  ", "wrong  "),
            ("0.100", "0.900"),
            ("0.100", "nan"),
        ]:
            with self.subTest(needle=needle):
                self.assertNotEqual(parity_evidence(self.sample.replace(needle, replacement), 0)["status"], "passed")
        self.assertEqual(parity_evidence("Error: AdapterUnavailable", 101)["status"], "adapter_unavailable")
        self.assertNotEqual(parity_evidence(self.sample, 101)["status"], "passed")
        self.assertNotEqual(parity_evidence(self.sample + "\nNOT RUN: full tier required", 0)["status"], "passed")


class ProjectInventoryTests(unittest.TestCase):
    def test_source_package_retains_checkout_line_endings(self):
        self.assertIn(".gitattributes", {name for name, _ in project()})


class CrateIncludeTests(unittest.TestCase):
    def test_doctest_and_shared_fixture_rewrites(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            crate = stage / "crates/tria"
            (crate / "src").mkdir(parents=True)
            (stage / "AGENTS.md").write_bytes(b"# guide")
            shared = stage / "crates/tria-assets/fixtures/ribbon.glb"
            shared.parent.mkdir(parents=True)
            shared.write_bytes(b"original fixture")
            shape_keys = shared.parent / "blender_shape_keys.glb"
            shape_keys.write_bytes(b"synthetic named shape keys")
            source = crate / "src/lib.rs"
            source.write_text('include_str!("../../../AGENTS.md");\n'
                              'include_bytes!("../../tria-assets/fixtures/ribbon.glb");\n'
                              'include_bytes!("../../tria-assets/fixtures/blender_shape_keys.glb");\n')
            self.assertEqual(len(prepare_shared_includes(stage, crate)), 3)
            self.assertIn('include_str!("../AGENTS.md")', source.read_text())
            self.assertIn('include_bytes!("../fixtures/ribbon.glb")', source.read_text())
            self.assertEqual((crate/"fixtures/ribbon.glb").read_bytes(), shared.read_bytes())
            self.assertEqual((crate/"fixtures/blender_shape_keys.glb").read_bytes(), shape_keys.read_bytes())
            verify_include_inventory(crate)
            (crate/"fixtures/ribbon.glb").unlink()
            with self.assertRaisesRegex(ValueError, "missing or nonlocal"):
                verify_include_inventory(crate)

    def test_noncanonical_staging_paths(self):
        # A portable lexical alias reproduces macOS /var -> /private/var and
        # Windows short-name temp roots without needing symlink privileges.
        with tempfile.TemporaryDirectory() as directory:
            real = Path(directory).resolve()
            stage = real / ".." / real.name
            crate = stage / "crates/tria"
            (crate / "src").mkdir(parents=True)
            (stage / "AGENTS.md").write_text("canonical guide")
            source = crate / "src/lib.rs"
            source.write_text('include_str!("../../../AGENTS.md");')
            self.assertEqual(len(prepare_shared_includes(stage, crate)), 1)
            self.assertIn('include_str!("../AGENTS.md")', source.read_text())
            verify_include_inventory(crate)

    def test_unknown_external_include_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            crate = stage / "crates/tria"
            (crate / "src").mkdir(parents=True)
            (crate / "src/lib.rs").write_text('include_bytes!("../../../unapproved");')
            with self.assertRaisesRegex(ValueError, "undeclared shared include"):
                prepare_shared_includes(stage, crate)


class ArchiveTests(unittest.TestCase):
    def archive(self, bad=False, extra=None, duplicate=False, metadata=None, missing=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "out.zip"
        data = {"src/x.rs": b"fn main(){}\n"}
        meta = dict(project_files=1, project_bytes=12, rust_files=1, rust_bytes=12, rust_lines=1,
                    vendor_files=0, vendor_bytes=0)
        if metadata:
            meta.update(metadata)
        data["BUNDLE.json"] = json.dumps(meta).encode()
        hashes = b"".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n".encode() for k, v in sorted(data.items()))
        data["SHA256SUMS"] = hashes + (hashes if duplicate else b"")
        if bad:
            data["src/x.rs"] += b"!"
        if extra:
            data[extra] = b"unexpected"
        if missing:
            del data[missing]
        with zipfile.ZipFile(path, "w") as out:
            for k, v in data.items():
                out.writestr("tria-rs/" + k, v)
        return path

    def test_valid(self):
        self.assertEqual(verify_archive(self.archive()), 2)

    def test_no_partial_or_ambiguous_verification(self):
        for opts in [{"bad": True}, {"extra": "new.txt"}, {"extra": "../outside"},
                     {"duplicate": True}, {"metadata": {"project_files": 10}}, {"missing": "src/x.rs"}]:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                verify_archive(self.archive(**opts))


if __name__ == "__main__":
    unittest.main()
