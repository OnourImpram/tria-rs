#!/usr/bin/env python3
"""Small synthetic fixtures exercise the Web build gate without compiling Rust."""
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

from artifact_inputs import (CONTRACTS, CRATE_REPORT, WEB_REPORT, WEB_STAMP,
                             WEB_REBUILD_FILES, file_sha, input_snapshot)
from package import project
from web_sources import OUTPUT_NAMES, verify_current, write_binding, wasm_inventory
import test_package_inventory


class WebBindingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_package_inventory.DistributionInventoryTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.put = self.fixture.put
        self.put('crates/tria-wasm/Cargo.toml',
                 b'[package]\nname="tria-wasm"\nversion="1.0.0"\n[dependencies]\ntria={path="../tria"}')
        self.put('crates/tria-wasm/Cargo.lock', b'version=4')
        self.put('crates/tria-wasm/src/lib.rs',
                 b'pub fn version()->&\'static str {"1.0.0"}\ninclude_str!("../README.md");')
        self.put('crates/tria-wasm/README.md', b'compile-time crate guide')
        self.put('packages/tria-web/package.json', b'{"name":"fixture"}')
        for name in OUTPUT_NAMES:
            self.put(name, b'synthetic output ' + name.encode())
        for name in ('scripts/web_sources.py', 'scripts/notices.py', 'packages/tria-web/check-wasm-binding.mjs'):
            self.put(name, (Path(__file__).resolve().parents[1]/name).read_bytes())
        self.put('scripts/license-sources/sources.json', b'[]')
        self.fixture.git_setup()
        self.names = self.source_names()

    def source_names(self):
        return {name for name,_ in project(self.root)}

    def record(self, mode='fresh_build'):
        # Synthetic records are only controls for the validators.
        tools = dict.fromkeys(('cargo','rustc','python','wasm-bindgen','zlib'), 'synthetic control')
        if mode == 'manual_unverified':
            tools = {'manual_record':'synthetic manual record'}
        options = {'contract':CONTRACTS['web'], 'environment_sha256':{}, 'cargo_config_sha256':{}}
        binding = write_binding(self.root,self.names,mode,tools,options)
        subprocess.run(['git','-C',str(self.root),'add',WEB_REPORT,WEB_STAMP],check=True)
        self.names = self.source_names()
        return binding

    def test_exact_fresh_inventory_and_manual_opt_in(self):
        record = self.record()
        self.assertEqual(set(record['outputs']), OUTPUT_NAMES)
        self.assertEqual(len(record['outputs']),11)
        self.assertEqual(verify_current(self.root,self.names,require_tracked=True),record)
        self.record('manual_unverified')
        with self.assertRaisesRegex(ValueError,'fresh build binding'):
            verify_current(self.root,self.names)
        self.assertEqual(verify_current(self.root,self.names,allow_manual=True)['mode'],'manual_unverified')

    def test_missing_legacy_and_untracked_generated_files(self):
        with self.assertRaisesRegex(ValueError,'legacy stamp'):
            verify_current(self.root,self.names)
        self.record()
        with self.assertRaisesRegex(ValueError,'missing tracked generated files'):
            verify_current(self.root,self.names-{WEB_REPORT},require_tracked=True)

    def test_semantics_literal_and_builder_inputs(self):
        record=self.record()
        for name in ('crates/tria-wasm/src/lib.rs','crates/tria-wasm/README.md',
                     'rust-toolchain.toml','scripts/web_sources.py','scripts/notices.py',
                     'scripts/license-sources/sources.json','crates/tria/src/lib.rs'):
            with self.subTest(name=name):
                self.assertIn(name,record['inputs']['files'])
                p=self.root/name
                old=p.read_bytes()
                p.write_bytes(old+b'\nchanged')
                with self.assertRaisesRegex(ValueError,'build inputs changed'):
                    verify_current(self.root,self.names)
                p.write_bytes(old)
        self.assertEqual(verify_current(self.root,self.names),record)

    def test_generated_tamper_extra_missing_and_duplicate_stamp(self):
        self.record()
        path=self.root/'packages/tria-web/wasm/tria_wasm_bg.wasm'
        old=path.read_bytes()
        path.write_bytes(old+b'bad')
        with self.assertRaisesRegex(ValueError,'artifact checksum'):
            verify_current(self.root,self.names)
        path.write_bytes(old)
        path.unlink()
        with self.assertRaisesRegex(ValueError,'inventory mismatch'):
            verify_current(self.root,self.names)
        path.write_bytes(old)
        extra=self.put('packages/tria-web/wasm/extra.txt',b'unknown')
        with self.assertRaisesRegex(ValueError,'inventory mismatch'):
            self.record('manual_unverified')
        extra.unlink()
        stamp=self.root/WEB_STAMP
        stamp.write_bytes(stamp.read_bytes()+stamp.read_bytes().splitlines()[0]+b'\n')
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            verify_current(self.root,self.names)


    def test_fresh_preflight_allows_only_known_missing_web_outputs(self):
        record=self.record()
        for name in WEB_REBUILD_FILES:
            (self.root/name).unlink()
        names={name for name,_ in project(self.root,rebuilding_web=True)}
        self.assertEqual(names,self.names)
        self.assertEqual(input_snapshot(self.root,names,'web'),record['inputs'])
        wasm_inventory(self.root,require=False)
        with self.assertRaisesRegex(ValueError,'Missing or non-regular'):
            list(project(self.root))
        with self.assertRaisesRegex(ValueError,'inventory mismatch'):
            verify_current(self.root,names)
        extra=self.put('packages/tria-web/wasm/extra.txt',b'unknown')
        with self.assertRaisesRegex(ValueError,'inventory mismatch'):
            wasm_inventory(self.root,require=False)
        extra.unlink()
        (self.root/'crates/tria-wasm/src/lib.rs').unlink()
        with self.assertRaisesRegex(ValueError,'Missing or non-regular'):
            list(project(self.root,rebuilding_web=True))

    def test_untracked_compile_tree_rejected_instead_of_omitted(self):
        self.record()
        path=self.root/'crates/tria-wasm/src/lib.rs'
        path.write_bytes(path.read_bytes()+b'\nmod untracked;')
        name='crates/tria-wasm/src/untracked.rs'
        self.put(name,b'pub fn helper() {}')
        with self.assertRaisesRegex(ValueError,'Untracked or missing build input: '+name):
            input_snapshot(self.root,self.source_names(),'web')
        subprocess.run(['git','-C',str(self.root),'add',name],check=True)
        self.names=self.source_names()
        self.assertIn(name,self.record()['inputs']['files'])
        self.put('crates/tria-wasm/build.rs',b'fn main() {}')
        with self.assertRaisesRegex(ValueError,'Untracked or missing build input: crates/tria-wasm/build.rs'):
            input_snapshot(self.root,self.source_names(),'web')

    def test_compiler_contract_changed(self):
        record=json.loads(json.dumps(self.record()))
        record['options']['contract']['target_feature']='-simd128'
        self.put(WEB_REPORT,json.dumps(record).encode())
        with self.assertRaisesRegex(ValueError,'build contract changed'):
            verify_current(self.root,self.names)

    @unittest.skipUnless(shutil.which('node'),'Node is not installed')
    def test_standalone_package_checks_outputs_but_not_rust_sources(self):
        script=self.root/'packages/tria-web/check-wasm-binding.mjs'
        # Package-only stages do not carry Rust sources or need Python.
        standalone=self.root/'standalone'
        def check(path=script):
            return subprocess.run(['node',str(path)],capture_output=True,text=True)
        self.record()
        shutil.copytree(script.parent,standalone)
        self.assertEqual(check().returncode,0)
        self.assertEqual(check(standalone/script.name).returncode,0)
        p=self.root/'crates/tria-wasm/src/lib.rs'
        p.write_bytes(p.read_bytes()+b'\n// changed source')
        self.assertNotEqual(check().returncode,0)
        self.assertEqual(check(standalone/script.name).returncode,0)
        with self.assertRaisesRegex(ValueError,'build inputs changed'):
            verify_current(self.root,self.names)
        self.record('manual_unverified')
        self.assertIn('fresh build binding',check().stderr)
        self.record()
        self.put('packages/tria-web/wasm/tria_wasm_gpu.js',b'changed glue')
        self.assertIn('artifact checksum',check().stderr)

    def test_pack_and_extracted_identical_repack_with_web_binding(self):
        self.record()
        self.fixture.synthetic_studio()
        self.fixture.synthetic_crate()
        name='dist/crates/tria-wasm-1.0.0.crate'
        stem='tria-wasm-1.0.0/'
        manifest=b'[package]\nname="tria-wasm"\nversion="1.0.0"'
        with tarfile.open(self.root/name,'w:gz') as archive:
            # Keep the original source's literal spacing except the staged
            # builder's approved local Tria version/path assignment rewrite.
            staged=(b'[package]\nname="tria-wasm"\nversion="1.0.0"\n[dependencies]\n'
                    b'tria={version = "=1.0.0", path ="../tria"}')
            entries={'Cargo.toml':manifest,'Cargo.toml.orig':staged,'LICENSE-MIT':b'fixture MIT license',
                     'LICENSE-APACHE':b'fixture Apache license',
                     'README.md':(self.root/'crates/tria-wasm/README.md').read_bytes(),
                     'src/lib.rs':(self.root/'crates/tria-wasm/src/lib.rs').read_bytes()}
            for key,data in entries.items():
                member=tarfile.TarInfo(stem+key)
                member.size=len(data)
                archive.addfile(member,io.BytesIO(data))
        self.fixture.synthetic_bindings(self.names)
        report=json.loads((self.root/CRATE_REPORT).read_bytes())
        digest=file_sha(self.root/name)
        report['binding']['outputs'][name]=digest
        report['sha256']['tria-wasm']=digest
        self.put(CRATE_REPORT,json.dumps(report).encode())

        path=self.root/'release.zip'
        def pack(root,dest):
            return subprocess.run([sys.executable,str(root/'scripts/package.py'),str(dest)],
                                   cwd=root,text=True,capture_output=True)
        result=pack(self.root,path)
        self.assertEqual(result.returncode,0,result.stderr)
        extracted=self.root/'extracted'
        with zipfile.ZipFile(path) as archive:
            archive.extractall(extracted)
            self.assertIn('tria-rs/'+WEB_REPORT,archive.namelist())
        tree=extracted/'tria-rs'
        verified=verify_current(tree,{name for name,_ in project(tree)},require_tracked=True)
        self.assertEqual(verified['mode'],'fresh_build')
        repack=self.root/'repack.zip'
        result=pack(tree,repack)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(file_sha(path),file_sha(repack))

        self.record('manual_unverified')
        original=file_sha(path)
        result=pack(self.root,path)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('fresh build binding',result.stderr)
        self.assertEqual(file_sha(path),original)


if __name__=='__main__':
    unittest.main()
