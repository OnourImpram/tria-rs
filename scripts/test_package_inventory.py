"""Synthetic package controls; real Studio and .crate artifacts are checked by package.py in CI."""
import base64
import gzip
import io
import json
import sys
import zipfile
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from package import artifacts, expected_crates, project
from verify_bundle import manifests
from artifact_inputs import (input_snapshot, make_binding, file_sha, sha, CONTRACTS,
                             STUDIO_REPORT, CRATE_REPORT, CRATE_CONTRACT)


class DistributionInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.put('README.md', b'project')
        self.put('AGENTS.md', b'project guide')
        self.put('docs/scene.schema.json', b'{"fixture":true}')
        self.put('Cargo.lock', b'version=4')
        self.put('Cargo.toml', b'[workspace.package]\nversion="1.0.0"')
        self.put('crates/tria/Cargo.toml',
                 b'[package]\nname="tria"\nversion.workspace=true\ndescription="fixture crate"')
        self.put('crates/tria/src/lib.rs', b'pub fn example() {}')
        self.put('additional-root-file.txt', b'tracked outside traditional source groups')
        self.put('.gitattributes', b'* text=auto eol=lf')
        self.put('LICENSE-MIT', b'fixture MIT license')
        self.put('LICENSE-APACHE', b'fixture Apache license')
        self.put('rust-toolchain.toml', b'[toolchain]\nchannel="stable"')
        self.put('apps/studio/Cargo.toml', b'[package]\nname="studio"\nversion="1.0.0"\n[dependencies]\ntria={path="../../crates/tria"}')
        self.put('apps/studio/Cargo.lock', b'version=4')
        self.put('apps/studio/index.html', b'fixture Studio template')
        self.put('apps/studio/node_editor.js', b'fixture node editor')
        self.put('apps/studio/src/lib.rs', b'include_bytes!("../../../crates/tria/fixtures/model.bin");')
        self.put('crates/tria/fixtures/model.bin', b'fixture model')
        self.put('docs/STUDIO-LICENSES.txt', b'fixture notices')
        for name in ('package.py','artifact_inputs.py','verify_bundle.py','studio.py','crate_bundle.py'):
            self.put('scripts/'+name, (Path(__file__).resolve().parent/name).read_bytes())

    def put(self, name, content):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        return p

    def source_manifest(self):
        names = {p.relative_to(self.root).as_posix() for p in self.root.rglob('*') if p.is_file()}
        for name, data in manifests(names, lambda name: (self.root / name).read_bytes()).items():
            self.put(name, data)
        return names

    def git_setup(self):
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        subprocess.run(['git', '-C', str(self.root), 'add', '--all'], check=True)

    def test_git_selection_excludes_untracked_local_files_and_keeps_all_tracked(self):
        self.git_setup()
        self.put('docs/not-for-release.txt', b'synthetic marker')
        self.put('crates/tria/scratch/temporary.rs', b'synthetic marker')
        names = {name for name, _ in project(self.root)}
        self.assertIn('additional-root-file.txt', names)
        self.assertNotIn('docs/not-for-release.txt', names)
        self.assertNotIn('crates/tria/scratch/temporary.rs', names)

    def test_source_manifest_selection_and_tamper_rejection(self):
        original = self.source_manifest()
        self.put('docs/not-for-release.txt', b'synthetic marker')
        self.assertEqual({name for name, _ in project(self.root)}, original)
        self.put('AGENTS.md', b'changed')
        with self.assertRaisesRegex(ValueError, 'Archived source changed'):
            list(project(self.root))

    def test_symlinked_source_rejected_even_when_contents_match(self):
        self.source_manifest()
        old = self.root / 'AGENTS.md'
        dest = self.root / 'copy.md'
        dest.write_bytes(old.read_bytes())
        old.unlink()
        try:
            old.symlink_to(dest)
        except OSError:
            self.skipTest('symlinks are not enabled')
        with self.assertRaisesRegex(ValueError, 'Missing or non-regular'):
            list(project(self.root))

    def synthetic_studio(self):
        # Container positive control only, not a runnable renderer.
        payload = gzip.compress(b'\0asm\x01\0\0\0', mtime=0)
        return self.put('dist/Tria-Studio.html', b"<!doctype html>\nconst wasmGz = Uint8Array.from(atob('"
                        + base64.b64encode(payload) + b"'), c=>c.charCodeAt(0));")

    def synthetic_crate(self, package='tria', version='1.0.0', member='Cargo.toml', extras=(), lib=b'pub fn example() {}'):
        p = self.root / 'dist/crates/tria-1.0.0.crate'
        p.parent.mkdir(parents=True, exist_ok=True)
        manifest = f'[package]\nname="{package}"\nversion="{version}"'.encode()
        with tarfile.open(p, 'w:gz') as archive:
            # The synthetic normalized manifest differs from the staged
            # original. Canonical generated positive bytes are independent
            # fixture literals, not values derived from the product validator.
            staged = (b'[package]\nname="tria"\nversion.workspace=true\n'
                      b'description="fixture crate"')
            generated_readme = (b'# tria\n\nfixture crate.\n\nPart of Tria.rs 1.0.0. '
                                b'See the distribution for the API guide, tests and implementation limits.\n')
            entries = {member: manifest, 'Cargo.toml.orig':staged, 'LICENSE-MIT':b'fixture MIT license',
                       'LICENSE-APACHE':b'fixture Apache license', 'README.md':generated_readme,
                       'src/lib.rs':lib, 'fixtures/model.bin':b'fixture model'}
            entries.update(dict(extras))
            for name, data in entries.items():
                info = tarfile.TarInfo('tria-1.0.0/' + name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        return p

    def synthetic_bindings(self, names, mode='fresh_build', shared=None):
        # Explicitly synthetic records to exercise validators, not production
        # attestations or a substitute for a real Rust/WASM build.
        def record(kind,outputs):
            tools={k:'synthetic control' for k in ('cargo','rustc','python','wasm-bindgen','zlib')}
            options={'contract':CONTRACTS[kind], 'environment_sha256':{}, 'cargo_config_sha256':{}}
            return make_binding(kind,input_snapshot(self.root,names,kind),outputs,tools,options,mode)
        studio='dist/Tria-Studio.html'
        crate='dist/crates/tria-1.0.0.crate'
        studio_record=record('studio',{studio:file_sha(self.root/studio)})
        studio_record['embedded_wasm_sha256']=sha(b'\0asm\x01\0\0\0')
        self.put(STUDIO_REPORT,json.dumps(studio_record,sort_keys=True).encode())
        crate_record=record('crates',{crate:file_sha(self.root/crate)})
        report={'binding':crate_record,'sha256':{'tria':crate_record['outputs'][crate]},
                'archive_includes':'passed','extracted_consumer':'passed',
                'archive_gates':dict.fromkeys(CRATE_CONTRACT['validation'][2:],'passed'),
                'shared_includes':{} if shared is None else shared}
        self.put(CRATE_REPORT,json.dumps(report,sort_keys=True).encode())

    def ready(self):
        self.git_setup()
        names={name for name,_ in project(self.root)}
        self.synthetic_studio()
        self.synthetic_crate()
        self.synthetic_bindings(names)
        return names

    def test_input_inventory_tracks_compile_includes_but_not_evidence_churn(self):
        self.git_setup()
        names={name for name,_ in project(self.root)}
        snapshots={kind:input_snapshot(self.root,names,kind) for kind in ('studio','crates')}
        self.assertIn('crates/tria/src/lib.rs',snapshots['studio']['files'])
        self.assertIn('crates/tria/fixtures/model.bin',snapshots['studio']['files'])
        self.assertIn('apps/studio/Cargo.lock',snapshots['studio']['files'])
        self.assertIn('docs/scene.schema.json',snapshots['crates']['files'])
        self.put('docs/evidence/new-check.json',b'{}')
        subprocess.run(['git','-C',str(self.root),'add','docs/evidence/new-check.json'],check=True)
        names={name for name,_ in project(self.root)}
        for kind,snapshot in snapshots.items():
            self.assertEqual(input_snapshot(self.root,names,kind),snapshot)

    def test_nonliteral_include_needs_explicit_input_policy(self):
        self.git_setup()
        names={name for name,_ in project(self.root)}
        source=self.root/'apps/studio/src/lib.rs'
        source.write_text('include_str!(concat!("not-a-literal"));')
        with self.assertRaisesRegex(ValueError,'nonliteral include'):
            input_snapshot(self.root,names,'studio')

    def test_old_source_and_studio_same_version_artifacts_rejected(self):
        names=self.ready()
        self.assertEqual(len(list(artifacts(self.root,names))),4)
        source=self.root/'crates/tria/src/lib.rs'
        old=source.read_bytes()
        source.write_bytes(old+b'\n// updated Rust source')
        with self.assertRaisesRegex(ValueError,'build inputs changed'):
            list(artifacts(self.root,names))
        source.write_bytes(old)
        template=self.root/'apps/studio/index.html'
        old=template.read_bytes()
        template.write_bytes(old+b'<!-- updated Studio template -->')
        with self.assertRaisesRegex(ValueError,'studio build inputs changed'):
            list(artifacts(self.root,names))
        template.write_bytes(old)
        # The crate-only input set includes tracked example and guide bytes.
        guide=self.root/'AGENTS.md'
        guide.write_bytes(guide.read_bytes()+b' updated')
        with self.assertRaisesRegex(ValueError,'crates build inputs changed'):
            list(artifacts(self.root,names))

    def test_schema_bytes_are_bound_and_archive_cli_gate_required(self):
        names=self.ready()
        schema=self.root/'docs/scene.schema.json'
        before=schema.read_bytes()
        schema.write_bytes(before+b'\n')
        with self.assertRaisesRegex(ValueError,'crates build inputs changed.*docs/scene.schema.json'):
            list(artifacts(self.root,names))
        schema.write_bytes(before)
        report=self.root/CRATE_REPORT
        record=json.loads(report.read_bytes())
        self.assertEqual(record['archive_gates']['tria-cli-tests'],'passed')
        del record['archive_gates']['tria-cli-tests']
        report.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError,'crate archive validation report is missing completed gates'):
            list(artifacts(self.root,names))

    def test_altered_genuine_container_and_unverified_reuse_rejected(self):
        names=self.ready()
        studio=self.root/'dist/Tria-Studio.html'
        original=studio.read_bytes()
        studio.write_bytes(original+b'<!-- changed artifact bytes -->')
        with self.assertRaisesRegex(ValueError,'studio artifact checksum'):
            list(artifacts(self.root,names))
        studio.write_bytes(original)
        crate=self.root/'dist/crates/tria-1.0.0.crate'
        old_crate=crate.read_bytes()
        self.synthetic_crate(lib=b'pub fn changed() {}')
        with self.assertRaisesRegex(ValueError, 'crates artifact checksum'):
            list(artifacts(self.root,names))
        crate.write_bytes(old_crate)
        self.synthetic_bindings(names,mode='reused_wasm_unverified')
        with self.assertRaisesRegex(ValueError,'studio release requires a fresh build'):
            list(artifacts(self.root,names))

    def test_exact_repack_with_embedded_bindings(self):
        names=self.ready()
        original=self.root/'original.zip'
        cmd=[sys.executable,str(self.root/'scripts/package.py'),str(original)]
        subprocess.run(cmd,cwd=self.root,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        extracted=self.root/'extracted'
        with zipfile.ZipFile(original) as archive:
            archive.extractall(extracted)
            self.assertIn('tria-rs/'+STUDIO_REPORT,archive.namelist())
            self.assertIn('tria-rs/'+CRATE_REPORT,archive.namelist())
        tree=extracted/'tria-rs'
        repack=self.root/'repacked.zip'
        subprocess.run([sys.executable,str(tree/'scripts/package.py'),str(repack)],cwd=tree,
                       check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        self.assertEqual(file_sha(original),file_sha(repack))

    def test_missing_extra_invalid_and_mismatched_artifacts(self):
        self.git_setup()
        names = {name for name, _ in project(self.root)}
        expected = expected_crates(self.root, names)
        self.assertEqual(list(expected), ['dist/crates/tria-1.0.0.crate'])
        with self.assertRaisesRegex(ValueError, 'Generated crate inventory mismatch'):
            list(artifacts(self.root, names))
        path = self.synthetic_crate()
        with self.assertRaisesRegex(ValueError, 'Missing or non-regular'):
            list(artifacts(self.root, names))
        self.synthetic_studio()
        with self.assertRaisesRegex(ValueError, 'Missing or non-regular'):
            list(artifacts(self.root, names))
        self.synthetic_bindings(names)
        self.assertEqual(len(list(artifacts(self.root, names))), 4)
        extra = self.put('dist/crates/tria-stale-0.0.0.crate', b'not actually a crate')
        with self.assertRaisesRegex(ValueError, 'Generated crate inventory mismatch'):
            list(artifacts(self.root, names))
        extra.unlink()
        path.write_bytes(b'not gzipped')
        with self.assertRaisesRegex(ValueError, 'Invalid .crate archive'):
            list(artifacts(self.root, names))
        self.synthetic_crate(version='0.1.0')
        with self.assertRaisesRegex(ValueError, 'Mismatched crate manifest'):
            list(artifacts(self.root, names))
        # Even a correctly named, parseable same-version archive must contain all
        # tracked crate source, example and test paths.
        self.synthetic_crate()
        self.put('crates/tria/tests/new_test.rs', b'#[test] fn fresh() {}')
        subprocess.run(['git','-C',str(self.root),'add','crates/tria/tests/new_test.rs'],check=True)
        updated = {name for name,_ in project(self.root)}
        with self.assertRaisesRegex(ValueError, 'Missing tracked crate members'):
            list(artifacts(self.root, updated))
        self.synthetic_crate(member='../Cargo.toml')
        with self.assertRaisesRegex(ValueError, 'Unsafe path'):
            list(artifacts(self.root, names))

    def ready_shared(self):
        # Two real literal occurrences in the same file need two receipt rows,
        # but only one shared destination with exact canonical bytes.
        source=b'pub const A: &str = include_str!("../../../AGENTS.md");\n' \
               b'pub const B: &str = include_str!("../../../AGENTS.md");\n'
        self.put('crates/tria/src/lib.rs', source)
        self.git_setup()
        names = {name for name, _ in project(self.root)}
        self.synthetic_studio()
        lib=source.replace(b'../../../AGENTS.md', b'../AGENTS.md')
        canonical=(self.root/'AGENTS.md').read_bytes()
        row={'file':'src/lib.rs','source':'AGENTS.md','local':'AGENTS.md'}
        self.synthetic_crate(extras={'AGENTS.md':canonical},lib=lib)
        self.synthetic_bindings(names,shared={'tria':[row,row]})
        self.assertEqual(len(list(artifacts(self.root, names))), 4)
        return names, lib, canonical, row

    def test_only_declared_shared_includes_are_accepted(self):
        names, lib, canonical, row = self.ready_shared()
        # A globally approved fixture not referenced by this crate is not
        # allowed as an extra member, nor is an unknown fixture.
        for extra in ('fixtures/gallery.glb', 'fixtures/unapproved.glb'):
            with self.subTest(extra=extra):
                self.synthetic_crate(extras={'AGENTS.md':canonical, extra:b'shared fixture'},lib=lib)
                self.synthetic_bindings(names,shared={'tria':[row,row]})
                with self.assertRaisesRegex(ValueError, 'Unexpected crate members.*'+extra):
                    list(artifacts(self.root, names))

    def test_shared_include_members_and_canonical_bytes_required(self):
        names, lib, canonical, row = self.ready_shared()
        self.synthetic_crate(lib=lib)
        self.synthetic_bindings(names,shared={'tria':[row,row]})
        with self.assertRaisesRegex(ValueError, 'Missing shared include members.*AGENTS.md'):
            list(artifacts(self.root, names))
        self.synthetic_crate(extras={'AGENTS.md':canonical+b' altered'},lib=lib)
        self.synthetic_bindings(names,shared={'tria':[row,row]})
        with self.assertRaisesRegex(ValueError, 'Shared include canonical bytes differ.*AGENTS.md'):
            list(artifacts(self.root, names))

    def test_shared_include_occurrence_receipt_is_exact_multiset(self):
        names, lib, canonical, row = self.ready_shared()
        report=self.root/CRATE_REPORT
        record=json.loads(report.read_bytes())
        before=report.read_bytes()
        cases=[
            ({'tria':[row]}, 'Shared include receipt mismatch.*AGENTS.md'),
            ({'tria':[row,row,row]}, 'Shared include receipt mismatch.*AGENTS.md'),
            ({'tria':[row,{**row,'local':'fixtures/gallery.glb'}]}, 'Shared include receipt mismatch.*AGENTS.md'),
            ({'tria':[row,row], 'tria-other':[row]}, 'Shared include receipt mismatch.*tria-other'),
            ({'tria':[]}, 'Malformed shared include receipt'),
            ({'tria':[{'file':'src/lib.rs'}]}, 'Malformed shared include receipt row'),
            (None, 'Missing shared include receipt mapping'),
        ]
        for value, message in cases:
            with self.subTest(value=value):
                report.write_text(json.dumps({**record,'shared_includes':value}))
                with self.assertRaisesRegex(ValueError, message):
                    list(artifacts(self.root, names))
        # Report-only mutations are rejected even when nested output digests
        # and completed gates remain untouched. Original remains accepted.
        report.write_bytes(before)
        self.assertEqual(len(list(artifacts(self.root,names))),4)

    def test_report_rebound_ordinary_member_bytes_must_match_source(self):
        names = self.ready()
        self.assertEqual(len(list(artifacts(self.root, names))), 4)
        cases = [
            ({}, b'pub fn changed() {}', 'src/lib.rs'),
            ({'fixtures/model.bin': b'changed model'}, b'pub fn example() {}', 'fixtures/model.bin'),
        ]
        for extras, lib, member in cases:
            with self.subTest(member=member):
                self.synthetic_crate(extras=extras, lib=lib)
                # A same-version, structurally valid archive with a new
                # output digest is not evidence of byte-consistent source.
                self.synthetic_bindings(names)
                with self.assertRaisesRegex(ValueError, 'Tracked crate member bytes differ.*'+member):
                    list(artifacts(self.root, names))
        self.synthetic_crate()
        self.synthetic_bindings(names)
        self.assertEqual(len(list(artifacts(self.root, names))), 4)

    def test_report_rebound_relocated_consumer_only_exact_rewrites_allowed(self):
        names, lib, canonical, row = self.ready_shared()
        cases = [lib.replace(b'../AGENTS.md', b'../../AGENTS.md', 1),
                 lib + b'// extra non-relocation content\n']
        for changed in cases:
            with self.subTest(changed=changed):
                self.synthetic_crate(extras={'AGENTS.md': canonical}, lib=changed)
                self.synthetic_bindings(names, shared={'tria': [row, row]})
                with self.assertRaisesRegex(ValueError, 'Tracked crate member bytes differ.*src/lib.rs'):
                    list(artifacts(self.root, names))
        self.synthetic_crate(extras={'AGENTS.md': canonical}, lib=lib)
        self.synthetic_bindings(names, shared={'tria': [row, row]})
        self.assertEqual(len(list(artifacts(self.root, names))), 4)

    def test_tracked_readme_is_ordinary_but_generated_files_remain_supported(self):
        readme = b'Exact tracked crate README\n'
        self.put('crates/tria/README.md', readme)
        self.git_setup()
        names = {name for name, _ in project(self.root)}
        self.synthetic_studio()
        self.synthetic_crate(extras={'README.md': readme})
        self.synthetic_bindings(names)
        self.assertEqual(len(list(artifacts(self.root, names))), 4)
        self.synthetic_crate(extras={'README.md': readme + b'changed'})
        self.synthetic_bindings(names)
        with self.assertRaisesRegex(ValueError, 'Tracked crate member bytes differ.*README.md'):
            list(artifacts(self.root, names))

    def check_generated_member_drift(self, member, changed):
        names = self.ready()
        self.assertEqual(len(list(artifacts(self.root, names))), 4)
        crate = self.root/'dist/crates/tria-1.0.0.crate'
        report = self.root/CRATE_REPORT
        original_crate, original_report = crate.read_bytes(), report.read_bytes()
        self.synthetic_crate(extras={member: changed})
        # A stale output hash remains a distinct, earlier diagnostic.
        with self.assertRaisesRegex(ValueError, 'crates artifact checksum'):
            list(artifacts(self.root, names))
        self.synthetic_bindings(names)
        with self.assertRaises(ValueError) as caught:
            list(artifacts(self.root, names))
        self.assertEqual(str(caught.exception),
                         'Generated crate member bytes differ in tria-1.0.0.crate: ' + member)
        crate.write_bytes(original_crate)
        report.write_bytes(original_report)
        self.assertEqual(len(list(artifacts(self.root, names))), 4)

    def test_report_rebound_generated_mit_license_must_match_root(self):
        self.check_generated_member_drift('LICENSE-MIT', b'changed MIT license')

    def test_report_rebound_generated_apache_license_must_match_root(self):
        self.check_generated_member_drift('LICENSE-APACHE', b'changed Apache license')

    def test_report_rebound_generated_readme_must_match_canonical_text(self):
        self.check_generated_member_drift('README.md',
            b'# tria\n\nfixture crate.\n\nPart of Tria.rs 1.0.0. '
            b'See the distribution for the API Guide, tests and implementation limits.\n')

    def test_report_rebound_staged_original_manifest_must_match_source(self):
        self.check_generated_member_drift('Cargo.toml.orig',
            b'[package]\nname="tria"\nversion.workspace=true\ndescription="fixture Crate"')

    def test_report_rebound_path_module_only_exact_rewrite_allowed(self):
        canonical_path = 'crates/tria-render/tests/support/r28_point_shadow_seam.rs'
        canonical = b'pub fn reference() {}\n'
        self.put(canonical_path, canonical)
        source = b'#[path = "../../tria-render/tests/support/r28_point_shadow_seam.rs"]\nmod seam;\n'
        self.put('crates/tria/src/lib.rs', source)
        self.git_setup()
        names = {name for name, _ in project(self.root)}
        self.synthetic_studio()
        local = 'tests/support/r28_point_shadow_seam.rs'
        rewritten = source.replace(b'../../tria-render/tests/support/', b'../tests/support/')
        row = {'file': 'src/lib.rs', 'source': canonical_path, 'local': local}
        self.synthetic_crate(extras={local: canonical}, lib=rewritten)
        self.synthetic_bindings(names, shared={'tria': [row]})
        self.assertEqual(len(list(artifacts(self.root, names))), 4)
        self.synthetic_crate(extras={local: canonical}, lib=source)
        self.synthetic_bindings(names, shared={'tria': [row]})
        with self.assertRaisesRegex(ValueError, 'Tracked crate member bytes differ.*src/lib.rs'):
            list(artifacts(self.root, names))

    def test_html_placeholder_and_wrong_payload_rejected(self):
        self.git_setup()
        names = {name for name, _ in project(self.root)}
        self.synthetic_crate()
        self.put('dist/Tria-Studio.html', b'<!doctype html>__WASM__')
        with self.assertRaisesRegex(ValueError, 'Unexpanded Studio template'):
            list(artifacts(self.root, names))
        bad = base64.b64encode(gzip.compress(b'not WASM'))
        self.put('dist/Tria-Studio.html', b"<!doctype html>const wasmGz = Uint8Array.from(atob('"
                 + bad + b"'), c=>c.charCodeAt(0));")
        with self.assertRaisesRegex(ValueError, 'Invalid Studio WASM module'):
            list(artifacts(self.root, names))


if __name__ == '__main__':
    unittest.main()
