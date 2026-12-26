#!/usr/bin/env python3
"""Bind exact admitted old MTL norm to genuine corrected owner receipt."""
import argparse,hashlib,json,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser()
p.add_argument('--old',type=Path,required=True)
p.add_argument('--corrected',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
old_bytes=a.old.read_bytes();new_bytes=a.corrected.read_bytes()
assert H(old_bytes)=='9d27613686d22f2eb6bd7a716a0da03d58e00e0b9d99c3d27eb1c21cb826b1ca' and len(old_bytes)==32706
old=json.loads(old_bytes);new=json.loads(new_bytes)
assert (old['phase'],old['classification'])==('old','guarded_old_mtl_norm_gap')
assert (new['phase'],new['classification'])==('corrected','mtl_norm_exchange_green')
assert set(old['profiles'])==set(new['profiles'])=={'debug','release'}
assert old['profiles']['debug']==old['profiles']['release']
assert new['profiles']['debug']==new['profiles']['release']
assert old['official']==new['official'] and old['scope']==new['scope']
o=old['profiles']['debug'];n=new['profiles']['debug']
assert o['retained']==n['retained'] and sum(v['tests'] for v in n['retained'].values())==30
assert o['asset']=={'markers':27,'marker_digest':'3fc091608965ac8ffb8b9478aae6f57f733ee30316d7bb7454eaebafdc4f7e00'}
assert n['asset']=={'markers':27,'marker_digest':'c8da0bea640a7ccecf7b1f5be565c019aa74ed8acd6fb0380d963974002baf84'}
assert o['facade']['markers']==n['facade']['markers']==7
assert o['facade']['marker_digest']=='2a75f45179f5444e385f74342ee4d55a92fcd07aaf781320626588081f2c75fa'
assert n['facade']['marker_digest']=='33657d79cca045c39872032545358a562fdeb82d0c76a4344a8f8e87c50d0e51'
ob=o['facade']['raw'];nb=n['facade']['raw'];assert set(ob)==set(nb) and len(ob)==60
for rows in (ob,nb):
    for v in rows.values():assert set(v)=={'bytes','sha256'} and v['bytes']>0 and re.fullmatch('[0-9a-f]{64}',v['sha256'])
assert o['facade']['raw_files']==n['facade']['raw_files']==60
assert sum(v['bytes'] for v in ob.values())==o['facade']['raw_bytes']
assert sum(v['bytes'] for v in nb.values())==n['facade']['raw_bytes']
changed={k for k in ob if ob[k]!=nb[k]}
target={'plain':(1221,1230),'triplet':(1213,1271),'reflected':(1271,1271)}
assert changed=={c+'-'+suffix for c in target for suffix in ('actual.rgba','normal-actual.rgba','actual.glb')}
for c,(effect,normal_effect) in target.items():
    x=o['facade']['cases'][c];y=n['facade']['cases'][c]
    assert x['coverage']==y['coverage']==1271 and x['effect']==y['effect']==effect
    assert x['normal_effect']==y['normal_effect']==normal_effect
    assert (x['desired_diff'],x['plain_diff'],y['desired_diff'],y['plain_diff'])==(effect,0,0,effect)
    assert x['actual_glb']=={'normal':False} and y['actual_glb']==y['reference_glb']==x['reference_glb']
    assert nb[c+'-actual.rgba']==ob[c+'-reference.rgba']
    assert nb[c+'-normal-actual.rgba']==ob[c+'-normal-reference.rgba']
    assert ob[c+'-actual.rgba']==ob[c+'-no-normal.rgba'] and ob[c+'-normal-actual.rgba']==ob[c+'-normal-flat.rgba']
    assert nb[c+'-actual.glb']['sha256']!=ob[c+'-actual.glb']['sha256']
report={'classification':'r68_mtl_norm_old_new_exact_transition','old_receipt_sha256':H(old_bytes),'corrected_receipt_sha256':H(new_bytes),
        'profiles':['debug','release'],'unchanged_raw_files_per_profile':51,'changed_target_raw_files_per_profile':9,
        'changed_files':sorted(changed),'all_changed_target_glb_normal_metadata_exact':True,'all_changed_target_renders_exact_reference':True,
        'old_original_controls_exact':True,'retained_tests_per_profile':30,'official_reference_byte_exact':True,
        'cases':n['facade']['cases'],'corrected_asset_marker_digest':n['asset']['marker_digest'],
        'corrected_facade_marker_digest':n['facade']['marker_digest']}
assert not a.out.exists()
a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
