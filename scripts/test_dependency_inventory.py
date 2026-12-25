"""Controls for exact five-lockfile union, cache and vendored-source integrity."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dependency_inventory import REGISTRY, WORKSPACES, inspect_cache, locked_inventory, verify_vendor
from verify_offline import cargo_gates, check_vendor_config, cold_env


def sha(data):
    return hashlib.sha256(data).hexdigest()


class OfflineInventoryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.common=b'synthetic common package'
        self.wasm=b'synthetic wasm package'
        self.game=b'synthetic game package'
        for label,path in WORKSPACES.items():
            packages=[('common',self.common)]
            if label=='wasm':
                packages.append(('wasm-only',self.wasm))
            if label=='game':
                packages.append(('game-only',self.game))
            lock=Path(path).with_name('Cargo.lock')
            self.put(lock,('version=4\n'+''.join(
                f'[[package]]\nname="{name}"\nversion="1.0.0"\nsource="{REGISTRY}"\nchecksum="{sha(data)}"\n'
                for name,data in packages)).encode())
        self.inventory=locked_inventory(self.root)

    def put(self,path,value):
        file=self.root/path
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(value)
        return file

    def vendor(self):
        for identity,row in self.inventory['packages'].items():
            body=identity.encode()
            manifest=(f'[package]\nname="{row["name"]}"\nversion="{row["version"]}"\n').encode()
            self.put(Path('vendor')/identity/'Cargo.toml',manifest)
            self.put(Path('vendor')/identity/'src/lib.rs',body)
            self.put(Path('vendor')/identity/'.cargo-checksum.json',
                     json.dumps({'package':row['checksum'],'files':{
                         'Cargo.toml':sha(manifest),'src/lib.rs':sha(body)}}).encode())
        return self.root/'vendor'

    def test_unique_union_preserves_all_five_lockfiles(self):
        self.assertEqual(set(self.inventory['workspaces']),set(WORKSPACES))
        self.assertEqual(self.inventory['registry_packages'],3)
        self.assertEqual(self.inventory['packages']['common-1.0.0']['workspaces'],list(WORKSPACES))
        self.assertEqual(self.inventory['packages']['wasm-only-1.0.0']['workspaces'],['wasm'])
        self.assertEqual(self.inventory['packages']['game-only-1.0.0']['workspaces'],['game'])

    def test_conflicting_checksum_and_nonregistry_rejected(self):
        path=self.root/'apps/showcase-game/Cargo.lock'
        original=path.read_text()
        path.write_text(original.replace(sha(self.common),'0'*64))
        with self.assertRaisesRegex(ValueError,'Conflicting locked identity'):
            locked_inventory(self.root)
        path.write_text(original.replace(REGISTRY,'git+https://example.invalid'))
        with self.assertRaisesRegex(ValueError,'Unsupported external source'):
            locked_inventory(self.root)

    def test_vendor_missing_extra_tampered_files_and_package_checksum(self):
        vendor=self.vendor()
        result=verify_vendor(vendor,self.inventory)
        self.assertEqual(result['registry_packages'],3)
        self.assertEqual(result['verified_files'],6)
        # A package unique to an otherwise uncovered standalone workspace is
        # mandatory, even on the current host.
        hidden=self.root/'hidden'
        (vendor/'wasm-only-1.0.0').rename(hidden)
        with self.assertRaisesRegex(ValueError,'missing 1 .*wasm-only'):
            verify_vendor(vendor,self.inventory)
        hidden.rename(vendor/'wasm-only-1.0.0')
        extra=self.put('vendor/game-only-1.0.0/unlisted.txt',b'extra')
        with self.assertRaisesRegex(ValueError,'Vendor file inventory mismatch'):
            verify_vendor(vendor,self.inventory)
        extra.unlink()
        file=vendor/'game-only-1.0.0/src/lib.rs'
        original=file.read_bytes()
        file.write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError,'Vendor file checksum mismatch'):
            verify_vendor(vendor,self.inventory)
        file.write_bytes(original)
        meta=vendor/'common-1.0.0/.cargo-checksum.json'
        row=json.loads(meta.read_text())
        row['package']='0'*64
        meta.write_text(json.dumps(row))
        with self.assertRaisesRegex(ValueError,'Vendor package checksum mismatch'):
            verify_vendor(vendor,self.inventory)

    def test_cache_presence_and_archive_digest_are_distinct(self):
        self.put('cargo/registry/src/local/common-1.0.0/Cargo.toml',b'cached source')
        self.put('cargo/registry/cache/local/common-1.0.0.crate',self.common)
        self.put('cargo/registry/cache/local/wasm-only-1.0.0.crate',b'wrong archive')
        report=inspect_cache(self.root/'cargo',self.inventory)
        self.assertEqual(report['valid_cached_archive_digests'],1)
        self.assertEqual(report['missing_archives'],['game-only-1.0.0'])
        self.assertEqual(report['missing_sources'],['game-only-1.0.0','wasm-only-1.0.0'])
        self.assertEqual(report['unmatched_archive_digests'],['wasm-only-1.0.0'])

    def test_cold_environment_no_inherited_target_or_wrapper(self):
        with patch.dict(os.environ,{'CARGO_TARGET_DIR':'/cached','CARGO_HOME':'/cached-home',
                                    'CARGO_BUILD_BUILD_DIR':'/cached-build','RUSTC_WRAPPER':'w'},clear=False):
            env=cold_env('/cold/home','/cold/target')
        self.assertEqual(env['CARGO_HOME'],'/cold/home')
        self.assertEqual(env['CARGO_TARGET_DIR'],'/cold/target')
        self.assertEqual(env['CARGO_NET_OFFLINE'],'true')
        self.assertNotIn('RUSTC_WRAPPER',env)
        self.assertNotIn('CARGO_BUILD_BUILD_DIR',env)
        gates=cargo_gates()
        manifests={cmd[cmd.index('--manifest-path')+1] for cmd in gates.values()}
        self.assertEqual(manifests,set(WORKSPACES.values()))
        self.assertTrue(all('--locked' in cmd and '--offline' in cmd for cmd in gates.values()))

    def test_only_distribution_vendor_source_config(self):
        cfg=self.put('.cargo/config.toml',b'[source.crates-io]\nreplace-with="vendored-sources"\n[source.vendored-sources]\ndirectory="vendor"\n')
        check_vendor_config(self.root)
        cfg.write_text(cfg.read_text()+'[build]\ntarget-dir="/cached"\n')
        with self.assertRaisesRegex(ValueError,'Cargo source configuration'):
            check_vendor_config(self.root)


if __name__=='__main__':
    unittest.main()
