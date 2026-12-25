#!/usr/bin/env python3
# Independent read-only replay of the immutable R38 corrected native v2 archive.
import zipfile, hashlib, json, pathlib, io, contextlib, sys, re, stat
assert len(sys.argv)==2, 'usage: python3 -B physics-independent-audit.py r38-physics-corrected-v2.zip'
name=sys.argv[1]
z=zipfile.ZipFile(name)
sha=lambda b:hashlib.sha256(b).hexdigest()
outer=open(name,'rb').read()
assert len(outer)==155285 and sha(outer)=='4669efcb4a33fa22a1beef56cab930b2119a59d12333d77274af9e8ae4b814ee'
assert z.testzip() is None
files=z.namelist()
assert len(files)==37 and len(set(files))==37
assert all(not x.is_dir() and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG) and not x.filename.startswith('/') and '..' not in x.filename.split('/') for x in z.infolist())
manifest={}
for line in z.read('SHA256SUMS').decode().splitlines():
 h,n=line.split('  ./'); assert n not in manifest and sha(z.read(n))==h; manifest[n]=h
assert set(manifest)==set(files)-{'SHA256SUMS'} and len(manifest)==36
assert z.read('source.txt').decode().splitlines()==['882dfab31a610f8595dd8c2de1e0ffa260e5c1a9','8605fe8d0f5d2afa8c997d112e84ea794c008284','fa0494e225db41032e06999a5949accff0782a96','e66af97437ddb83e35fc9a648fbcd0d893b52cef','4aeeddb178cc1c1b6cec968cdfe0e7742b26b2e4']
assert z.read('launch-head.txt').decode().strip()=='882dfab31a610f8595dd8c2de1e0ffa260e5c1a9'
assert set(z.read('helper-paths.txt').decode().splitlines())=={'.github/workflows/ci.yml','.github/workflows/r38-corrected-native-combined-v2.yml'}
pins=[x.split('\t') for x in z.read('source-pins.tsv').decode().splitlines()]
assert len(pins)==123 and len({r[-1] for r in pins})==123
p={r[-1]:r[:-1] for r in pins}
assert p['crates/tria-physics/src/joint.rs']==['100644','610dd37fdebc2dba0cce34aab5dbce1e7705bec9','2dfd28444e683e1b695aecea51cdca3184ced3c840f6ceef5e9924094800c5b7','35455']
assert p['crates/tria-physics/tests/r38_distance_joint_zero_gap.rs']==['100644','c5be46c21cabd7de9275e99c79e9ae3a25cbf119','d1a4a3ef80e05f2780c2050a61725a954862eac07db04dbfa3a40293fae82723','16525']
prior=dict((f,b) for b,f in (r.split('\t') for r in z.read('physics-prior-git-pins.tsv').decode().splitlines()))
prior_sha=dict((f,h) for h,f in (r.split('  ') for r in z.read('physics-prior-source.sha256').decode().splitlines()))
assert len(prior)==len(prior_sha)==29 and set(prior)==set(prior_sha)
for f in set(p)&set(prior):
 assert prior[f]==p[f][1] and prior_sha[f]==p[f][2]
assert manifest['classifier.py']=='1a1596eca4e60ee873cf41db14fd997a8670db1998e08304f43c69bdf4305dcf'
exits=dict(x.split('\t') for x in z.read('exit-codes.tsv').decode().splitlines())
assert len(exits)==12 and all(z.read(k+'.exit').decode().strip()==v for k,v in exits.items())
assert all(v=='0' for k,v in exits.items())
# Replay archived exact classifier in memory against immutable ZIP, no temporary files.
writes={}
class ArchivePath:
 def __init__(self, name): self.name=str(name)
 def __truediv__(self, n): return ArchivePath(str(n))
 def read_text(self, **kw): return z.read(self.name).decode('utf-8',errors=kw.get('errors','strict'))
 def read_bytes(self): return z.read(self.name)
 def write_text(self, text, **kw):
  assert self.name not in writes; writes[self.name]=text.encode(); return len(text)
