#!/usr/bin/env python3
"""Package the exact tracked source inventory and validated build artifacts; optional Cargo vendor."""
from pathlib import Path, PurePosixPath
import argparse
import base64
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
import tomllib
from verify_bundle import CONFIG as CONFIG_NAME, MANIFEST, META, parse_manifest, safe, validate_inventory, verify_archive
from artifact_inputs import STUDIO_REPORT, CRATE_REPORT, verify_binding, CRATE_CONTRACT, WEB_REBUILD_FILES

ROOT = Path(__file__).resolve().parents[1]
CONFIG = b'[source.crates-io]\nreplace-with = "vendored-sources"\n\n[source.vendored-sources]\ndirectory = "vendor"\n'
STUDIO = 'dist/Tria-Studio.html'
CRATES = 'dist/crates/'
# Single inventory shared with archive staging, so a newly approved fixture
# cannot be packaged and then rejected by the distribution validator.
SHARED = {"AGENTS.md": "AGENTS.md",
          "docs/scene.schema.json": "fixtures/scene.schema.json",
          "crates/tria-assets/fixtures/ribbon.glb": "fixtures/ribbon.glb",
          "crates/tria-assets/fixtures/gallery.glb": "fixtures/gallery.glb",
          "crates/tria-assets/fixtures/blender_shape_keys.glb": "fixtures/blender_shape_keys.glb",
          "crates/tria-assets/fixtures/draco_mixed_uv_color.glb": "fixtures/draco_mixed_uv_color.glb",
          "crates/tria-assets/fixtures/r13_basis_mixed.glb": "fixtures/r13_basis_mixed.glb",
          "crates/tria-render/tests/support/r28_point_shadow_seam.rs": "tests/support/r28_point_shadow_seam.rs",
          "crates/tria-render/tests/support/r29_raw_mask.rs": "tests/support/r29_raw_mask.rs"}
LOCKS = ('Cargo.lock', 'apps/studio/Cargo.lock', 'apps/showcase-game/Cargo.lock',
         'crates/tria-wgpu/Cargo.lock', 'crates/tria-wasm/Cargo.lock')


def regular(root, name):
    """Reject symlink ancestors too; do not read a local file outside the project tree."""
    path = root / safe(name)
    if not path.is_file() or path.is_symlink() or path.resolve() != path:
        raise ValueError('Missing or non-regular project file: ' + name)
    return path


def tracked(root):
    command = ['git', 'ls-files', '--stage', '-z']
    records = subprocess.check_output(command, cwd=root).decode('utf8').split('\0')
    names = set()
    for record in filter(None, records):
        entry, name = record.split('\t', 1)
        mode, _, stage = entry.split()
        safe(name)
        if mode not in ('100644', '100755') or stage != '0' or name in names:
            raise ValueError('Unsupported tracked index entry: ' + name)
        names.add(name)
    validate_inventory(names)
    return names


def is_generated(name):
    return name in (STUDIO, STUDIO_REPORT, CRATE_REPORT) or name.startswith(CRATES) or name.startswith('vendor/') or name == CONFIG_NAME


def archive_sources(root):
    """Verify the manifest's source subset before allowing repacking without Git.

    Original generated files can be rebuilt; their new bytes are checked as artifacts.
    Unlisted local files and build output never become source files.
    """
    listed = parse_manifest(regular(root, MANIFEST).read_bytes())
    meta = regular(root, META).read_bytes()
    if listed.get(META) != hashlib.sha256(meta).hexdigest():
        raise ValueError('Archived bundle metadata checksum does not match')
    counters = json.loads(meta)
    if not isinstance(counters, dict) or 'project_files' not in counters:
        raise ValueError('Invalid archived bundle metadata')
    names = {n for n in listed if n != META and not is_generated(n)}
    unknown = {n for n in names if n.startswith('dist/')}
    if unknown:
        raise ValueError('Unexpected distribution path: ' + next(iter(sorted(unknown))))
    for name in sorted(names):
        if hashlib.sha256(regular(root, name).read_bytes()).hexdigest() != listed[name]:
            raise ValueError('Archived source changed: ' + name)
    return names


def project(root=ROOT, *, rebuilding_web=False):
    """Exact tracked source inventory; only a fresh Web builder may lack known outputs.

    The exception applies to a Git checkout, never a verified extracted archive,
    and only to missing files the fresh Web builder will recreate. All existing
    paths must be regular, and normal packaging/verification is strict.
    """
    root = root.resolve()
    marker = root / '.git'
    if marker.is_symlink():
        raise ValueError('Symlinked Git marker')
    if marker.exists():
        names = tracked(root)
        reserved = {n for n in names if is_generated(n) or n.startswith('dist/')}
        if reserved:
            raise ValueError('Tracked distribution path conflicts with generated inventory: ' + next(iter(sorted(reserved))))
        names -= {META, MANIFEST}
    else:
        names = archive_sources(root)
    if not {'Cargo.toml', 'Cargo.lock', 'README.md', 'AGENTS.md'} <= names:
        raise ValueError('Source inventory is incomplete')
    for name in sorted(names):
        path=root/name
        if (rebuilding_web and marker.exists() and name in WEB_REBUILD_FILES
                and not path.exists() and not path.is_symlink() and path.resolve()==path):
            yield name,path
        else:
            yield name,regular(root,name)


