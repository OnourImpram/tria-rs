#!/usr/bin/env python3
"""Read-only exact stored R42 vendor-admission receipts; no product runtime."""
import hashlib, json, pathlib, re, sys
sha=lambda b:hashlib.sha256(b).hexdigest()
IDENT='r42-vendor-fixture-1.0.0'
BASE='af0a66214dbf975bb8ef6104b16689741ac92ee1'
CORRECTED='7ce7b5aab808c3edae192a1b9a45c2570bd8d4e7'
PURE='7936f1c3a07a61f15a02a67b82da98bd8412418b'
OMISSION=f'Vendor file inventory mismatch: {IDENT}: Cargo.toml'
MISSING=f'Missing vendor package manifest: {IDENT}/Cargo.toml'
BAD=f'Vendor file checksum mismatch: {IDENT}/src/lib.rs'
p=pathlib.Path(sys.argv[1]);raw=json.loads(p.read_bytes())
assert raw['format']=='lossless-utf8-content-addressed-v1'
payloads=raw['payloads']; data={}
for h,text in payloads.items():assert sha(text.encode())==h
for row in raw['members']:
    assert row['path'] not in data
    b=payloads[row['sha256']].encode();assert len(b)==row['bytes'] and sha(b)==row['sha256']
    data[row['path']]=b
assert len(data)==55 and set(payloads)=={r['sha256'] for r in raw['members']}
def json_member(n):return json.loads(data[n])
def validate_run(label,expected_source,expected_receipt_sha,verdict,wrapper_exit):
    r=json_member(label+'/receipt.json')
    assert sha(data[label+'/receipt.json'])==expected_receipt_sha
    w='r42-vendor-admission-'+label+'-actual'
    assert data[label+'/'+w+'.log']==data[label+'/receipt.json']
    assert data[label+'/'+w+'.exit']==(str(wrapper_exit)+'\n').encode()
    assert r['source']==expected_source and r['classification']==verdict and r['originalExit']==wrapper_exit
    assert (r['healthyControls'],r['targetCases'],r['targetPass'])==(3,2,wrapper_exit==0)
    cases=r['cases'];assert list(cases)==['healthy','listed_tamper','unlisted_manifest_present','unlisted_manifest_absent','restored']
    for name,q in cases.items():
        assert data[label+'/'+name+'.exit']==(str(q['exit'])+'\n').encode()
        assert data[label+'/'+name+'.stderr.log'].decode()==q['stderr']
        stdout=data[label+'/'+name+'.stdout.log']
        if q['exit']==0:
            report=json.loads(stdout)
            assert report['sha256']==q['archiveSha256'] and report['archive_entries']==q['archiveDigestCount']+1
            assert report['vendor_files']==len(q['vendorMembers']) and not q['priorOutputRetained']
        else:assert q['exit']==1 and stdout==b'' and q['priorOutputRetained'] and 'archiveSha256'not in q
    good,restored=cases['healthy'],cases['restored']
    assert good==restored and good['exit']==0 and good['cargoManifestIncluded'] and good['vendorMembers']==['.cargo-checksum.json','Cargo.toml','src/lib.rs']
    assert good['sourceVendorGate']==good['extractedVendorGate'] and good['sourceVendorGate']['accepted']
    assert good['sourceVendorGate']['receipt']['verified_files']==2
    return r
a=validate_run('baseline',BASE,'463897290c24f2daa6402145ac949d79fe3e98cb3138e0a081a1b9b00ddc9be3','confirmed_guarded_red',1)
b=validate_run('corrected',CORRECTED,'a272752489203bea7247be7f8741c39ad08690152ef711b7b52995ea344a976d','no_gap_observed',0)
ac=a['cases'];bc=b['cases'];g=ac['healthy'];h=bc['healthy']
assert a['pins']['scripts/package.py']=='b8a3169bc5e0e3c05703fa7d4eac683b6c941cec7b0b43125e9702b881d4eeea'
assert b['pins']['scripts/package.py']=='e8c0f734c337ba0d5dc1edad4b1cfffd11e009ebce9c89f58dd2d150e6a12afa'
assert a['pins']['scripts/dependency_inventory.py']=='80e7cd54f21c9f7b6e506118e092912822026091731580beb29c265ba3426f00'
assert b['pins']['scripts/dependency_inventory.py']=='de8ccb657d249d7cc992f763df179f931bc321302aaba0945f85a79dbf272ffe'
assert {k for k in a['pins']if a['pins'][k]!=b['pins'][k]}=={'scripts/package.py','scripts/dependency_inventory.py'}
for name in ac:assert ac[name]['sourceVendorMembers']==bc[name]['sourceVendorMembers']
assert g['sourceVendorGate']==h['sourceVendorGate'] and g['vendorMembers']==h['vendorMembers']
assert g['archiveDigestCount']==h['archiveDigestCount']==37
for r,err in [(ac['listed_tamper'],'src/lib.rs'),(bc['listed_tamper'],BAD)]:
    assert r['sourceVendorGate']=={'accepted':False,'error':BAD} and r['stderr']==err+'\n' and r['priorOutputRetained']
