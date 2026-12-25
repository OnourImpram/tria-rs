#!/usr/bin/env python3
"""Inventory exact registry packages across all five lockfiles; audit cache or vendor bytes."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import sys
import tomllib
from verify_bundle import safe

ROOT=Path(__file__).resolve().parents[1]
WORKSPACES={
    'core':'Cargo.toml',
    'gpu':'crates/tria-wgpu/Cargo.toml',
    'wasm':'crates/tria-wasm/Cargo.toml',
    'studio':'apps/studio/Cargo.toml',
    'game':'apps/showcase-game/Cargo.toml',
}
REGISTRY='registry+https://github.com/rust-lang/crates.io-index'


def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def checked_sha(value):
    if not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{64}',value):
        raise ValueError('Invalid SHA-256 in dependency metadata')
    return value


def locked_inventory(root):
    """Canonical crates.io identity/checksum, with exact lockfile membership."""
    workspaces={}
    packages={}
    for label,manifest in WORKSPACES.items():
        lock=Path(manifest).with_name('Cargo.lock')
        file=root/lock
        rows=set()
        for package in tomllib.loads(file.read_text(encoding='utf8'))['package']:
            source=package.get('source')
            if source is None:
                continue
            # Cargo's versioned directory naming cannot disambiguate alternate
            # registries/git sources. Do not silently treat them as crates.io.
            if source!=REGISTRY:
                raise ValueError('Unsupported external source: '+source)
            name,version=package['name'],package['version']
            identity=safe(name+'-'+version)
            if '/' in identity:
                raise ValueError('Invalid registry package directory: '+identity)
            sha=checked_sha(package.get('checksum'))
            prior=packages.get(identity)
            if prior and (prior['checksum']!=sha or prior['name']!=name or prior['version']!=version):
                raise ValueError('Conflicting locked identity: '+identity)
            row=packages.setdefault(identity,dict(name=name,version=version,source=source,checksum=sha,workspaces=[]))
            if label not in row['workspaces']:
                row['workspaces'].append(label)
            rows.add(identity)
        workspaces[label]={'manifest':manifest,'lockfile':lock.as_posix(),'lock_sha256':file_sha(file),
                            'registry_packages':len(rows)}
    return {'schema':'tria-lockfile-inventory-v1','workspaces':workspaces,'registry_packages':len(packages),'packages':dict(sorted(packages.items()))}


def regular(path):
    if not path.is_file() or path.is_symlink() or path.resolve()!=path:
        raise ValueError('Missing or nonregular vendor file: '+str(path))
    return path


def verify_vendor(vendor,inventory):
    """Require exact locked vendor directories and every cargo-vendor file hash."""
    vendor=Path(os.path.abspath(vendor))
    if not vendor.is_dir() or vendor.is_symlink() or vendor.resolve()!=vendor:
        raise ValueError('Missing or nonregular vendor directory: '+str(vendor))
    expected=inventory['packages']
    actual={p.name for p in vendor.iterdir()}
    if actual!=set(expected):
        missing=sorted(set(expected)-actual)
        extra=sorted(actual-set(expected))
        raise ValueError(f'Vendor inventory mismatch: missing {len(missing)} ({", ".join(missing[:8])}); '
                         f'extra {len(extra)} ({", ".join(extra[:8])})')
    total_files=0
    total_bytes=0
    for identity,row in expected.items():
        directory=vendor/identity
        if not directory.is_dir() or directory.is_symlink() or directory.resolve()!=directory:
            raise ValueError('Nonregular vendor package: '+identity)
        meta=regular(directory/'.cargo-checksum.json')
        checksum=json.loads(meta.read_text(encoding='utf8'))
        if not isinstance(checksum,dict):
            raise ValueError('Invalid vendor checksum metadata: '+identity)
        if checked_sha(checksum.get('package'))!=row['checksum']:
            raise ValueError('Vendor package checksum mismatch: '+identity)
        if not isinstance(checksum.get('files'),dict):
            raise ValueError('Missing vendor file inventory: '+identity)
        listed={safe(name):checked_sha(value) for name,value in checksum['files'].items()}
        if '.cargo-checksum.json' in listed:
            raise ValueError('Self-referential vendor checksum: '+identity)
        actual_files=set()
        for p in directory.rglob('*'):
            if p.is_symlink():
                raise ValueError('Symlink in vendor package: '+identity+'/'+p.relative_to(directory).as_posix())
            if not p.is_dir():
                actual_files.add(p.relative_to(directory).as_posix())
        if actual_files!=set(listed)|{'.cargo-checksum.json'}:
            delta=sorted(actual_files ^ (set(listed)|{'.cargo-checksum.json'}))
            raise ValueError('Vendor file inventory mismatch: '+identity+': '+', '.join(delta[:8]))
        if 'Cargo.toml' not in listed:
            raise ValueError('Missing vendor package manifest: '+identity+'/Cargo.toml')
        for name,value in listed.items():
            file=regular(directory/name)
            if file_sha(file)!=value:
                raise ValueError('Vendor file checksum mismatch: '+identity+'/'+name)
            total_bytes+=file.stat().st_size
            total_files+=1
    return {'status':'passed','registry_packages':len(expected),'verified_files':total_files,
            'verified_bytes':total_bytes,'scope':'vendor metadata and locked checksums, not a security review'}


def inspect_cache(cargo_home,inventory):
    """Read-only cache appraisal; source directory presence is not verification."""
    registry=Path(cargo_home)/'registry'
    missing_sources=[]
    missing_archives=[]
    wrong_archives=[]
    verified=0
    for identity,row in inventory['packages'].items():
        if not any(p.is_file() for p in (registry/'src').glob('*/'+identity+'/Cargo.toml')):
            missing_sources.append(identity)
        paths=[p for p in (registry/'cache').glob('*/'+identity+'.crate') if p.is_file()]
        if not paths:
            missing_archives.append(identity)
        elif any(file_sha(p)==row['checksum'] for p in paths):
            verified+=1
        else:
            wrong_archives.append(identity)
    return {'registry_packages':inventory['registry_packages'],'valid_cached_archive_digests':verified,
            'missing_sources':missing_sources,'missing_archives':missing_archives,
            'unmatched_archive_digests':wrong_archives,
            'scope':'cache presence and cached compressed archive digest; not an offline build or security scan'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cargo-home',type=Path)
    parser.add_argument('--vendor',type=Path)
    parser.add_argument('--report',type=Path,default=ROOT/'dist/dependency-inventory.json')
    args=parser.parse_args()
    report=locked_inventory(ROOT)
    if args.cargo_home:
        report['cache']=inspect_cache(args.cargo_home,report)
    status=0
    if args.vendor:
        try:
            report['vendor']=verify_vendor(args.vendor,report)
        except (OSError,ValueError,KeyError,TypeError) as err:
            report['vendor']={'status':'failed','reason':str(err)}
            status=1
    args.report.parent.mkdir(exist_ok=True,parents=True)
    args.report.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(report['registry_packages'],'locked registry packages in',len(WORKSPACES),'workspaces')
    if 'cache' in report:
        cache=report['cache']
        print('Cache:',cache['valid_cached_archive_digests'],'matching archive checksums;',
              len(cache['missing_sources']),'source directories absent;',len(cache['missing_archives']),'archives absent')
    if 'vendor' in report:
        print(report['vendor'])
    return status


if __name__=='__main__':
    sys.exit(main())
