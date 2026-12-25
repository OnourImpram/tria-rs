#!/usr/bin/env python3
# Independent read-only replay of the immutable R38 corrected native v1 archive.
import zipfile, hashlib, json, pathlib, io, contextlib, sys, re, stat
assert len(sys.argv)==2, 'usage: python3 -B physics-independent-audit.py r38-physics-corrected-v1.zip'
name=sys.argv[1]
z=zipfile.ZipFile(name)
sha=lambda b:hashlib.sha256(b).hexdigest()
outer=open(name,'rb').read()
assert len(outer)==157304 and sha(outer)=='36127f484b4bccd09a98c7b10a8ee2927d0f2552847a241e167f5dcead2d75dc'
assert z.testzip() is None
files=z.namelist()
assert len(files)==37 and len(set(files))==37
assert all(not x.is_dir() and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG) and not x.filename.startswith('/') and '..' not in x.filename.split('/') for x in z.infolist())
manifest={}
for line in z.read('SHA256SUMS').decode().splitlines():
 h,n=line.split('  ./'); assert n not in manifest and sha(z.read(n))==h; manifest[n]=h
assert set(manifest)==set(files)-{'SHA256SUMS'} and len(manifest)==36
assert z.read('source.txt').decode().splitlines()==['09945b38cd4ca1dcae987d48aa4de2ffaa9161ec','ba31a186fbf686c3179a8cc918fc6f64348e0c0e','3f913fea9976670fd13b852a7878028479404692','433332de689798823826556179551df83763f279','aa0923a9d8f5d80d64f1cc40fea6e1f4f9683ec2']
assert z.read('launch-head.txt').decode().strip()=='09945b38cd4ca1dcae987d48aa4de2ffaa9161ec'
assert set(z.read('helper-paths.txt').decode().splitlines())=={'.github/workflows/ci.yml','.github/workflows/r38-corrected-native-combined.yml'}
pins=[x.split('\t') for x in z.read('source-pins.tsv').decode().splitlines()]
assert len(pins)==113 and len({r[-1] for r in pins})==113
p={r[-1]:r[:-1] for r in pins}
assert p['crates/tria-physics/src/joint.rs']==['100644','31424612e4c90082378bfd607490b2aa590570d5','09f16a0a88b247e3d60ffc83151cf8ee9e57d9535ccb4f13e69d6bd44e14cca4','35450']
assert p['crates/tria-physics/tests/r38_distance_joint_zero_gap.rs']==['100644','41b0dd23e5417dc3bc7a86ea6f3814de3ba2e25c','8bc5d981b8c9eca443f450109d143d249cdf88d953aec0fdbdb2505e876ff7b3','16111']
prior=dict((f,b) for b,f in (r.split('\t') for r in z.read('physics-prior-git-pins.tsv').decode().splitlines()))
prior_sha=dict((f,h) for h,f in (r.split('  ') for r in z.read('physics-prior-source.sha256').decode().splitlines()))
assert len(prior)==len(prior_sha)==29 and set(prior)==set(prior_sha)
for f in set(p)&set(prior):
 assert prior[f]==p[f][1] and prior_sha[f]==p[f][2]
assert manifest['classifier.py']=='1a1596eca4e60ee873cf41db14fd997a8670db1998e08304f43c69bdf4305dcf'
exits=dict(x.split('\t') for x in z.read('exit-codes.tsv').decode().splitlines())
assert len(exits)==12 and all(z.read(k+'.exit').decode().strip()==v for k,v in exits.items())
assert all(v==('101' if k=='clippy' else '1' if k=='format' else '0') for k,v in exits.items())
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
 pathlib.Path=ArchivePath; sys.argv=['classifier.py','zip', '3f913fea9976670fd13b852a7878028479404692','433332de689798823826556179551df83763f279']
 with contextlib.redirect_stdout(output):
  exec(compile(z.read('classifier.py'),'<archived exact guard>','exec'),{'__name__':'__main__'})
finally:
 pathlib.Path=orig; sys.argv=argv
assert writes=={'classification.json':z.read('classification.json')} and output.getvalue().encode()==z.read('classification.log')==z.read('classification.json')
r=json.loads(writes['classification.json'])
assert r['all_runtime_green'] and r['strict_clippy_exit']==101 and r['format_exit']==1
assert all(r[k] for k in r if k.startswith('same_r'))
for k,v in r['results'].items():
 assert v['passed_failed_ignored']==[234,0,5] and v['runtime_pass'] and not v['missing_or_nonpassing_named_controls']
 c=v['r38_distance_zero_gap_classification']
 assert c['verdict']=='no_gap' and c['rc']==0 and len(c['rows'])==152 and c['controls']==104 and c['candidates']==48 and not c['faults']
 assert v['r38_old_controls_sha256']=='0dcc1517168d9bf31632d8f121b9ad74ce2741a5ca9cb0d8c2f075c3ffdc532b'
 assert v['r38_stable_input_and_compatibility_sha256']=='02f5b6dc5d377cdb5fbab1d245f80c92448f9d8f7f0d5b52f0b9f42d7ec1ff21'
 assert len([row for row in c['rows'] if row['observed']=='restored'])==48
clippy=z.read('clippy.log').decode(); fmt=z.read('format.log').decode()
assert len(re.findall('^error:',clippy,re.M))==2 and 'clippy::assertions-on-constants' in clippy and 'assert!(TINY > 0.0 && TINY < 1e-5);' in clippy
hunks=re.findall(r'^Diff in /home/runner/work/tria-rs/tria-rs/(.+):(\d+):$',fmt,re.M)
assert len(hunks)==16 and sum(f.endswith('src/joint.rs') for f,_ in hunks)==4 and sum(f.endswith('tests/r38_distance_joint_zero_gap.rs') for f,_ in hunks)==12
row_hash=sha((json.dumps(r['results']['debug']['r38_distance_zero_gap_classification']['rows'],indent=2)+'\n').encode())
report={'provider_artifact':17811059102,'run':51691670000,'job':159791337036,'outer_bytes':len(outer),'outer_sha256':sha(outer),'members':len(files),'manifest_members_verified':len(manifest),'crc':True,'manifest_sha256':sha(z.read('SHA256SUMS')),'manifest':manifest,'source':r['source'],'tree':r['tree'],'helper':'09945b38cd4ca1dcae987d48aa4de2ffaa9161ec','helper_tree':'ba31a186fbf686c3179a8cc918fc6f64348e0c0e','source_pins':len(pins),'prior_anchors':len(prior),'exact_archive_replay':True,'classification_sha256':sha(z.read('classification.json')),'all_runtime_green':True,'profiles':{k:{'counts':v['passed_failed_ignored'],'rows':len(v['r38_distance_zero_gap_classification']['rows']),'controls':104,'candidates_restored':48,'old_controls_sha256':v['r38_old_controls_sha256'],'stable_inputs_sha256':v['r38_stable_input_and_compatibility_sha256']} for k,v in r['results'].items()},'all_r38_rows_sha256':row_hash,'exits':exits,'strict_clippy_exit':101,'clippy_diagnostic':'assertions_on_constants test line373','format_exit':1,'fmt_hunks':hunks,'scope':'Raw actual runtime green, wrapper not green due sole test constant lint and test-only formatter hunks. No new source runtime inferred.'}
print(json.dumps(report,indent=2))
