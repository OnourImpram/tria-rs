#!/usr/bin/env python3
"""R42 test-first vendor admission: disposable synthetic containers only."""
import argparse
import gzip
import hashlib
import json
import pathlib
import subprocess
import sys
import zipfile

PINS = {
    'scripts/package.py': 'b8a3169bc5e0e3c05703fa7d4eac683b6c941cec7b0b43125e9702b881d4eeea',
    'scripts/dependency_inventory.py': '80e7cd54f21c9f7b6e506118e092912822026091731580beb29c265ba3426f00',
    'scripts/test_package_inventory.py': '82ecc738ca2c9a0260d09691a4a73dcfc440dc58fcc929b3a16b60313695f681',
    'scripts/verify_bundle.py': '5a7d325da545b60eac61ec20e69b1b841aba705ece9c751dee493243a7ba9d9d',
    'scripts/artifact_inputs.py': '7433ee28888450c97a0ba28b0e4072f4746fe4fc924e12fc17bb428f99a5775a',
    'scripts/studio.py': '6ec2d02b3e9169259b2005f8f36a9d3c67f7437fed7a00c0e6497074d5a9703a',
    'scripts/crate_bundle.py': '6643c6f130aa7c3ca89f3a5e2bb4a24b8ca9d10cf57b2c8fe63ad8406b2a01bc',
}
IDENTITY = 'r42-vendor-fixture-1.0.0'
CARGO = b'[package]\nname="r42-vendor-fixture"\nversion="1.0.0"\n'
LIB = b'pub fn fixture() -> u32 { 42 }\n'
TAMPER = b'pub fn fixture() -> u32 { 99 }\n'
SENTINEL = b'previous release sentinel, never replace on rejection\n'
OMISSION = f'Vendor file inventory mismatch: {IDENTITY}: Cargo.toml'
MISSING = f'Missing vendor package manifest: {IDENTITY}/Cargo.toml'
BAD_FILE = f'Vendor file checksum mismatch: {IDENTITY}/src/lib.rs'
MEMBER_PREFIX = f'tria-rs/vendor/{IDENTITY}/'
sha = lambda b: hashlib.sha256(b).hexdigest()

