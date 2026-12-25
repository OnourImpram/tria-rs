"""Replay the two immutable R41 native physics baseline diagnostic ZIPs.

The original artifacts came from the same exact source/helper, independently
downloaded once and checked against provider hashes. This script revalidates
the archived bytes and pinned original owner guard; it does not run physics.
"""
import base64
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = __import__('json').dumps({p: base64.b64encode((HERE / f"tria-r41-physics-{p}-baseline.zip").read_bytes()).decode("ascii") for p in ("debug", "release")})
METADATA = "[{\"id\":17823907058,\"name\":\"tria-r41-physics-release-baseline\",\"size_in_bytes\":10340,\"digest\":\"sha256:6b0a401de7f60388dea800e3410f9ca4eb65edfa6855a13f496f038e9969fbd5\",\"workflow_run\":{\"id\":51723208835,\"head_sha\":\"f58f5894d19d720f54938e128b2b2d7e3b7af3a2\"}},{\"id\":17823518043,\"name\":\"tria-r41-physics-debug-baseline\",\"size_in_bytes\":10340,\"digest\":\"sha256:09d12efa06045a9a901e4c19a7a7812f3b94348d9412bfbc00560fd9864e84e3\",\"workflow_run\":{\"id\":51723208835,\"head_sha\":\"f58f5894d19d720f54938e128b2b2d7e3b7af3a2\"}}]"
PINS = "[[\"100644\",\"87b52e569427ea413e1f1e174db57a630f67b05f\",\"55be63987a7b0deb7a78eaf4da218467933bf1e6071e76162802140ad7067933\",\"12049\",\"crates/tria-physics/tests/r41_box_plane_position_overshoot.rs\"],[\"100644\",\"c11ab52130f921b84b72730641fd9279dd754efb\",\"57ad8b048e68d3309db25e766ea78d624c6dcf8de1b8a12658c747f45646f61c\",\"3783\",\"crates/tria-splats/tests/r41_spz_v3_baseline.rs\"],[\"100644\",\"4466229c4b93c08b4e8b5a855328880cd2b73bef\",\"2c6b98667027417615cea69a41bebeade308f99f586fd4041f6404df121bdaec\",\"9214\",\"crates/tria-splats/tests/support/r41_spz_v3.rs\"],[\"100644\",\"4c069daf4b980c871724427a6f8016f80a01be64\",\"1eecbedcce21481550f49f70fc1d516500a3b380a1eba53f1752d7af46483287\",\"9084\",\"crates/tria-splats/tests/support/r41_spz_v3_decode_contract.rs\"],[\"100644\",\"5a49aae04b6f19815759cd7fd21d97f6168879e4\",\"17b354bbe106c394b0ecd3ae260a01e53adc53fc3a4a2bb12e621ecef172d2eb\",\"18148\",\"crates/tria-wgpu/tests/r41_skin_normal_transform.rs\"],[\"100644\",\"04d5e77ccccfddf040d701b9dbe4392014fcc5f9\",\"ba5981911ba027479432b94edd41cbef2128e6eeadaae3066242d2da48e9a9fd\",\"4364\",\"docs/R41_CHECKOUT_METADATA_DESTINATIONS.md\"],[\"100644\",\"b813adfa269e0c889d5f74dbe4f0782cc3daee2a\",\"a4f56b4671129b8d0c40fc3980b5d6f8ca42831157ddff2a39101a449ee1e577\",\"6889\",\"docs/R41_SKIN_NORMAL_TRANSFORM_DESIGN.md\"],[\"100644\",\"1f15d2a2b10a711cfcd00bac463cdf04c17e5fb1\",\"a179f848267a9295ec796b2a3b7ebbeea4a94503c35bfee0c28789fb445813be\",\"10008\",\"docs/R41_SSR_MAX_DISTANCE.md\"],[\"100644\",\"b6463d4318d4eab939a1efd4e1cccd1cf917f1ee\",\"d4645380edd4c89ca1798f87f7722ddc0b2f5f4f93757d355ef2cdc168b1ddd8\",\"6596\",\"docs/R41_WEB_GEOMETRY_EDGES.md\"],[\"100644\",\"2789a3a28bf13c09737e7e2e94475288058f059b\",\"28de91aec8562cd89cb12ab1c1192bc33ed35ef9b4534a4a428a3bc71ba4a0e6\",\"6226\",\"docs/evidence/r41-box-plane-position/README.md\"],[\"100644\",\"f9bd0986a5b0a575a813d97c3d2b4655f6beb2ab\",\"b873bc78dde3f2da4d3dc269272a79c172048321a716b0239558e3da950255b2\",\"5444\",\"docs/evidence/r41-box-plane-position/guard-self-test.py\"],[\"100644\",\"6a9769c1ffabc375aaa4b0b3a3ce4a46aad14ee6\",\"12f706c46c92222dd483490515bfacf065bd4a34c5d31ee25046c1abb899aff0\",\"10114\",\"docs/evidence/r41-box-plane-position/guard.py\"],[\"100644\",\"721018f03eb79009822d7793c559b94fc016d506\",\"d2152e5edd09cc411fdd54b37fff123aad076173dd2c8c2cc545b21bb07de5bd\",\"1706\",\"docs/evidence/r41-box-plane-position/parser-only-preflight.json\"],[\"100644\",\"7795cd30778f8240bc6dc3f74ce458f372eade1d\",\"e54f59d7e0a9090f8469730e31447deb4e49c2d6e1be10d5078e0db05134640e\",\"7101\",\"docs/evidence/r41-spz-v3-fixture/README.md\"],[\"100644\",\"2471d0b4785ad393b0ebcac28927126b3bdbb1c3\",\"c43dece92ee56d9ff65f3d7456203fdc7f103ec5efeb8c07a8bf5112e5e50f1a\",\"11464\",\"packages/tria-web/test/r41-geometry-edges.test.mjs\"],[\"100644\",\"59d542b89f49162a13e8528b2627606f39bff33a\",\"394a9e9c772d0d9acdeea5346f847cf0b2a433998bf735346f0465cc8ab015a6\",\"12775\",\"scripts/verify-r41-checkout-metadata-destinations.py\"],[\"100644\",\"a71946d30c754c8e0631fdcaa9d0407dcaeed12a\",\"40b0db33496bfb05d1c940e23e8598b0099846cfe3144f763f5e1d3387c5ca38\",\"25481\",\"scripts/verify-r41-geometry-edges.py\"],[\"100644\",\"37c209d43a84ef53ad5dd270580d7682b1175b6a\",\"ff35b9e1c35fa86cc314a573faa7ce13c995fc76ac02f52976577387e9c95a2a\",\"11372\",\"scripts/verify-r41-skin-normal-transform.py\"],[\"100644\",\"f4686b03b54562a515365c0f498672669b97e049\",\"6f9ce72fb52b45fb4c4a5380afb219adcf36078fa737e3635616647900fd07a3\",\"4977\",\"scripts/verify-r41-spz-v3-baseline.py\"],[\"100644\",\"84e9f446c6926310e16956b8cd71bdefc1f98679\",\"92d94e5a200485062f6b453e21f31d148ff39df897416f2eb639fbf4a3b0a51f\",\"32355\",\"scripts/verify-webgpu-ssr-distance-receipt.py\"],[\"100644\",\"4ce5ab9216c8e8d492c54ed25c5c2d7019d138fa\",\"73f9c1e8098f493a8237117258c1fa01ebd60dd9a418c2ea2092d5b73eba0c65\",\"30192\",\"scripts/verify-webgpu-ssr-distance.cjs\"]]"
GUARD = (HERE.parent / "guard.py").read_bytes().decode("utf-8")