assert ac['unlisted_manifest_present']['sourceVendorGate']=={'accepted':False,'error':OMISSION}
assert ac['unlisted_manifest_absent']['sourceVendorGate']['accepted']
for name,error in [('unlisted_manifest_present',OMISSION),('unlisted_manifest_absent',MISSING)]:
    q=ac[name];r=bc[name]
    assert q['exit']==0 and not q['priorOutputRetained'] and not q['cargoManifestIncluded']
    assert q['vendorMembers']==['.cargo-checksum.json','src/lib.rs'] and q['archiveDigestCount']==36
    assert q['extractedVendorGate']['accepted'] and q['extractedVendorGate']['receipt']['verified_files']==1
    assert r['sourceVendorGate']=={'accepted':False,'error':error} and r['exit']==1 and r['stderr']==error+'\n' and r['priorOutputRetained']
assert ac['unlisted_manifest_present']['archiveSha256']==ac['unlisted_manifest_absent']['archiveSha256']
assert IDENT+'/Cargo.toml' in ac['unlisted_manifest_present']['sourceVendorMembers'] and IDENT+'/Cargo.toml' not in ac['unlisted_manifest_absent']['sourceVendorMembers']
f=data['unamended-fixture/r42-vendor-old-positive-fixture-failure.log'].decode()
assert data['unamended-fixture/r42-vendor-old-positive-fixture-failure.exit']==b'1\n'
assert 'Missing vendor package manifest: common-1.0.0/Cargo.toml' in f and re.search(r'^Ran 6 tests in ',f,re.M) and 'FAILED (errors=1)' in f
pure=json_member('pure/receipt.json')
assert pure['source']==PURE and pure['pureUnittestPassed']==75 and pure['wiringControls']==3 and pure['allPurePassed']
assert sha(data['pure/receipt.json'])=='a940493dabe2e8d74a9f88556e2039bb19983818627573fdf29fd7d6e6091d56'
counts={'release_quality':24,'package_inventory':22,'web_sources':9,'dependency_inventory':6,'native_readback_evidence':4,'npm_package_inventory':4,'three_release_renderer_input':6}
for name,n in counts.items():
    v=pure['suites'][name];log=data['pure/'+name+'.log']
    assert data['pure/'+name+'.exit']==b'0\n' and v['exit']==0 and v['passed']==n and v['logSha256']==sha(log)
    assert re.search(r'^Ran '+str(n)+r' tests? in ',log.decode(),re.M) and re.search(r'^OK\s*$',log.decode(),re.M)
wire=data['pure/wiring_gate.log'];assert data['pure/wiring_gate.exit']==b'0\n' and sha(wire)==pure['wiringLogSha256']
assert wire.decode().splitlines()==["[PASS] negative_control_unwired_fixture: caught 6 findings ({'fake_canvas2d_renderer': 2, 'unwired_crate': 2, 'unwired_shader': 1, 'unwired_uniform_struct': 1})", "[PASS] positive_control_clean_fixture: 0 findings, exit 0", "[PASS] cfg_test_only_is_rejected: caught 4 findings across ['unwired_crate', 'unwired_shader', 'unwired_uniform_struct']", "All wiring_gate self-tests passed."]
assert pure['genuineOfflineCargoGate']['run'] is False
print(json.dumps({'allExact':True,'rawMembers':len(data),'uniquePayloads':len(payloads),'baselineClassification':a['classification'],'baselineReceiptSha256':sha(data['baseline/receipt.json']),'correctedClassification':b['classification'],'correctedReceiptSha256':sha(data['corrected/receipt.json']),'bothTargetOriginalFalseGreenConfirmed':True,'bothTargetCorrectedExactDenialAndSentinelRetained':True,'allVendorFixtureMemberBytesCrossRunExact':True,'healthyAndRestoredEachByteIdentical':True,'pureUnittestPassed':75,'wiringControls':3,'genuineOfflineCargoGateRun':False,'unamendedSyntheticFixtureErrorRetained':True,'scope':'Independent replay of actual captured synthetic package CLI and pure test receipts only; no build, network, runtime or external dependency claim'},indent=2))
