#!/usr/bin/env python3
"""Package the exact tracked source inventory and validated build artifacts; optional Cargo vendor."""
from pathlib import Path, PurePosixPath
from collections import Counter, defaultdict
import argparse
import base64
import gzip
import hashlib
import json
import os
import posixpath
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
import tomllib
from verify_bundle import CONFIG as CONFIG_NAME, MANIFEST, META, parse_manifest, safe, validate_inventory, verify_archive
from artifact_inputs import (STUDIO_REPORT, CRATE_REPORT, verify_binding, CRATE_CONTRACT, WEB_REBUILD_FILES,
                             INCLUDE_ANY, INCLUDE_LITERAL, PATH_ATTR, tracked_path)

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
          "crates/tria-assets/fixtures/r61-obj-points/colored.obj": "fixtures/r61-obj-points/colored.obj",
          "crates/tria-assets/fixtures/r61-obj-points/MeshPrimitiveModes.gltf": "fixtures/r61-obj-points/MeshPrimitiveModes.gltf",
          "crates/tria-assets/fixtures/r61-obj-points/buffer.bin": "fixtures/r61-obj-points/buffer.bin",
          "crates/tria-render/tests/support/r28_point_shadow_seam.rs": "tests/support/r28_point_shadow_seam.rs",
          "crates/tria-render/tests/support/r29_raw_mask.rs": "tests/support/r29_raw_mask.rs",
          "crates/tria-render/tests/r64_ssao_absent_depth_support/mod.rs": "tests/r64_ssao_absent_depth_support/mod.rs",
          "crates/tria/tests/support/r99_static_branch_glb.rs": "tests/support/r99_static_branch_glb.rs"}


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


def expected_shared_relocations(root, source_names):
    """Derive the exact occurrence multiset and per-crate canonical destinations.

    As with archive staging, repeated literal references remain separate receipt
    occurrences. The allowlist alone does not grant an unrelated crate a copy.
    """
    occurrences = Counter()
    copies = defaultdict(dict)
    rewritten = defaultdict(dict)
    for name in sorted(source_names):
        p = PurePosixPath(name)
        if len(p.parts) < 3 or p.parts[0] != 'crates' or p.suffix != '.rs':
            continue
        crate = p.parts[1]
        crate_root = root / 'crates' / crate
        source = regular(root, name)
        local_file = source.relative_to(crate_root).as_posix()
        text = source.read_text(encoding='utf8')
        literals = list(INCLUDE_LITERAL.finditer(text))
        if len(literals) != len(list(INCLUDE_ANY.finditer(text))):
            raise ValueError('Unsupported nonliteral shared include: ' + name)
        references = [(m, False) for m in literals]
        references.extend((m, True) for m in PATH_ATTR.finditer(text))
        edits = []
        for match, module in references:
            target_name = tracked_path(root, source_names, source.parent / match[1])
            canonical = regular(root, target_name)
            if canonical.is_relative_to(crate_root):
                continue
            if target_name not in SHARED:
                raise ValueError('Undeclared shared include: ' + target_name + ' (used by ' + name + ')')
            local = SHARED[target_name]
            if module and not (PurePosixPath(target_name).suffix == PurePosixPath(local).suffix == '.rs'):
                raise ValueError('External shared include #[path] must map a Rust module: ' + target_name)
            prior = copies[crate].get(local)
            if prior is not None and prior != canonical:
                raise ValueError('Conflicting shared include destination: ' + crate + '/' + local)
            local_name = (PurePosixPath('crates') / crate / local).as_posix()
            if local_name in source_names and regular(root, local_name).read_bytes() != canonical.read_bytes():
                raise ValueError('Conflicting shared include destination: ' + local_name)
            copies[crate][local] = canonical
            occurrences[(crate, local_file, target_name, local)] += 1
            start, end = match.span(1)
            relative = posixpath.relpath(local, posixpath.dirname(local_file) or '.')
            edits.append((start, end, relative))
        if edits:
            # The staging builder only rewrites the approved literal target
            # spans. All other Rust text must remain exactly the source text.
            result = text
            previous_start = len(text)
            for start, end, relative in sorted(edits, reverse=True):
                if end > previous_start:
                    raise ValueError('Overlapping shared include source rewrites: ' + name)
                result = result[:start] + relative + result[end:]
                previous_start = start
            rewritten[crate][local_file] = result.encode('utf8')
    validate_inventory(source_names | {f'crates/{crate}/{local}' for crate, entries in copies.items() for local in entries})
    return occurrences, copies, rewritten