import base64,hashlib,io,json,os,re,stat,zipfile
from collections import defaultdict
from pathlib import PurePosixPath
raw=json.loads(RAW)
metadata=json.loads(METADATA)
pins=json.loads(PINS)
def sha(b): return hashlib.sha256(b).hexdigest()
assert sha(GUARD.encode()) == [p[2] for p in pins if p[4].endswith("r41-box-plane-position/guard.py")][0]
g={'__name__':'r41_independent_guard_replay'}
exec(compile(GUARD,'exact-pinned-guard.py','exec'),g)
expected={'classification.json','guard-self-test.log','SHA256SUMS','helper-paths.txt','launch-head.txt','physics.exit','physics.log','profile.txt','source-paths.txt','source-pins.tsv','source.txt','toolchain.txt'}
pinbytes=b''.join(('\t'.join(p)+'\n').encode() for p in pins)
sourcepaths=('\n'.join(sorted(p[4] for p in pins))+'\n').encode()
wanted_src='f58f5894d19d720f54938e128b2b2d7e3b7af3a2\nf1d93bc3a566c6063580a18f02273596a6cbb10a\ncc4b0416584433fa969c2c157b7c2186e0380450\n6fc0072e637a23d0b6cca0f9b419d14191c4d7ba\nf1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9\n'
result={'scope':'independent original ZIP/manifest/source pin and exact owner guard replay; no separate runtime', 'source':wanted_src.splitlines(), 'profiles':{}}
for p,encoded in raw.items():
    provider=next(x for x in metadata if p in x['name'])
    assert provider['workflow_run']['id']==51723208835 and provider['workflow_run']['head_sha']==wanted_src.splitlines()[0]
    b=base64.b64decode(encoded,validate=True)
    assert len(b)==provider['size_in_bytes'] and sha(b)=='%s'%provider['digest'].split(':')[1]
    z=zipfile.ZipFile(io.BytesIO(b))
    assert z.testzip() is None
    assert len(z.infolist())==len(expected) and set(z.namelist())==expected
    for i in z.infolist():
        assert not i.is_dir() and not PurePosixPath(i.filename).is_absolute() and '..' not in PurePosixPath(i.filename).parts
        t=stat.S_IFMT(i.external_attr>>16);assert t in (0,stat.S_IFREG)
    manifest={}
    for line in z.read('SHA256SUMS').decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./(.+)',line);assert m,line
        digest,path=m.groups();assert path not in manifest and path in expected
        assert digest==sha(z.read(path)),path
        manifest[path]=digest
    assert set(manifest)==expected-{'SHA256SUMS'} and len(manifest)==11
    assert z.read('source.txt')==wanted_src.encode()
    assert z.read('source-pins.tsv')==pinbytes
    assert z.read('source-paths.txt')==sourcepaths
    assert z.read('helper-paths.txt')==b'.github/workflows/ci.yml\n.github/workflows/r41-guarded-native-baselines.yml\n'
    assert z.read('launch-head.txt').decode().splitlines()==[wanted_src.splitlines()[0],'51723208835','1']
    assert z.read('profile.txt')==f'{p}\n'.encode()
    assert z.read('physics.exit')==b'101\n'
    log=z.read('physics.log').decode('utf-8')
    receipt=g['classify'](log,101)
    assert receipt['verdict']=='confirmed_guarded_red' and len(receipt['rows'])==240 and len(receipt['faults'])==72
    assert (json.dumps(receipt,indent=2)+'\n').encode()==z.read('classification.json')
    assert 'R41_BOX_PLANE_SUMMARY rows=240 controls=168 candidates=72 faults=72' in log
    assert 'test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out;' in log
    assert 'error: test failed, to rerun pass `-p tria-physics --test r41_box_plane_position_overshoot`' in log
    assert sum(row['quiet'] is True for row in receipt['rows'])==240
    groups=defaultdict(list)
    for row in receipt['rows']:
        groups[row['id'].split(':')[0]].append(row)
    ranges={case:{'n':len(rows),'faults':sum(r['fault'] for r in rows),'initial':[min(r['initial'] for r in rows),max(r['initial'] for r in rows)],'first':[min(r['first'] for r in rows),max(r['first'] for r in rows)],'second':[min(r['second'] for r in rows),max(r['second'] for r in rows)],'second_contacts':sorted(set(r['second_contacts'] for r in rows)),'triggers':sorted(set(r['first_triggers'] for r in rows))} for case,rows in groups.items()}
    result['profiles'][p]={'artifact_id':provider['id'],'outer_bytes':len(b),'outer_sha256':sha(b),'blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest(),'members':len(expected),'manifest_members':len(manifest),'manifest_sha256':sha(z.read('SHA256SUMS')),'actual_original_exit':101,'classification_sha256':sha(z.read('classification.json')),'physics_log_sha256':sha(z.read('physics.log')),'selftest':z.read('guard-self-test.log').decode(),'toolchain':z.read('toolchain.txt').decode(),'receipt':{k:v for k,v in receipt.items() if k not in ('rows','faults')},'ranges':ranges,'member_sha256':manifest}
d,r=result['profiles']['debug'],result['profiles']['release']
assert d['classification_sha256']==r['classification_sha256']
assert d['receipt']==r['receipt'] and d['ranges']==r['ranges']
result['verdict']='both_complete_guarded_red'; result['identical_classification']=True
print(json.dumps(result,indent=2))
