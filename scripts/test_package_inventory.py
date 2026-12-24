"""Synthetic package controls; real Studio and .crate artifacts are checked by package.py in CI."""
import base64
import gzip
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from package import artifacts, expected_crates, project, SHARED
from verify_bundle import manifests


class DistributionInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.put('README.md', b'project')
        self.put('AGENTS.md', b'project guide')
        self.put('Cargo.lock', b'version=4')
        self.put('Cargo.toml', b'[workspace.package]\nversion="1.0.0"')
        self.put('crates/tria/Cargo.toml', b'[package]\nname="tria"\nversion.workspace=true')
        self.put('crates/tria/src/lib.rs', b'pub fn example() {}')
        self.put('additional-root-file.txt', b'tracked outside traditional source groups')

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

    def synthetic_crate(self, package='tria', version='1.0.0', member='Cargo.toml', extras=()):
        p = self.root / 'dist/crates/tria-1.0.0.crate'
        p.parent.mkdir(parents=True, exist_ok=True)
        manifest = f'[package]\nname="{package}"\nversion="{version}"'.encode()
        with tarfile.open(p, 'w:gz') as archive:
            entries = {member: manifest, 'Cargo.toml.orig':manifest, 'LICENSE-MIT':b' ',
                       'LICENSE-APACHE':b' ', 'README.md':b' ', 'src/lib.rs':b'pub fn example() {}'}
            entries.update({name:b"shared fixture" for name in extras})
            for name, data in entries.items():
                info = tarfile.TarInfo('tria-1.0.0/' + name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        return p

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
        self.assertEqual(len(list(artifacts(self.root, names))), 2)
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

    def test_only_declared_shared_includes_are_accepted(self):
        self.git_setup()
        names = {name for name, _ in project(self.root)}
        self.synthetic_studio()
        self.synthetic_crate(extras=SHARED.values())
        self.assertEqual(len(list(artifacts(self.root, names))), 2)
        self.synthetic_crate(extras=[*SHARED.values(), 'fixtures/unapproved.glb'])
        with self.assertRaisesRegex(ValueError, 'Unexpected crate members'):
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