def expected_crates(root, source_names):
    workspace = tomllib.loads(regular(root, 'Cargo.toml').read_text(encoding='utf8'))['workspace']['package']
    result = {}
    for name in sorted(source_names):
        p = PurePosixPath(name)
        if len(p.parts) != 3 or p.parts[0] != 'crates' or p.name != 'Cargo.toml':
            continue
        pkg = tomllib.loads(regular(root, name).read_text(encoding='utf8'))['package']
        version = pkg['version']
        if isinstance(version, dict) and version.get('workspace') is True:
            version = workspace['version']
        stem = safe(pkg['name'] + '-' + version)
        key = CRATES + stem + '.crate'
        if key in result:
            raise ValueError('Duplicate local crate: ' + key)
        prefix = p.parent.as_posix() + '/'
        members = {n.removeprefix(prefix) for n in source_names if n.startswith(prefix)}
        # cargo package --exclude-lockfile normalizes Cargo.toml and omits crate
        # lockfiles; the source ZIP itself retains all five lockfiles.
        members.discard('Cargo.lock')
        members.update({'Cargo.toml.orig', 'LICENSE-MIT', 'LICENSE-APACHE', 'README.md'})
        result[key] = (stem, pkg['name'], version, members)
    if not result:
        raise ValueError('No Cargo packages in the source inventory')
    return result


def validate_studio(path):
    """Check built HTML rather than accepting a placeholder with an .html extension."""
    data = path.read_bytes()
    if len(data) > 8 * 1024 * 1024 or not data.lstrip().lower().startswith(b'<!doctype html'):
        raise ValueError('Invalid Studio HTML artifact')
    if any(tag in data for tag in (b'/*GLUE*/', b'/*NODE_EDITOR*/', b'__WASM__')):
        raise ValueError('Unexpanded Studio template')
    match = re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)", data)
    if not match:
        raise ValueError('Missing Studio WASM payload')
    try:
        # Read the complete embedded stream within a bounded decompression budget.
        import io
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(match[1], validate=True))) as stream:
            wasm = stream.read(64 * 1024 * 1024 + 1)
    except (OSError, ValueError, EOFError) as exc:
        raise ValueError('Invalid embedded Studio WASM') from exc
    if len(wasm) > 64 * 1024 * 1024 or not wasm.startswith(b'\0asm\x01\0\0\0'):
        raise ValueError('Invalid Studio WASM module')
    return hashlib.sha256(wasm).hexdigest()


