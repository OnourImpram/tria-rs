#!/usr/bin/env python3
"""Exact R74 old/new actual swept mesh query plus retained full physics."""
import argparse,difflib,hashlib,json,pathlib,re,runpy,stat,subprocess,zipfile
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='5e122ade9efb7abe5ef9bd2a938e724250654223';BASE_TREE='8d645586dd5270f3a0ac2424be136fc445060fb7'
TEST='e07e609f5d0769758332790dd75338ede0c32d44';TEST_TREE='32a0ee4ea8d6f250cf54d039f27f6b65032ab0e5'
PRE_FORMAT='6f15e4dea7ad8d608b6935cd8d6244b173b7b95a';PRE_FORMAT_TREE='f6c869cf549e49465d91a753e2f86c92b12b9f1f'
NORMALIZED='a1af536bb0e7460c4c549290f3ada5e76ba1eecd';NORMALIZED_TREE='fd0145f132777c4c2d24d4f420025b2bc54166bb'
FORMAT_ORIGINAL_SHA='116b60fe6511df5ce0e0baea4fa64d5414b5f3ab578275f01d4108beda28c91f';FORMAT_ROWS_SHA='dbc4e0d98b93c3c6a56714423d9176813f75ddd8431fa43e1146ff4aa840b7ab'
OLD_HELPER='f2ffb3f7de4f346a55b5d91455f78d2bad6cf678';OLD_TREE='45aaf7c5314275c6b9e7a7dc5109c22971c4fb29'
OLD_SHA='a1e7220b8af6b33b275d5ef09e3de93cb7a85bef9ab289a4b52369e95e6e4bce';OLD_GUARD='498e13c7bb72666e50254d1f1c7159525563a91609e10a2cc432e591b0864d84'
ANALYTIC='57be78303636ab6586330f2f294bcf1c1ae343b0e1fa8ba00f48a8556225a3c1'
LEGACY_MARKERS='8836b0108d3805a5a5e5be89be0409bbbac8b223071e40872e3593e6af77a0ce';DESIRED_MARKERS='385e09cd97301194c725cf2ab0c2e4e2a20a31aad40386051f3c1abd5f8a93e4'
PRIOR_MAP_SHA='507bb53fa06b163979a5d9762bf740ab70d82d8a866510a9c6c4b8928c19cd1c';PRIOR_CANONICAL='935e09f1185f87bfb0e479c3dc05554b7b0d9b54355afb2a7422e564631b7854'
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-physics','crates/tria-math','crates/tria-scene','crates/tria-geometry')
PRODUCT_FILES=('crates/tria-physics/src/lib.rs','crates/tria-physics/src/mesh.rs','crates/tria-physics/src/primitive_overlap.rs')
FIXTURES=('crates/tria-physics/tests/r74_mesh_sweep_legacy.rs','crates/tria-physics/tests/r74_mesh_sweep_desired.rs','crates/tria-physics/tests/r74_mesh_sweep_support/mod.rs')
DOC='docs/SWEPT_MESH_SURFACE_OCCUPANCY.md'
HELPERS={'mesh-sweep-oracle.py':'f4f7f9cc6669b088949037162680941e345d2ed0e895b635db77a5902d98f8c1','verify-r74-mesh-sweep.py':'0043fa3c60d411c03b4abcb8bfc88d71808596686e7aa6881080d94dfa4b35e4','run-r74-mesh-sweep.sh':'286f8deec8202dc192e759dd82c92a2f6814c644cf1f46b6d349090b1b11d2ce','physics-inventory.py':'453f2c3681b631a2a1ad23abbc19d3371de475955421bbc244416f7b60944ccc','prior-physics-actual.json':PRIOR_MAP_SHA,'prior-full-native-original.zip':'b74835e8b459b8a1b08a797f4c4388ac248fdd11f2b5f830b26e8a5145899c7f','old-original.zip':OLD_SHA}
NEW={
 'tests/r74_mesh_sweep_legacy.rs':{'r74_legacy_exact_endpoint_and_center_ray_limits','r74_legacy_static_mesh_surface_primitive_and_state'},
 'tests/r74_mesh_sweep_desired.rs':{'r74_mesh_sweep_closed_exact_features_and_adjacent_cutoffs','r74_mesh_sweep_current_pose_and_surface_not_solid','r74_mesh_sweep_roles_filter_order_and_invalid_state','r74_mesh_sweep_zero_length_matches_static_exactly'}
}
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def bind(repo,product):
 assert product==NORMALIZED and git(repo,'rev-parse',product+'^{tree}',PRE_FORMAT+'^{tree}').decode().splitlines()==[NORMALIZED_TREE,PRE_FORMAT_TREE]
 assert git(repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE]
 assert git(repo,'show','-s','--format=%P',TEST).decode().split()==[BASE]
 assert git(repo,'show','-s','--format=%P',product).decode().split()==[PRE_FORMAT]
 assert git(repo,'show','-s','--format=%P',PRE_FORMAT).decode().split()==[TEST]
 base=git(repo,'ls-tree','-r',BASE,'--',*CLOSURE);test=git(repo,'ls-tree','-r',TEST,'--',*CLOSURE);cur=git(repo,'ls-tree','-r',product,'--',*CLOSURE)
 assert len(base.splitlines())==157 and H(base)=='cc9cc10fc578fb3f335f7bd01c7279f712c1e45b2918c9f58136893fff25c6ea'
 assert len(test.splitlines())==160 and H(test)=='e8f511b6a41bb1cf26cbdc551c14e9bd4a21ff4acbd69decabc1c1c0a39884f0'
 assert len(cur.splitlines())==160
 # Only the three scoped production files and actual Rust formatter output
 # on the three previously frozen fixtures may change in this closure.
 delta=git(repo,'diff','--name-status',TEST,product,'--',*CLOSURE).decode().splitlines()
 assert all(x.startswith('M\t') for x in delta)
 paths={x.split('\t')[1] for x in delta}
 assert set(PRODUCT_FILES)<=paths<=set(PRODUCT_FILES+FIXTURES),(delta,paths)
 assert git(repo,'diff','--name-status',TEST,product,'--',DOC).decode().splitlines()==['A\t'+DOC]
 # Exact normalized formatter-reviewed bytes, not a floating source branch.
 f={}
 for n in PRODUCT_FILES+FIXTURES+(DOC,):
  raw=git(repo,'show',product+':'+n)
  f[n]={'blob':git(repo,'rev-parse',product+':'+n).decode().strip(),'bytes':len(raw),'sha256':H(raw)}
 return {'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'test_only':TEST,'test_only_tree':TEST_TREE,'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'prior_dependency_closure_entries':157,'prior_dependency_closure_sha256':H(base),'test_dependency_closure_entries':160,'test_dependency_closure_sha256':H(test),'current_dependency_closure_entries':160,'current_dependency_closure_sha256':H(cur),'product_and_fixture_files':f,'closure_delta':delta}