def expected_tracked_crate_members(root, source_names, expected, rewritten):
    """Exact ordinary source bytes, with only the sanctioned literal relocations.

    Cargo's normalized/original manifest and absent lockfile are generated
    differently; staging copies the root licenses and generates a README only
    when no crate README is tracked. These are not ordinary tracked members.
    A tracked README, all ordinary binary files, and every Rust byte outside
    the approved literal rewrites retain their exact bytes.
    """
    workspace = tomllib.loads(regular(root, 'Cargo.toml').read_text(encoding='utf8'))['workspace']['package']
    result = {}
    generated = {'Cargo.toml', 'Cargo.toml.orig', 'Cargo.lock', 'LICENSE-MIT', 'LICENSE-APACHE'}
    for name in sorted(source_names):
        p = PurePosixPath(name)
        if len(p.parts) != 3 or p.parts[0] != 'crates' or p.name != 'Cargo.toml':
            continue
        pkg = tomllib.loads(regular(root, name).read_text(encoding='utf8'))['package']
        version = pkg['version']
        if isinstance(version, dict) and version.get('workspace') is True:
            version = workspace['version']
        archive = CRATES + safe(pkg['name'] + '-' + version) + '.crate'
        if archive not in expected or archive in result:
            raise ValueError('Unexpected tracked crate source inventory: ' + archive)
        crate = p.parts[1]
        prefix = p.parent.as_posix() + '/'
        ordinary = {}
        for member in sorted(source_names):
            if not member.startswith(prefix):
                continue
            local = member.removeprefix(prefix)
            if local in generated:
                continue
            source = regular(root, member)
            overrides = rewritten.get(crate, {})
            ordinary[local] = overrides[local] if local in overrides else source.read_bytes()
        if set(rewritten.get(crate, {})) - set(ordinary):
            raise ValueError('Untracked rewritten crate source: ' + archive)
        result[archive] = ordinary
    if set(result) != set(expected):
        raise ValueError('Tracked crate source inventory does not match generated archives')
    return result


def expected_generated_crate_members(root, source_names, expected):
    """Exact generated source-derived bytes, apart from Cargo's normalized manifest."""
    workspace = tomllib.loads(regular(root, 'Cargo.toml').read_text(encoding='utf8'))['workspace']['package']
    workspace_version = workspace['version']
    licenses = ('LICENSE-MIT', 'LICENSE-APACHE')
    if not set(licenses) <= source_names:
        raise ValueError('Missing tracked root crate license source')
    canonical_licenses = {n: regular(root, n).read_bytes() for n in licenses}
    result = {}
    for name in sorted(source_names):
        p = PurePosixPath(name)
        if len(p.parts) != 3 or p.parts[0] != 'crates' or p.name != 'Cargo.toml':
            continue
        source = regular(root, name).read_text(encoding='utf8')
        pkg = tomllib.loads(source)['package']
        version = pkg['version']
        if isinstance(version, dict) and version.get('workspace') is True:
            version = workspace_version
        archive = CRATES + safe(pkg['name'] + '-' + version) + '.crate'
        if archive not in expected or archive in result:
            raise ValueError('Unexpected generated crate source inventory: ' + archive)
        # Match crate_bundle.py's sanctioned staging transformation, not Cargo's
        # normalized Cargo.toml. All remaining original manifest bytes are exact.
        staged = re.sub(r'(?m)^(tria(?:-[a-z]+)?\s*=\s*\{\s*)path\s*=',
                        rf'\1version = "={workspace_version}", path =', source)
        members = {**canonical_licenses, 'Cargo.toml.orig': staged.encode('utf8')}
        readme = (p.parent / 'README.md').as_posix()
        if readme not in source_names:
            desc = pkg['description']
            crate = p.parent.name
            members['README.md'] = (f'# {crate}\n\n{desc}.\n\nPart of Tria.rs {workspace_version}. '
                                    'See the distribution for the API guide, tests and implementation limits.\n').encode('utf8')
        result[archive] = members
    if set(result) != set(expected):
        raise ValueError('Generated crate source inventory does not match generated archives')
    return result


