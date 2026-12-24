"""Offline tests for attestation, not a substitute for pixel comparisons on a Vulkan adapter."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from parity_evidence import parity_evidence
from verify_bundle import verify_archive


class TierEvidenceTests(unittest.TestCase):
    sample = """running 1 test
test cpu_and_gpu_draw_the_same_picture ... Vulkan · 1× on llvmpipe
scene                 mean   limit    over 16
clay                 0.012    0.30     0.00 %
aces                 0.051    0.30     0.00 %
agx                  0.100    0.30     0.01 %
ok
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out
"""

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