def inputs(repo,helper,hd):
 pins=json.loads((hd/'current-pins.json').read_bytes());p=pins['product']
 assert bind(repo,p)==pins
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}').decode().splitlines()==[helper,p,pins['product_tree'],PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert git(repo,'show','-s','--format=%P','HEAD').decode().split()==[p]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*CLOSURE)==git(repo,'ls-tree','-r',p,'--',*CLOSURE)
 assert git(repo,'show','HEAD:'+DOC)==git(repo,'show',p+':'+DOC)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r74-','scripts/r74-','scripts/verify-r74-'))) for x in diff),diff
 assert all(H((hd/n).read_bytes())==sha for n,sha in HELPERS.items())
 return {**pins,'actual_helper':helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'helper_only_delta':diff}
def sha_manifest(rows,prefix=''):
 key=prefix+'SHA256SUMS';m={}
 for line in rows[key].decode().splitlines():
  z=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',line);assert z
  n=prefix+z[2];assert n not in m;m[n]=z[1]
 assert set(m)=={n for n in rows if n.startswith(prefix) and n!=key}
 assert all(H(rows[n])==v for n,v in m.items())
 return len(m)
def old_actual(hd,e):
 p=hd/'old-original.zip';raw=p.read_bytes();assert len(raw)==20462 and H(raw)==OLD_SHA
 d=e/'old-members';d.mkdir()
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==33
  rows={i.filename:z.read(i) for i in z.infolist()}
  assert sha_manifest(rows)==32 and sha_manifest(rows,'focused/')==24
  lineage=json.loads(rows['lineage.json']);assert lineage['accepted']==BASE and lineage['accepted_tree']==BASE_TREE and lineage['test_only']==TEST and lineage['test_only_tree']==TEST_TREE and lineage['actual_helper']==OLD_HELPER and lineage['actual_helper_tree']==OLD_TREE
  assert lineage['current_dependency_closure_sha256']=='e8f511b6a41bb1cf26cbdc551c14e9bd4a21ff4acbd69decabc1c1c0a39884f0'
  expected={n:0 for n in ('lineage.exit','versions.exit','focused.exit','focused/guard.exit')}
  expected.update({f'focused/{ph}-{s}.exit':101 if s=='desired' else 0 for ph in ('debug','release') for s in ('legacy','desired',*[f'prior-{n}' for n in ('r73_offcenter_impulse_legacy','r73_offcenter_impulse_desired','r73_impulse_linear_supplement')])})
  assert {n:int(b) for n,b in rows.items() if n.endswith('.exit')}==expected
  for i in z.infolist():
   n=i.filename;q=pathlib.PurePosixPath(n);assert not q.is_absolute() and '..' not in q.parts and not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16)
   dst=d/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(rows[n])
 out=e/'old-guard-replay.json';scope=d/'focused'
 assert H((scope/'guard.json').read_bytes())==OLD_GUARD
 subprocess.run(['python3','-B',str(hd/'verify-r74-mesh-sweep.py'),'--phase','old','--dir',str(scope),'--out',str(out)],check=True)
 assert out.read_bytes()==(scope/'guard.json').read_bytes()
 return scope