def validate_shared_receipt(table, expected):
    """Require every actual literal relocation occurrence, including duplicates."""
    actual = Counter()
    if not isinstance(table, dict):
        raise ValueError('Missing shared include receipt mapping')
    for crate, rows in table.items():
        if not isinstance(crate, str) or not isinstance(rows, list) or not rows:
            raise ValueError('Malformed shared include receipt for crate: ' + str(crate))
        for row in rows:
            if (not isinstance(row, dict) or set(row) != {'file', 'source', 'local'}
                    or not all(isinstance(row[key], str) for key in ('file', 'source', 'local'))):
                raise ValueError('Malformed shared include receipt row in ' + crate)
            fields = (crate, row['file'], row['source'], row['local'])
            for field in fields:
                safe(field)
            actual[fields] += 1
    def describe(rows):
        return '; '.join(' / '.join(key) + f' (count {count})'
                         for key, count in sorted(rows.items()))
    missing, extra = expected - actual, actual - expected
    if missing or extra:
        raise ValueError('Shared include receipt mismatch: missing ' + describe(missing) +
                         '; unexpected ' + describe(extra))


def validate_crate(path, expected, shared, ordinary, generated):
    """Check inventory/canonical copies and report source-derived member byte drift."""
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
            missing_shared = set(shared) - present
            if missing_shared:
                raise ValueError('Missing shared include members in ' + path.name + ': ' + ', '.join(sorted(missing_shared)[:8]))
            extra = present - required - set(shared)
            if extra:
                raise ValueError('Unexpected crate members in ' + path.name + ': ' + ', '.join(sorted(extra)[:8]))
            for local, canonical in sorted(shared.items()):
                if archive.extractfile(stem + '/' + local).read() != canonical.read_bytes():
                    raise ValueError('Shared include canonical bytes differ in ' + path.name + ': ' + local)
            # Record drift here but report it after the existing binding and
            # relocation receipt gates; stale bindings keep their own errors.
            return ([local for local, data in sorted(ordinary.items())
                     if archive.extractfile(stem + '/' + local).read() != data],
                    [local for local, data in sorted(generated.items())
                     if archive.extractfile(stem + '/' + local).read() != data])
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
    shared_occurrences, shared_copies, rewritten = expected_shared_relocations(root, source_names)
    ordinary = expected_tracked_crate_members(root, source_names, expected, rewritten)
    generated = expected_generated_crate_members(root, source_names, expected)
    if set(shared_copies) - {identity[1] for identity in expected.values()}:
        raise ValueError('Shared include crate has no expected archive')
    studio = regular(root, STUDIO)
    embedded_wasm_sha = validate_studio(studio)
    crates = {}
    byte_drift = []
    generated_drift = []
    for name, identity in sorted(expected.items()):
        path = regular(root, name)
        mismatches, generated_mismatches = validate_crate(
            path, identity, shared_copies.get(identity[1], {}), ordinary[name], generated[name])
        byte_drift.extend((path.name, member) for member in mismatches)
        generated_drift.extend((path.name, member) for member in generated_mismatches)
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
    validate_shared_receipt(report.get('shared_includes'), shared_occurrences)
    if byte_drift:
        archive, member = byte_drift[0]
        raise ValueError('Tracked crate member bytes differ in ' + archive + ': ' + member)
    if generated_drift:
        archive, member = generated_drift[0]
        raise ValueError('Generated crate member bytes differ in ' + archive + ': ' + member)
    yield STUDIO, studio
    yield STUDIO_REPORT, studio_report
    yield CRATE_REPORT, crate_report
    yield from sorted(crates.items())


def external(vendor):
    # The package path must use the same complete vendor admission as the
    # standalone offline verifier, not merely the checksum-listed subset.
    from dependency_inventory import locked_inventory, verify_vendor
    inventory = locked_inventory(ROOT)
    verify_vendor(vendor, inventory)
    for name, row in sorted(inventory['packages'].items()):
        checksum = row['checksum']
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
    # Fully admit the optional vendor inventory before creating the temporary ZIP.
    vendor_files = list(external(opts.vendor)) if opts.vendor else []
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
                for name, p in vendor_files:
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
