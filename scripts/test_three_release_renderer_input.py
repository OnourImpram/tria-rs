"""Pure provenance-only controls. Synthetic tar fixtures are not official Three."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

from three_release_renderer_input import (
    OFFICIAL, _read_build_snapshot, inspect_archive, verify_archive_bytes,
    verify_served_modules,
)

ROOT = Path(__file__).resolve().parents[1]


def synthetic_tar(entries=None):
    # No reference module is imported or evaluated; arbitrary fixture text only.
    meta = json.dumps({"name": "three", "version": "0.188.0",
                       "exports": {"./webgpu": "./build/three.webgpu.js"}}).encode()
    entries = entries if entries is not None else [
        ("package/package.json", meta, tarfile.REGTYPE),
        ("package/build/three.webgpu.js", b"synthetic entry", tarfile.REGTYPE),
        ("package/build/three.core.js", b"synthetic core", tarfile.REGTYPE),
        ("package/build/three.tsl.js", b"synthetic optional module", tarfile.REGTYPE),
        ("package/src/ignored.js", b"not a served build", tarfile.REGTYPE),
    ]
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for name, body, kind in entries:
            member = tarfile.TarInfo(name)
            member.type = kind
            if kind == tarfile.REGTYPE:
                member.size = len(body)
                archive.addfile(member, io.BytesIO(body))
            else:
                member.linkname = "three.core.js"
                archive.addfile(member)
    return data.getvalue()


def sha(bytes_):
    return hashlib.sha256(bytes_).hexdigest()


class OfficialRendererInputTests(unittest.TestCase):
    def test_archive_pin_is_actual_bridge_identity_not_historical_archive(self):
        bridge = json.loads((ROOT / "docs/evidence/three-glb-bridge/report.json").read_text())
        self.assertEqual(bridge["status"], "PASS")
        for key in ("name", "version", "revision", "bytes", "sha256", "integrity",
                    "shasum", "tag", "tagObject", "commit", "tree"):
            self.assertEqual(OFFICIAL[key], bridge["three"][key])
        self.assertEqual(bridge["browser"]["renderer"], "none")
        historical = json.loads((ROOT / "docs/evidence/three.json").read_text())
        self.assertEqual((historical["package_version"], historical["source_revision"]),
                         ("0.187.0", "188dev"))
        self.assertNotEqual(historical["sha256"], OFFICIAL["sha256"])

    def test_absent_archive_is_not_run_and_wrong_same_size_archive_fails_pin(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.tgz"
            self.assertEqual(inspect_archive(None)["status"], "NOT RUN")
            self.assertEqual(inspect_archive(missing)["status"], "NOT RUN")
            with self.assertRaisesRegex(ValueError, "archive byte count"):
                verify_archive_bytes(b"wrong")
            wrong = bytes(OFFICIAL["bytes"])
            with self.assertRaisesRegex(ValueError, "archive SHA-256"):
                verify_archive_bytes(wrong)
            # Even a perfect synthetic package structure is not a trusted archive.
            archive = Path(directory) / "synthetic.tgz"
            archive.write_bytes(synthetic_tar())
            with self.assertRaisesRegex(ValueError, "archive byte count"):
                inspect_archive(archive)

    def test_cli_reports_not_run_or_fail_without_a_reference_archive(self):
        script = ROOT / "scripts/three_release_renderer_input.py"
        missing = subprocess.run([sys.executable, "-B", str(script)], capture_output=True, check=True)
        report = json.loads(missing.stdout)
        self.assertEqual((report["status"], report["comparisonStatus"], report["runtimeRevision"]),
                         ("NOT RUN", "NOT RUN", None))
        self.assertNotIn("buildModules", report)
        with tempfile.TemporaryDirectory() as directory:
            wrong = Path(directory) / "wrong.tgz"
            wrong.write_bytes(b"not an archive")
            rejected = subprocess.run([sys.executable, "-B", str(script), "--archive", str(wrong)],
                                      capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            report = json.loads(rejected.stdout)
            self.assertEqual((report["status"], report["comparisonStatus"]), ("FAIL", "NOT RUN"))
            self.assertNotIn("buildModules", report)

    def test_synthetic_snapshot_catalogs_exact_flat_build_bytes_only(self):
        snapshot = _read_build_snapshot(synthetic_tar())
        self.assertEqual(set(snapshot.modules), {"three.webgpu.js", "three.core.js", "three.tsl.js"})
        inventory = snapshot.inventory()
        self.assertEqual(inventory["three.webgpu.js"],
                         {"bytes": len(b"synthetic entry"), "sha256": sha(b"synthetic entry")})
        self.assertEqual(inventory["three.core.js"]["sha256"], sha(b"synthetic core"))
        self.assertNotIn("ignored.js", inventory)
        with self.assertRaises(TypeError):
            snapshot.modules["three.webgpu.js"] = b"replacement"

    def test_release_metadata_entrypoint_and_regular_modules_required(self):
        def entries(meta, entry_type=tarfile.REGTYPE, extra=()):
            return [("package/package.json", json.dumps(meta).encode(), tarfile.REGTYPE),
                    ("package/build/three.webgpu.js", b"entry", entry_type),
                    ("package/build/three.core.js", b"core", tarfile.REGTYPE), *extra]
        good = {"name": "three", "version": "0.188.0",
                "exports": {"./webgpu": "./build/three.webgpu.js"}}
        with self.assertRaisesRegex(ValueError, "package identity"):
            _read_build_snapshot(synthetic_tar(entries({**good, "version": "0.187.0"})))
        with self.assertRaisesRegex(ValueError, "WebGPU export"):
            _read_build_snapshot(synthetic_tar(entries({**good, "exports": {"./webgpu": "./other.js"}})))
        with self.assertRaisesRegex(ValueError, "regular module"):
            _read_build_snapshot(synthetic_tar(entries(good, tarfile.SYMTYPE)))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _read_build_snapshot(synthetic_tar(entries(good, extra=[
                ("package/build/THREE.CORE.js", b"collision", tarfile.REGTYPE)])))
        missing = entries(good)[:2]
        with self.assertRaisesRegex(ValueError, "missing required build modules"):
            _read_build_snapshot(synthetic_tar(missing))

    def test_served_hashes_and_actual_revision_are_separate_required_controls(self):
        snapshot = _read_build_snapshot(synthetic_tar())
        rows = [{"path": "/reference-release/" + name, "sha256": m["sha256"]}
                for name, m in snapshot.inventory().items() if name != "three.tsl.js"]
        actual = verify_served_modules(snapshot, rows, "188")
        self.assertEqual(set(actual), {"three.webgpu.js", "three.core.js"})
        for revision in ("188dev", "187", None, 188):
            with self.assertRaisesRegex(ValueError, "official runtime revision"):
                verify_served_modules(snapshot, rows, revision)
        with self.assertRaisesRegex(ValueError, "entrypoint was not served"):
            verify_served_modules(snapshot, [r for r in rows if not r['path'].endswith('three.webgpu.js')], "188")
        with self.assertRaisesRegex(ValueError, "served module byte digest mismatch"):
            verify_served_modules(snapshot, [{**rows[0], "sha256": "0" * 64}, rows[1]], "188")
        with self.assertRaisesRegex(ValueError, "unverified renderer route"):
            verify_served_modules(snapshot, [*rows, {"path": "/reference/three.webgpu.js",
                                                        "sha256": rows[0]["sha256"]}], "188")
        with self.assertRaisesRegex(ValueError, "unverified renderer route"):
            verify_served_modules(snapshot, [*rows, {"path": None, "sha256": rows[0]["sha256"]}], "188")
        with self.assertRaisesRegex(ValueError, "unverified renderer route"):
            verify_served_modules(snapshot, [*rows, {"path": "/reference-release/not-in-pin.js",
                                                        "sha256": rows[0]["sha256"]}], "188")

if __name__ == "__main__":
    unittest.main()
