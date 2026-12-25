from pathlib import Path
from zipfile import ZipFile
from PIL import Image
import hashlib,json,tarfile,io
here=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1((f'blob {len(b)}\0').encode()+b).hexdigest()
def data(p):return (here/p).read_bytes()
def j(p):return json.loads(data(p))
pre=j('preflight.json')
provider=j('provider.json')
a=provider['artifact']
assert a['id']==17835914286 and a['name']=='r43-fresh-web' and a['workflow_run']['id']==51754729057
assert a['workflow_run']['head_sha']==pre['producer_checkout']=='c4ebebed0e3bc7630bcf44eb72c6e53a69d2954e'
assert provider['job']['id']==159995603257 and provider['job']['conclusion']=='success'
outer=data('fresh-r43.zip')
assert (len(outer),sha(outer))==(a['size_in_bytes'],a['digest'].split(':',1)[1])==(4782365,'0e8d314bc40fa1f20ef161a248418ae37b2449afd8582cbdc9678b8d0864f513')
model=data('AlphaBlendModeTest.glb')
assert (len(model),sha(model),blob(model))==(2978812,'37c3577d143071b42dd46e9d942b157837eb25c6340112171d7faecaa987b14e','f2483d76fa9c97af61a1c2c5b4f7ce548afcf60b')
script=data('consumer/alpha-blend-mode-cpu.mjs')
assert (sha(script),blob(script))==('ab4522dd8eac6f2a88fe5e5068d7eecbf78626ad754a5b5c012b92afaf7dcf74','8e7f4924a032397afd5b26bd6e94c7802872b378')
with ZipFile(io.BytesIO(outer)) as z:
 names=z.namelist()
 assert len(names)==len(set(names))==18 and z.testzip() is None
 prefix='dist/r43-fresh-web/'
 b=z.read(prefix+'npm/tria-rs-web-1.0.0.tgz')
 assert b==data('tria-rs-web-1.0.0.tgz') and (len(b),sha(b))==(2449685,'aac5ba24ad32fdd01096f6f0a9f869f0d2d37dc86e37e8c4a92d4c03a9e11eb6')
 report=json.loads(z.read(prefix+'npm/web-package-report.json'))
 assert report==j('package-report.json')
 assert report['archiveSha256']==sha(b) and report['archiveBytes']==len(b)
 bind=z.read('packages/tria-web/wasm/BUILD_BINDING.json'); stamp=z.read('packages/tria-web/wasm/SOURCES.sha256')
 assert blob(bind)=='ff677cfbc4a617eaf1cc9294420cb27b6321838d'
 assert blob(stamp)=='428e2ed203f4595c4cc99e75b13ca9f6160f6ce7'
 binding=json.loads(bind)
 assert len(binding['inputs']['files'])==209 and len(binding['outputs'])==11
 assert binding['inputs']['sha256']=='c93023b1ed88d173a283bfea5e30dde985fcb31bd3ce3968282f2523e296a120'
 stamp_lines=dict(line.split('  ',1)[::-1] for line in stamp.decode().splitlines())
 assert stamp_lines=={**binding['inputs']['files'],**binding['outputs']}
 root=here/'consumer/node_modules/@tria-rs/web'
 installed={str(f.relative_to(root)) for f in root.rglob('*') if f.is_file()}
 exp={x['path']:x for x in report['files']}
 assert len(installed)==65 and installed==set(exp)
 with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as t:
  members=t.getmembers()
  assert len(members)==65 and {x.name[len('package/'):] for x in members}==installed
  for m in members:
   assert m.isfile() and m.name.startswith('package/') and '..' not in Path(m.name).parts
   f=m.name[len('package/'):]
   raw=t.extractfile(m).read()
   assert raw==(root/f).read_bytes()
   assert len(raw)==exp[f]['bytes'] and sha(raw)==exp[f]['sha256']
  for p,h in binding['outputs'].items():
   f=p.removeprefix('packages/tria-web/')
   assert sha((root/f).read_bytes())==h
  assert bind==(root/'wasm/BUILD_BINDING.json').read_bytes() and stamp==(root/'wasm/SOURCES.sha256').read_bytes()
