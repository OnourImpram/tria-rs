#!/usr/bin/env python3
"""Small negative controls of the npm package boundary; no builds/network."""
from io import BytesIO
from pathlib import Path
import tarfile
import tempfile
import unittest

from npm_package_inventory import FILES_ALLOWLIST, PUBLIC_FILES, expected_members, verify_tarball


class NpmPackageInventoryTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root=Path(self.directory.name)
        self.stage=self.root / "stage"
        self.archive=self.root / "test.tgz"
        self.manifest={"files": sorted(FILES_ALLOWLIST)}
        self.sources=PUBLIC_FILES | {"src/engine.ts","src/types.d.ts","wasm/test.wasm","examples/first.mjs",
                                     "test/hidden.test.mjs","package-lock.json","tsconfig.json"}
        self.expected=expected_members(self.sources,self.manifest)
        for name in self.expected:
            path=self.stage/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(name.encode())

    def bundle(self, omit=None, extra=None, wrong=None, link=None, duplicate=None):
        with tarfile.open(self.archive,"w:gz") as package:
            def add(name, data):
                member=tarfile.TarInfo("package/"+name)
                member.size=len(data)
                package.addfile(member,BytesIO(data))
            for name in sorted(self.expected):
                if omit==name:
                    continue
                if link==name:
                    member=tarfile.TarInfo("package/"+name)
                    member.type=tarfile.SYMTYPE
                    member.linkname="/some/other/file"
                    package.addfile(member)
                else:
                    add(name,b"wrong" if wrong==name else (self.stage/name).read_bytes())
            if extra is not None:
                add(extra,b"unexpected")
            if duplicate is not None:
                add(duplicate,(self.stage/duplicate).read_bytes())
        return verify_tarball(self.archive,self.stage,self.expected)

    def test_exact_inventory_and_sizes(self):
        result=self.bundle()
        paths={entry["path"] for entry in result["files"]}
        self.assertEqual(paths,self.expected)
        self.assertIn("dist/engine.js.map",paths)
        self.assertNotIn("dist/types.js",paths)
        self.assertNotIn("test/hidden.test.mjs",paths)
        self.assertNotIn("package-lock.json",paths)
        self.assertEqual(result["archiveBytes"],self.archive.stat().st_size)
        self.assertEqual(result["unpackedBytes"],sum((self.stage/p).stat().st_size for p in paths))

    def test_unexpected_allowlist_and_public_sources(self):
        for files in ([*FILES_ALLOWLIST,"test"],[*FILES_ALLOWLIST,"src"],list(FILES_ALLOWLIST-{"wasm"})):
            with self.subTest(files=files),self.assertRaisesRegex(ValueError,"allowlist"):
                expected_members(self.sources,{"files":files})
        for extra in ("examples/.env","examples/secret.bin","src/test/private.ts","src/old.js"):
            with self.subTest(extra=extra),self.assertRaisesRegex(ValueError,"Unsafe|Unexpected"):
                expected_members(self.sources|{extra},self.manifest)

    def test_missing_and_stale_dist(self):
        for name in ("README.md","dist/engine.js","wasm/test.wasm"):
            with self.subTest(name=name),self.assertRaisesRegex(ValueError,"Missing npm members"):
                self.bundle(omit=name)
        for extra in ("dist/obsolete.js","examples/untracked.mjs","node_modules/private.js","test/hidden.test.mjs"):
            with self.subTest(extra=extra),self.assertRaisesRegex(ValueError,"Unexpected or duplicate"):
                self.bundle(extra=extra)

    def test_unsafe_duplicate_and_changed_payload(self):
        with self.assertRaisesRegex(ValueError,"Unexpected npm tar entry"):
            self.bundle(link="dist/engine.js")
        with self.assertRaisesRegex(ValueError,"Unsafe npm package path"):
            self.bundle(extra="../outside")
        with self.assertRaisesRegex(ValueError,"Unexpected or duplicate"):
            self.bundle(duplicate="package.json")
        with self.assertRaisesRegex(ValueError,"Packed npm bytes differ"):
            self.bundle(wrong="dist/engine.js")


if __name__=="__main__":
    unittest.main()