def pin(value):
    if len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
        raise ValueError('Invalid SHA-256 pin')
    return value

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=pathlib.Path)
    parser.add_argument('evidence', type=pathlib.Path)
    parser.add_argument('--package-sha256', type=pin, default=PINS['scripts/package.py'])
    parser.add_argument('--inventory-sha256', type=pin, default=PINS['scripts/dependency_inventory.py'])
    args = parser.parse_args()
    repo = args.checkout.resolve()
    out = args.evidence.resolve()
    assert not out.exists() and not out.is_relative_to(repo)
    want = {**PINS, 'scripts/package.py': args.package_sha256,
            'scripts/dependency_inventory.py': args.inventory_sha256}
    for n, h in want.items():
        p = repo/n
        assert p.is_file() and not p.is_symlink() and p.resolve() == p and sha(p.read_bytes()) == h, n
    git = lambda *a: subprocess.check_output(['git','-C',str(repo),*a])
    head = git('rev-parse','HEAD').decode().strip()
    status = git('status','--porcelain')
    assert not status
    sys.path.insert(0, str(repo/'scripts'))
    from test_package_inventory import DistributionInventoryTests
    from dependency_inventory import locked_inventory, verify_vendor, REGISTRY, WORKSPACES
    from verify_bundle import verify_archive
    out.mkdir()
    fixture = DistributionInventoryTests()
    fixture.setUp()
    try:
        root = fixture.root
        assert root.is_dir() and not root.is_relative_to(repo)
        registry_pin = sha(b'self-authored synthetic registry package archive identity')
        lock = (f'version=4\n[[package]]\nname="r42-vendor-fixture"\nversion="1.0.0"\n'
                f'source="{REGISTRY}"\nchecksum="{registry_pin}"\n').encode()
        assert len(WORKSPACES) == 5
        for path in WORKSPACES.values():
            fixture.put(pathlib.Path(path).with_name('Cargo.lock'), lock)
        # Include the exact vendor-admission implementation in the isolated
        # product fixture (the existing generic fixture did not copy it).
        fixture.put('scripts/dependency_inventory.py', (repo/'scripts/dependency_inventory.py').read_bytes())
        names = fixture.ready()
        # Canonicalize only the synthetic test artifact gzip wrapper, not real
        # crate bytes. This makes independent fixture replays deterministic.
        crate = root/'dist/crates/tria-1.0.0.crate'
        tar_bytes = gzip.decompress(crate.read_bytes())
        crate.write_bytes(gzip.compress(tar_bytes, mtime=0))
        fixture.synthetic_bindings(names)
        assert all((root/n).read_bytes() == (repo/n).read_bytes()
                   for n in ('scripts/package.py','scripts/dependency_inventory.py',
                             'scripts/verify_bundle.py','scripts/artifact_inputs.py'))
        vendor = root/'vendor'
        pkg = vendor/IDENTITY
        meta_path = fixture.put(f'vendor/{IDENTITY}/.cargo-checksum.json', b'{}')
        cargo_path = fixture.put(f'vendor/{IDENTITY}/Cargo.toml', CARGO)
        lib_path = fixture.put(f'vendor/{IDENTITY}/src/lib.rs', LIB)
        original_meta = json.dumps({'package':registry_pin,'files':{
            'Cargo.toml':sha(CARGO),'src/lib.rs':sha(LIB)}}, sort_keys=True).encode()
        omitted_meta = json.dumps({'package':registry_pin,'files':{
            'src/lib.rs':sha(LIB)}}, sort_keys=True).encode()
        meta_path.write_bytes(original_meta)
        inventory = locked_inventory(root)
        assert inventory['registry_packages'] == 1 and set(inventory['packages']) == {IDENTITY}
        assert set(inventory['packages'][IDENTITY]['workspaces']) == set(WORKSPACES)
        def vendor_inventory():
            return {p.relative_to(vendor).as_posix(): [len(p.read_bytes()),sha(p.read_bytes())]
                    for p in sorted(vendor.rglob('*')) if p.is_file()}
        def gate(path, inv):
            try:
                data = verify_vendor(path, inv)
                return {'accepted':True,'receipt':data}
            except ValueError as exc:
                return {'accepted':False,'error':str(exc)}
        def pack(label):
            before = vendor_inventory()
            source_gate = gate(vendor, inventory)
            target = root/(label+'.zip')
            target.write_bytes(SENTINEL)
            proc = subprocess.run([sys.executable,'-B',str(root/'scripts/package.py'),str(target),
                                   '--vendor',str(vendor)],cwd=root,capture_output=True)
            (out/f'{label}.stdout.log').write_bytes(proc.stdout)
            (out/f'{label}.stderr.log').write_bytes(proc.stderr)
            (out/f'{label}.exit').write_text(str(proc.returncode)+'\n')
            assert vendor_inventory()==before, 'Validator mutated source fixture'
            data = {'sourceVendorGate':source_gate,'sourceVendorMembers':before,'exit':proc.returncode,
                    'stderr':proc.stderr.decode('utf8'),'priorOutputRetained':target.read_bytes()==SENTINEL}
            if proc.returncode == 0:
                assert not data['priorOutputRetained'] and proc.stderr == b''
                data['archiveDigestCount'] = verify_archive(target)
                report = json.loads(proc.stdout)
                with zipfile.ZipFile(target) as z:
                    assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
                    data['vendorMembers'] = sorted(n.removeprefix(MEMBER_PREFIX)
                                                   for n in z.namelist() if n.startswith(MEMBER_PREFIX))
                    data['cargoManifestIncluded'] = 'Cargo.toml' in data['vendorMembers']
                    assert len(data['vendorMembers'])==report['vendor_files']
                    assert report['archive_entries']==len(z.namelist())
                    assert data['archiveDigestCount']==report['archive_entries']-1
                    assert report['zip_bytes']==target.stat().st_size
                    assert report['sha256']==sha(target.read_bytes())
                    for n in data['vendorMembers']:
                        assert z.read(MEMBER_PREFIX+n)==(pkg/n).read_bytes()
                    extract = root/(label+'-extract')
                    z.extractall(extract)
                extracted = extract/'tria-rs'
                data['extractedVendorGate'] = gate(extracted/'vendor', locked_inventory(extracted))
                data['archiveSha256'] = report['sha256']
            return data
        cases = {}
        cases['healthy'] = pack('healthy')
        lib_path.write_bytes(TAMPER)
        cases['listed_tamper'] = pack('listed_tamper')
        lib_path.write_bytes(LIB)
        meta_path.write_bytes(omitted_meta)
        assert cargo_path.read_bytes() == CARGO
        cases['unlisted_manifest_present'] = pack('unlisted_manifest_present')
        cargo_path.unlink()
        assert not cargo_path.exists()
        cases['unlisted_manifest_absent'] = pack('unlisted_manifest_absent')
        cargo_path.write_bytes(CARGO)
        meta_path.write_bytes(original_meta)
        cases['restored'] = pack('restored')
        good, tamper, present, absent, restored = (cases[k] for k in ('healthy','listed_tamper',
            'unlisted_manifest_present','unlisted_manifest_absent','restored'))
        def ok_regular(q):
            return (q['exit']==0 and not q['priorOutputRetained'] and
                    q['sourceVendorGate']['accepted'] and q['extractedVendorGate']['accepted'] and
                    q['vendorMembers']==['.cargo-checksum.json','Cargo.toml','src/lib.rs'] and
                    q['sourceVendorGate']['receipt']['verified_files']==2 and q['cargoManifestIncluded'])
        assert ok_regular(good) and ok_regular(restored) and good==restored, 'Positive/restore control failed'
        assert tamper['sourceVendorGate']=={'accepted':False,'error':BAD_FILE}
        assert tamper['exit']==1 and tamper['priorOutputRetained']
        # The source is strictly one of two controlled malformed states.
        assert present['sourceVendorMembers'][IDENTITY+'/Cargo.toml']==[len(CARGO),sha(CARGO)]
        assert IDENTITY+'/Cargo.toml' not in absent['sourceVendorMembers']
        assert present['sourceVendorMembers'][IDENTITY+'/.cargo-checksum.json']==absent['sourceVendorMembers'][IDENTITY+'/.cargo-checksum.json']==[len(omitted_meta),sha(omitted_meta)]
        assert present['sourceVendorMembers'][IDENTITY+'/src/lib.rs']==absent['sourceVendorMembers'][IDENTITY+'/src/lib.rs']==[len(LIB),sha(LIB)]
        def old_target(q):
            return (q['exit']==0 and not q['priorOutputRetained'] and not q['cargoManifestIncluded'] and
                    q['vendorMembers']==['.cargo-checksum.json','src/lib.rs'] and
                    q['extractedVendorGate']['accepted'] and
                    q['archiveDigestCount']==good['archiveDigestCount']-1)
        def rejected(q,error):
            return (q['sourceVendorGate']=={'accepted':False,'error':error} and
                    q['exit']==1 and q['stderr']==error+'\n' and q['priorOutputRetained'] and
                    'archiveSha256' not in q)
        red = (tamper['stderr']=='src/lib.rs\n' and present['sourceVendorGate']=={'accepted':False,'error':OMISSION}
               and absent['sourceVendorGate']['accepted'] and old_target(present) and old_target(absent)
               and present['archiveSha256']==absent['archiveSha256'])
        green = (tamper['stderr']==BAD_FILE+'\n' and rejected(present,OMISSION) and rejected(absent,MISSING))
        verdict, rc = ('confirmed_guarded_red',1) if red else (
                       ('no_gap_observed',0) if green else ('inconclusive',2))
        assert git('rev-parse','HEAD').decode().strip()==head and git('status','--porcelain')==status
        receipt={'scope':'Exact package CLI and vendor metadata admission on self-authored synthetic containers; no Cargo compilation, registry access, real release mutation, network or publication',
                 'source':head,'pins':want,'classification':verdict,'originalExit':rc,
                 'healthyControls':3,'targetCases':2,'targetPass':green,'cases':cases}
        body=json.dumps(receipt,indent=2)+'\n'
        (out/'receipt.json').write_text(body)
        print(body,end='')
        return rc
    finally:
        fixture.doCleanups()

if __name__=='__main__':
    try:
        sys.exit(main())
    except (AssertionError,ValueError,OSError,subprocess.CalledProcessError) as error:
        print('R42 vendor fixture inconclusive: '+str(error),file=sys.stderr)
        sys.exit(2)