def validate_crate(path, expected):
    """Check actual gzip tar content and its normalized cargo manifest identity."""
    stem, name, version, required = expected
    names = set()
    try:
        with tarfile.open(path, 'r:gz') as archive:
            for entry in archive:
                p = safe(entry.name)
                if not p.startswith(stem + '/') or not entry.isfile() or p in names:
                    raise ValueError('Invalid crate member: ' + p)
                names.add(p)
            validate_inventory(names)
            manifest = stem + '/Cargo.toml'
            if manifest not in names:
                raise ValueError('Missing Cargo.toml in ' + path.name)
            pkg = tomllib.loads(archive.extractfile(manifest).read().decode('utf8'))['package']
            if pkg['name'] != name or pkg['version'] != version:
                raise ValueError('Mismatched crate manifest: ' + path.name)
            present = {p.removeprefix(stem + '/') for p in names}
            missing = required - present
            if missing:
                raise ValueError('Missing tracked crate members in ' + path.name + ': ' + ', '.join(sorted(missing)[:8]))
            # R6 archives additionally carry deterministic copies of their external
            # guide/fixtures. No unrelated generated file is part of a local crate.
            extra = present - required - set(SHARED.values())
            if extra:
                raise ValueError('Unexpected crate members in ' + path.name + ': ' + ', '.join(sorted(extra)[:8]))
    except (tarfile.TarError, OSError, KeyError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise ValueError('Invalid .crate archive: ' + path.name) from exc


def artifacts(root, source_names):
    root = root.resolve()
    expected = expected_crates(root, source_names)
    directory = root / 'dist/crates'
    actual = {p.relative_to(root).as_posix() for p in directory.iterdir()} if directory.is_dir() else set()
    if actual != set(expected):
        difference = sorted(actual ^ set(expected))
        raise ValueError('Generated crate inventory mismatch: ' + ', '.join(difference[:8]))
    studio = regular(root, STUDIO)
    embedded_wasm_sha = validate_studio(studio)
    crates = {}
    for name, identity in sorted(expected.items()):
        path = regular(root, name)
        validate_crate(path, identity)
        crates[name] = path
    studio_report = regular(root, STUDIO_REPORT)
    studio_binding = json.loads(studio_report.read_text(encoding='utf8'))
    verify_binding(root, source_names, 'studio', studio_binding, {STUDIO: studio})
    if studio_binding.get('embedded_wasm_sha256') != embedded_wasm_sha:
        raise ValueError('Studio embedded WASM checksum differs from build binding')
    crate_report = regular(root, CRATE_REPORT)
    report = json.loads(crate_report.read_text(encoding='utf8'))
    gates = {k: 'passed' for k in CRATE_CONTRACT['validation'][2:]}
    if (not isinstance(report,dict) or report.get('archive_includes') != 'passed' or report.get('extracted_consumer') != 'passed'
            or report.get('archive_gates') != gates):
        raise ValueError('Local crate archive validation report is missing completed gates')
    verify_binding(root, source_names, 'crates', report.get('binding'), crates)
    declared = {identity[1]: report['binding']['outputs'][name] for name, identity in expected.items()}
    if report.get('sha256') != declared:
        raise ValueError('Crate validation hashes differ from build binding')
    yield STUDIO, studio
    yield STUDIO_REPORT, studio_report
    yield CRATE_REPORT, crate_report
    yield from sorted(crates.items())


def external(vendor):
    targets = set()
    for name in LOCKS:
        for pkg in tomllib.loads((ROOT / name).read_text())['package']:
            if 'source' in pkg:
                targets.add((pkg['name'] + '-' + pkg['version'], pkg['checksum']))
    for name, checksum in sorted(targets):
        base = vendor / name
        checks = json.loads((base / '.cargo-checksum.json').read_text())
        if checks['package'] != checksum:
            raise ValueError(name)
        for item in sorted([*checks['files'], '.cargo-checksum.json']):
            p = base / item
            if not p.resolve().is_relative_to(base.resolve()):
                raise ValueError(item)
            if item != '.cargo-checksum.json' and hashlib.sha256(p.read_bytes()).hexdigest() != checks['files'][item]:
                raise ValueError(item)
            yield 'vendor/' + name + '/' + item, p


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--vendor', type=Path)
    opts = parser.parse_args()
    # Validate source and all generated files before touching the output archive.
    sources = list(project())
    names = {name for name, _ in sources}
    if any(name.startswith('packages/tria-web/') for name in names):
        from web_sources import verify_current
        verify_current(ROOT, names, require_tracked=True)
    files = sources + list(artifacts(ROOT, names))
    validate_inventory([META, MANIFEST, *(name for name, _ in files)])
    output = opts.out.resolve()
    if opts.out.is_symlink() or output in {p for _, p in files} or output in (ROOT / META, ROOT / MANIFEST):
        raise ValueError('Archive output overlaps a release input')
    opts.out.parent.mkdir(exist_ok=True, parents=True)
    result = dict(project_files=0, project_bytes=0, rust_files=0, rust_lines=0, rust_bytes=0,
                  vendor_files=0, vendor_bytes=0)
    sums = {}
    # A validation error must not replace an existing release with a partial ZIP.
    with tempfile.NamedTemporaryFile(dir=output.parent, prefix='.tria-bundle-', suffix='.tmp', delete=False) as temp:
        temporary = Path(temp.name)
    try:
        with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            def add(name, data, exe=False):
                safe(name)
                if name in sums:
                    raise ValueError('Duplicate entry: ' + name)
                sums[name] = hashlib.sha256(data).hexdigest()
                info = zipfile.ZipInfo('tria-rs/' + name, date_time=(2026, 12, 15, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (0o100755 if exe else 0o100644) << 16
                z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
            for name, p in files:
                data = p.read_bytes()
                add(name, data, name.endswith(('.sh', '.py')))
                result['project_files'] += 1
                result['project_bytes'] += len(data)
                if name.endswith('.rs'):
                    result['rust_files'] += 1
                    result['rust_lines'] += len(data.splitlines())
                    result['rust_bytes'] += len(data)
            if opts.vendor:
                add(CONFIG_NAME, CONFIG)
                for name, p in external(opts.vendor):
                    data = p.read_bytes()
                    add(name, data, os.access(p, os.X_OK))
                    result['vendor_files'] += 1
                    result['vendor_bytes'] += len(data)
            add(META, (json.dumps(result, indent=2) + '\n').encode())
            add(MANIFEST, ''.join(f'{v}  {k}\n' for k, v in sorted(sums.items())).encode())
        with zipfile.ZipFile(temporary) as z:
            if z.testzip() is not None:
                raise ValueError('CRC failure')
            result['archive_entries'] = len(z.namelist())
        verify_archive(temporary)
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    result['zip_bytes'] = opts.out.stat().st_size
    with opts.out.open('rb') as f:
        result['sha256'] = hashlib.file_digest(f, 'sha256').hexdigest()
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as err:
        sys.exit(str(err))
