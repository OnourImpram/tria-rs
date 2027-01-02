#!/usr/bin/env python3
"""Pure verifier of frozen R115 visible-map test actual raw results."""
import hashlib,json,re,sys
from pathlib import Path
phase,directory=sys.argv[1:]
assert phase in ('old','new')
root=Path(directory); raw=root/'raw'
stdout=(root/'stdout').read_text(); stderr=(root/'stderr').read_text(); code=(root/'exit').read_text()
name='r115_visible_custom_maps_do_not_upload_unused_decoded_slots'
sentinel='R115_VISIBLE_CUSTOM_UNUSED_MAP_RESIDENCY'
modes=(('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1))
targets=('custom_cold','custom_warm','ordinary_reveal','shared_custom_first','shared_warm','shared_ordinary_first','outline_custom')
old=[[1,5,1,5],[0,0,1,5],[0,0,1,5],[1,5,1,5],[0,0,1,5],[1,5,1,5],[1,5,1,5]]
new=[[1,1,1,1],[0,0,1,1],[0,4,1,5],[1,2,1,2],[0,0,1,2],[1,2,1,2],[1,1,1,1]]
cases=('reference','ordinary_reference','custom_cold','custom_warm','ordinary_reveal','ordinary_warm','custom_resident','shared_reference','shared_custom_first','shared_warm','shared_ordinary_first','outline_reference','outline_custom','compressed_cold','compressed_warm','recovery0','recovery1','recovery2','recovery3')
baked=('baked_first','baked_preserved_promotion','baked_warm')
healthy={'reference':[1,1,1,1],'ordinary_reference':[1,5,1,5],'ordinary_warm':[0,0,1,5],'custom_resident':[0,0,1,5],'shared_reference':[1,2,1,2],'outline_reference':[1,1,1,1],'compressed_cold':[1,2,1,2],'compressed_warm':[0,0,1,2],**{f'recovery{i}':[0,0,1,1] for i in range(4)},'baked_first':[1,1,1,1],'baked_preserved_promotion':[0,2,1,2],'baked_warm':[0,0,1,2]}
refs={'custom_cold':'reference','custom_warm':'reference','ordinary_reveal':'ordinary_reference','ordinary_warm':'ordinary_reference','custom_resident':'reference','shared_custom_first':'shared_reference','shared_warm':'shared_reference','shared_ordinary_first':'shared_reference','outline_custom':'outline_reference','compressed_cold':'reference','compressed_warm':'reference',**{f'recovery{i}':'reference' for i in range(4)},'baked_preserved_promotion':'reference','baked_warm':'reference'}
assert code==('101\n' if phase=='old' else '0\n')
assert re.findall(r'(?m)^running (\d+) tests?$',stdout)==['1']
assert len(re.findall(fr'(?m)^test {name} \.\.\. ',stdout))==1
assert len(re.findall(r'(?m)^test result:',stdout))==1
assert not re.search(r'(?m)^error(?:\[[^\]]+\])?: (?!test failed)',stderr)
if phase=='old':
 assert 'test result: FAILED. 0 passed; 1 failed; 0 ignored;' in stdout
 assert re.findall(r"(?m)^thread '([^']+)'(?: \(\d+\))? panicked at ",stderr)==[name]
 assert stderr.count(sentinel)==1
 assert re.findall(r'(?m)^\s*left: (.+)$',stderr)==[str([old]*3)]
 assert re.findall(r'(?m)^\s*right: (.+)$',stderr)==[str([new]*3)]
else:
 assert 'test result: ok. 1 passed; 0 failed; 0 ignored;' in stdout and sentinel not in stderr and 'panicked at' not in stderr
markers=re.findall(r'R115_VISIBLE_CUSTOM_(?:ADAPTER|ROW|EXTENT|TERMINAL) [^\r\n]+',stdout)
assert len(markers)==79
expected_files={f'{mode}-{case}.rgba' for mode,_,_ in modes for case in cases+(baked if mode!='tier1' else ())}
assert len(expected_files)==63 and {x.name for x in raw.iterdir()}==expected_files
assert all(x.is_file() and not x.is_symlink() for x in raw.iterdir())
sha=lambda b:hashlib.sha256(b).hexdigest()
def fnv(b):
 h=0xcbf29ce484222325
 for x in b:h=((h^x)*0x100000001b3)&0xffffffffffffffff
 return f'{h:016x}'
it=iter(markers);inventory={};rows_by_mode=[]
for mode,tier,samples in modes:
 adapter=next(it)
 assert adapter.startswith(f'R115_VISIBLE_CUSTOM_ADAPTER mode={mode} tier={tier} samples={samples} AdapterInfo {{') and 'name: "llvmpipe' in adapter and 'device_type: Cpu' in adapter and 'backend: Vulkan' in adapter
 row_cases=cases+(baked if mode!='tier1' else ())
 bank={};rows={};extents=[]
 for case in row_cases:
  if case.startswith('recovery'):
   i=int(case[-1]); m=re.fullmatch(fr'R115_VISIBLE_CUSTOM_EXTENT mode={mode} slot={i} width=(\d+) height=1 max=(\d+) typed=true',next(it))
   assert m and int(m[1])==int(m[2])+1;extents.append([i,int(m[1]),1,int(m[2])])
  m=re.fullmatch(fr'R115_VISIBLE_CUSTOM_ROW mode={mode} case={case} mesh=(\d+) texture=(\d+) resident_mesh=(\d+) resident_texture=(\d+) instances=(\d+) triangles=(\d+) color=(\d+) shadow=(\d+) pipeline=(\d+) fnv=([0-9a-f]{{16}})',next(it))
  assert m
  n=f'{mode}-{case}.rgba';b=(raw/n).read_bytes();assert len(b)==96*96*4 and fnv(b)==m[10]
  bank[case]=b;inventory[n]=sha(b)
  row=rows[case]={'resource':list(map(int,m.groups()[:4])),'draws':list(map(int,m.groups()[4:8])),'pipeline':int(m[9]),'fnv':m[10]}
  assert row['resource']==((old if phase=='old' else new)[targets.index(case)] if case in targets else healthy[case])
  assert row['pipeline']==int(case not in ('ordinary_reference','baked_first'))
  if case in refs:
   ref=refs[case];assert bank[case]==bank[ref] and row['draws']==rows[ref]['draws']
 assert any(bank['reference'][i:i+4]==bytes([255,0,0,255]) for i in range(0,len(bank['reference']),4))
 assert rows['reference']['draws']==[1,2,1,0]
 assert rows['ordinary_reference']['draws']==[1,2,1,0]
 assert rows['shared_reference']['draws']==[2,4,2,0]
 for case in ('ordinary_reference','shared_reference','outline_reference'):assert bank[case]!=bank['reference']
 assert len(extents)==4 and all(x[1:]==extents[0][1:] for x in extents)
 rows_by_mode.append({'mode':mode,'tier':tier,'samples':samples,'adapter':adapter,'rows':rows,'typedExtents':extents})
assert next(it)=='R115_VISIBLE_CUSTOM_TERMINAL modes=3 target_rows=21' and list(it)==[]
print(json.dumps({'schema':'tria-r115-visible-custom-unused-maps-v1','phase':phase,'exit':int(code),'nativeSoftwareOnly':True,'targetRows':21,'raw':inventory,'modes':rows_by_mode,'stdoutSha256':sha((root/'stdout').read_bytes()),'stderrSha256':sha((root/'stderr').read_bytes())},sort_keys=True))