orig=pathlib.Path; argv=sys.argv; output=io.StringIO()
try:
 pathlib.Path=ArchivePath; sys.argv=['classifier.py','zip', 'fa0494e225db41032e06999a5949accff0782a96','e66af97437ddb83e35fc9a648fbcd0d893b52cef']
 with contextlib.redirect_stdout(output):
  exec(compile(z.read('classifier.py'),'<archived exact guard>','exec'),{'__name__':'__main__'})
finally:
 pathlib.Path=orig; sys.argv=argv
assert writes=={'classification.json':z.read('classification.json')} and output.getvalue().encode()==z.read('classification.log')==z.read('classification.json')
r=json.loads(writes['classification.json'])
assert r['all_runtime_green'] and r['strict_clippy_exit']==r['format_exit']==0
assert all(r[k] for k in r if k.startswith('same_r'))
for k,v in r['results'].items():
 assert v['passed_failed_ignored']==[234,0,5] and v['runtime_pass'] and not v['missing_or_nonpassing_named_controls']
 c=v['r38_distance_zero_gap_classification']
 assert c['verdict']=='no_gap' and c['rc']==0 and len(c['rows'])==152 and c['controls']==104 and c['candidates']==48 and not c['faults']
 assert v['r38_old_controls_sha256']=='0dcc1517168d9bf31632d8f121b9ad74ce2741a5ca9cb0d8c2f075c3ffdc532b'
 assert v['r38_stable_input_and_compatibility_sha256']=='02f5b6dc5d377cdb5fbab1d245f80c92448f9d8f7f0d5b52f0b9f42d7ec1ff21'
 assert len([row for row in c['rows'] if row['observed']=='restored'])==48
clippy=z.read('clippy.log').decode(); fmt=z.read('format.log').decode()
assert not re.search(r'^error(?:\[|:)',clippy,re.M) and 'Finished `dev` profile' in clippy
assert fmt=='' and sha(z.read('format.log'))=='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
runtime_digest=sha((json.dumps(r['results'],indent=2)+'\n').encode())
# Compare the entire replayed results object with the independently audited original v1 results digest.
assert runtime_digest=='a0c7653ab84c7af296534f10553dff6e29816eb8b0b91cc3e49343d04807b6cb'
row_hash=sha((json.dumps(r['results']['debug']['r38_distance_zero_gap_classification']['rows'],indent=2)+'\n').encode())
report={'provider_artifact':17811826250,'run':51692916523,'job':159795491284,'outer_bytes':len(outer),'outer_sha256':sha(outer),'members':len(files),'manifest_members_verified':len(manifest),'crc':True,'manifest_sha256':sha(z.read('SHA256SUMS')),'manifest':manifest,'source':r['source'],'tree':r['tree'],'helper':'882dfab31a610f8595dd8c2de1e0ffa260e5c1a9','helper_tree':'8605fe8d0f5d2afa8c997d112e84ea794c008284','source_pins':len(pins),'prior_anchors':len(prior),'exact_archive_replay':True,'classification_sha256':sha(z.read('classification.json')),'all_runtime_green':True,'profiles':{k:{'counts':v['passed_failed_ignored'],'rows':len(v['r38_distance_zero_gap_classification']['rows']),'controls':104,'candidates_restored':48,'old_controls_sha256':v['r38_old_controls_sha256'],'stable_inputs_sha256':v['r38_stable_input_and_compatibility_sha256']} for k,v in r['results'].items()},'all_r38_rows_sha256':row_hash,'exits':exits,'strict_clippy_exit':0,'format_exit':0,'v1_runtime_results_sha256':runtime_digest,'runtime_results_identical_to_v1':True,'scope':'Exact actual corrected formatted source strict native runtime green, all 12 commands RC0, full debug/release guarded compatibility. No general solver, browser, GPU or final package claim.'}
print(json.dumps(report,indent=2))