def map_doc(n,repo,product,maps,shifts):
 m=re.fullmatch(r'(.+?[.]rs)( - .*?[(]line )([0-9]+)([)].*)',n)
 if not m:return n
 path=m[1];line=int(m[3])
 if path not in maps:
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],('unverified prior doc anchor',n)
 prev=maps[path][line]
 if prev!=line:shifts.append({'source':path,'current_line':line,'prior_line':prev})
 return m[1]+m[2]+str(prev)+m[4]
def joined(repo,helper,hd,e):
 lineage=inputs(repo,helper,hd);assert json.loads((e/'lineage.json').read_bytes())==lineage
 for n in ('lineage','versions','fmt','clippy','focused','full-debug','full-release'):assert (e/(n+'.exit')).read_bytes()==b'0\n',n
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 old=old_actual(hd,e);new=e/'focused';replay=e/'corrected-guard-replay.json'
 assert (new/'guard.exit').read_bytes()==b'0\n'
 subprocess.run(['python3','-B',str(hd/'verify-r74-mesh-sweep.py'),'--phase','corrected','--dir',str(new),'--out',str(replay)],check=True)
 assert replay.read_bytes()==(new/'guard.json').read_bytes()
 assert (old/'analytic.json').read_bytes()==(new/'analytic.json').read_bytes() and H((new/'analytic.json').read_bytes())==ANALYTIC
 model=e/'analytic-replay.json'
 subprocess.run(['python3','-B',str(hd/'mesh-sweep-oracle.py'),'--out',str(model)],check=True)
 assert model.read_bytes()==(new/'analytic.json').read_bytes()
 oldg=json.loads((old/'guard.json').read_bytes());newg=json.loads((new/'guard.json').read_bytes())
 inv=runpy.run_path(str(hd/'physics-inventory.py'))
 prior=inv['prior'](hd/'prior-full-native-original.zip');assert json.loads((hd/'prior-physics-actual.json').read_bytes())==prior
 profiles={}
 for ph in ('debug','release'):
  raw=(e/f'full-{ph}.log').read_bytes();groups=inv['parse'](raw,focused=True);assert inv['totals'](groups)==(301,0,5,64)
  added={g['source']:g for g in groups if g['source'] in NEW};assert set(added)==set(NEW)
  for name,wanted in NEW.items():
   g=added[name];assert g['passed']==len(wanted) and g['ignored']==0 and set(map(tuple,g['named']))=={(n,'ok') for n in wanted}
  kept=[];maps={};shifts=[]
  for g in groups:
   if g['source'] in NEW:continue
   q=dict(g)
   if q['source'].startswith('Doc-tests '):q['named']=sorted([[map_doc(n,repo,lineage['product'],maps,shifts),v] for n,v in q['named']])
   kept.append(q)
  assert inv['totals'](kept)==(295,0,5,62) and inv['canonical'](kept)==PRIOR_CANONICAL
  assert sorted(kept,key=lambda g:g['source'])==prior['profiles'][ph]['groups']
  op=oldg['profiles'][ph];np=newg['profiles'][ph]
  assert op['legacy']['marker_rows']==np['legacy']['marker_rows'] and op['legacy']['named_tests']==np['legacy']['named_tests']
  assert op['legacy']['marker_sha256_sorted_no_terminal_lf']==np['legacy']['marker_sha256_sorted_no_terminal_lf']==LEGACY_MARKERS
  assert op['legacy']['passed']==np['legacy']['passed']==2 and op['legacy']['markers']==np['legacy']['markers']==28
  assert op['desired']['actual_exit']==101 and op['desired']['sole_error']=='E0599' and not op['desired']['desired_runtime_executed']
  assert np['desired']['actual_exit']==0 and np['desired']['passed']==4 and np['desired']['markers']==29 and np['desired']['marker_sha256_sorted_no_terminal_lf']==DESIRED_MARKERS
  assert set(op['retained_R73'])==set(np['retained_R73'])
  for target in op['retained_R73']:
   a=op['retained_R73'][target];b=np['retained_R73'][target]
   for key in ('marker_rows','named_tests','marker_sha256_sorted_no_terminal_lf','passed','markers'):assert a[key]==b[key]
  profiles[ph]={'full_tests':301,'failed':0,'ignored':5,'full_groups':64,'full_named_sha256':inv['canonical'](groups),'full_raw_sha256':H(raw),'prior_tests':295,'prior_ignored':5,'prior_groups':62,'prior_named_sha256':inv['canonical'](kept),'verified_doc_source_shifts':shifts,'legacy_tests':2,'legacy_exact_markers':28,'legacy_marker_sha256':LEGACY_MARKERS,'desired_tests':4,'old_absent_method_compile_red':True,'desired_markers':29,'desired_marker_sha256':DESIRED_MARKERS,'retained_R73_tests':9,'retained_R73_markers':18}
 assert profiles['debug']['full_named_sha256']==profiles['release']['full_named_sha256']
 return {'classification':'R74_actual_corrected_closed_mesh_surface_sweep_and_retained_physics_PASS','source':lineage,'prior_actual':{'artifact':prior['artifact'],'sha256':prior['original_sha256'],'physics_named_sha256':PRIOR_CANONICAL},'old_actual':{'artifact':17935778419,'sha256':OLD_SHA,'guard_sha256':OLD_GUARD,'guard_replayed_byte_identical':True},'current_guard_sha256':H((new/'guard.json').read_bytes()),'analytic_sha256':ANALYTIC,'profiles':profiles,'strict':{n:{'exit':0,'raw_sha256':H((e/(n+'.log')).read_bytes())} for n in ('fmt','clippy')},'scope':'Actual two-profile additive closed static swept sphere against admitted mesh triangle surfaces, exact old healthy and R73 controls. No solver, TOI, CCD, solid interior, exact arbitrary transform, hardware or timing claim.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--product');p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--evidence',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':
  assert a.product and not a.helper and not a.helper_dir and not a.evidence;result=bind(a.repo,a.product)
 else:
  assert a.helper and a.helper_dir and a.evidence and not a.product
  result=inputs(a.repo,a.helper,a.helper_dir) if a.phase=='inputs' else joined(a.repo,a.helper,a.helper_dir,a.evidence)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