assert data('actual-render.exit').strip()==b'0'
receipt=j('actual-output/receipt.json')
assert j('actual-render.log')==receipt
inspect=j('inspect-only.json')
for k,v in inspect.items(): assert receipt[k]==v
assert receipt['backend']=='cpu' and receipt['officialComparison'] is False and receipt['visualMismatchDeclared'] is True
assert receipt['wasmSha256']==binding['outputs']['packages/tria-web/wasm/tria_wasm_gpu_bg.wasm']
assert receipt['geometry']==dict(nodes=9,meshes=9,materials=6,vertices=137,indices=183,triangles=61,images=4)
assert receipt['telemetry']['triangles']==61 and receipt['telemetry']['draws']==9 and receipt['telemetry']['nodes']==10
assert receipt['scenario']['physical']==[2048,1024] and receipt['scenario']['upstreamLighting']=='environments/lightroom_14b.hdr'
assert receipt['clear']==[0,0,0,0] and 'NOT lightroom_14b.hdr' in receipt['actualEnvironment']
assert [s['color'][3] for s in inspect['alphaTexture']['probes']]==[29,95,161,227]
assert inspect['alphaTexture']['rgbaSha256']=='f472d6ed8de13d4b9b6a147aadcb0e218b7077169397da773eece5ed6fb56758'
actual={}
for observed,expected in zip(receipt['isolatedAlpha'],inspect['expected'],strict=True):
 assert expected['name']==observed['name']
 got=[]
 for s,e in zip(observed['samples'],expected['tests'],strict=True):
  assert s['v']==e['v'] and s['xy']==e['screen'] and s['expectedAlpha']==e['alpha']
  assert abs(s['rgba'][3]-e['alpha'])<=(4 if expected['mode']=='BLEND' else 0)
  got.append(s['rgba'][3])
 actual[observed['name']]=got
assert actual=={'TestOpaque':[255,255,255,255],'TestBlend':[29,94,161,226],'TestCutoff25':[0,255,255,255],'TestCutoffDefault':[0,0,255,255],'TestCutoff75':[0,0,0,255]}
images={}
for label,row in receipt['images'].items():
 p=here/'actual-output'/row['name']
 assert sha(p.read_bytes())==row['sha256']
 with Image.open(p) as im:
  assert im.mode=='RGBA' and im.size==(2048,1024)
  raw=im.tobytes()
  assert sha(raw)==row['rgbaSha256']
  covered=sum(v>0 for v in raw[3::4])
  assert 0<covered<2048*1024 and im.getpixel((0,0))==(0,0,0,0)
  if label=='full':assert covered==receipt['coveredPixels']==821680
  else:
   for check in receipt['opaqueRgb']:
    assert list(im.getpixel(tuple(check['xy'])))==check['rgba']==[223,229,71,255]
  images[label]={'filename':row['name'],'bytes':p.stat().st_size,'sha256':row['sha256'],'rgbaSha256':row['rgbaSha256'],'coveredPixels':covered,'size':list(im.size),'corner':list(im.getpixel((0,0))),'git_blob':blob(p.read_bytes())}
out={'actual_render_exit':0,'backend':'cpu','actual_model_provenance':{'source':'KhronosGroup/glTF-Sample-Assets','commit':'e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea','source_path':'Models/AlphaBlendModeTest/glTF-Binary/AlphaBlendModeTest.glb','bytes':len(model),'sha256':sha(model),'git_blob':blob(model),'attribution':'Alpha Blend Mode Test, Ed Mackey, © 2018 Analytical Graphics, Inc.','license':'CC-BY-4.0','license_url':'https://creativecommons.org/licenses/by/4.0/legalcode'},'producer':{'artifact_id':a['id'],'run_id':51754729057,'job_id':159995603257,'helper_head':pre['producer_checkout'],'archive_sha256':sha(outer),'archive_bytes':len(outer),'tar_bytes':len(b),'tar_sha256':sha(b),'tar_members':65,'installed_member_checks_after_render':65,'binding_inputs':209,'binding_outputs':11,'binding_blob_matching_exact_final_ref':blob(bind),'stamp_blob_matching_exact_final_ref':blob(stamp),'wasm_sha256':receipt['wasmSha256']},'script':{'sha256':sha(script),'git_blob_matching_exact_final_ref':blob(script),'final_pr_head':pre['final_pr_head']},'receipt_sha256':sha(data('actual-output/receipt.json')),'inspect_only_sha256':sha(data('inspect-only.json')),'full_coverage':receipt['coveredPixels'],'isolated_alpha_probes':actual,'max_blend_alpha_deviation':1,'opaque_rgb_probes':receipt['opaqueRgb'],'images':images,'no_official_hdr_comparison':True,'no_hardware_or_browser_claim':True}
(here/'independent-audit.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
