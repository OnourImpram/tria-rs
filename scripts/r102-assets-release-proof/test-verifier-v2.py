#!/usr/bin/env python3
"""Synthetic verifier regression only; no test/product runtime simulation claims."""
from pathlib import Path
import runpy
import unittest

G=runpy.run_path(str(Path(__file__).with_name("verify-r102-pcd-rgba-v2.py")))
check=G["native_sentinels"]
prefix="R102_PCD_RGBA_REQUIRED "
BASE="\n".join(
    ("assertion `left == right` failed: " if s!="dense" else "")+prefix+s
    for s in G["NATIVE_REDS"].values()
)
class ExactSentinels(unittest.TestCase):
    def test_distinct_binary_and_compressed(self):
        check(BASE,True)
        check("",False)
        self.assertEqual(BASE.count(prefix+"valid binary"),2)
    def test_missing_binary_not_satisfied_by_compressed(self):
        with self.assertRaises(AssertionError):
            check("\n".join(l for l in BASE.splitlines() if not l.endswith(prefix+"valid binary")),True)
    def test_duplicate_and_unknown_are_rejected(self):
        for extra in ("valid binary","valid binary_compressed","valid binary_compressed_extra","unexpected"):
            with self.subTest(extra=extra),self.assertRaises(AssertionError):
                check(BASE+"\n"+prefix+extra,True)
    def test_arbitrary_context_and_bad_suffix_rejected(self):
        for malformed in ("ignored "+prefix+"valid binary",prefix+"valid binary trailing",prefix+"valid binary "+prefix+"valid binary_compressed"):
            with self.subTest(malformed=malformed),self.assertRaises(AssertionError):
                check(BASE+"\n"+malformed,True)
    def test_green_denies_any_sentinel(self):
        with self.assertRaises(AssertionError):
            check(prefix+"valid binary",False)
if __name__=="__main__":unittest.main(verbosity=2)
