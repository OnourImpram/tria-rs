#!/usr/bin/env python3
"""Pure actual R114 archived native output guard; no renderer invocation."""
import hashlib, json, re, sys
from pathlib import Path
phase, directory = sys.argv[1:]
assert phase in ('old','new')
root=Path(directory);raw=root/'raw';stdout=(root/'stdout').read_text();stderr=(root/'stderr').read_text();code=(root/'exit').read_text()
name='r114_offcamera_custom_casters_do_not_upload_unused_resources';sentinel='R114_CUSTOM_CASTER_UNUSED_RESIDENCY'
assert code==('101\n' if phase=='old' else '0\n')
assert re.findall(r'(?m)^running (\d+) tests?$',stdout)==['1']
assert len(re.findall(fr'(?m)^test {name} \.\.\. ',stdout))==1
assert len(re.findall(r'(?m)^test result:',stdout))==1
assert not re.search(r'(?m)^error(?:\[[^\]]+\])?: (?!test failed)',stderr)
modes=(('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1))
cases=('base','ordinary_shadow','visible_reference','hidden_cold','hidden_warm','reveal','reveal_warm','hidden_again','shared_cold','shared_warm','recovered')
new=[[1,0,1,0],[0,0,1,0],[1,1,2,1],[0,0,2,1],[0,0,2,1],[2,1,2,1],[0,0,2,1]]
old=[[17,16,17,16],[0,0,17,16],[0,0,17,16],[0,0,17,16],[0,0,17,16],[17,16,17,16],[0,0,17,16]]
if phase=='old':
 assert 'test result: FAILED. 0 passed; 1 failed; 0 ignored;' in stdout
 assert re.findall(r"(?m)^thread '([^']+)'(?: \(\d+\))? panicked at ",stderr)==[name]
 assert stderr.count(sentinel)==1
 assert re.findall(r'(?m)^\s*left: (.+)$',stderr)==[str([old]*3)]
 assert re.findall(r'(?m)^\s*right: (.+)$',stderr)==[str([new]*3)]
else:
 assert 'test result: ok. 1 passed; 0 failed; 0 ignored;' in stdout and sentinel not in stderr and 'panicked at' not in stderr
markers=re.findall(r'R114_CUSTOM_CASTER_(?:ADAPTER|ROW|EXTENT|TERMINAL) [^\r\n]+',stdout)
assert len(markers)==40
expected_files={f'{m}-{c}.rgba' for m,_,_ in modes for c in cases};assert {x.name for x in raw.iterdir()}==expected_files and all(x.is_file() and not x.is_symlink() for x in raw.iterdir())
sha=lambda b:hashlib.sha256(b).hexdigest()
def fnv(b):
 h=0xcbf29ce484222325
 for x in b:h=((h^x)*0x100000001b3)&0xffffffffffffffff
 return f'{h:016x}'
it=iter(markers);inventory={};mode_rows=[]
for mode,tier,samples in modes:
 adapter=next(it);assert adapter.startswith(f'R114_CUSTOM_CASTER_ADAPTER mode={mode} tier={tier} samples={samples} AdapterInfo {{') and 'name: "llvmpipe' in adapter and 'device_type: Cpu' in adapter and 'backend: Vulkan' in adapter
 bank={};rows={};extent=None
 for case in cases:
  if case=='recovered':
   m=re.fullmatch(fr'R114_CUSTOM_CASTER_EXTENT mode={mode} width=(\d+) height=1 max=(\d+) typed=true',next(it));assert m and int(m[1])==int(m[2])+1;extent=[int(m[1]),1,int(m[2])]
  m=re.fullmatch(fr'R114_CUSTOM_CASTER_ROW mode={mode} case={case} mesh=(\d+) texture=(\d+) resident_mesh=(\d+) resident_texture=(\d+) instances=(\d+) triangles=(\d+) color=(\d+) shadow=(\d+) pipeline=(\d+) fnv=([0-9a-f]{{16}})',next(it));assert m
  n=f'{mode}-{case}.rgba';b=(raw/n).read_bytes();assert len(b)==96*96*4 and fnv(b)==m[10];bank[case]=b;inventory[n]=sha(b);rows[case]={'resource':list(map(int,m.groups()[:4])),'draws':list(map(int,m.groups()[4:8])),'pipeline':int(m[9]),'fnv':m[10]}
 assert rows['base']['resource']==[1,0,1,0] and rows['base']['pipeline']==0 and any(bank['base'][i]>32 for i in range(0,len(bank['base']),4))
 assert rows['ordinary_shadow']['resource']==[2,0,2,0] and rows['ordinary_shadow']['pipeline']==0 and bank['ordinary_shadow']!=bank['base']
 assert rows['visible_reference']['resource']==[2,1,2,1] and rows['visible_reference']['pipeline']==1 and bank['visible_reference']!=bank['base'] and any(bank['visible_reference'][i:i+4]==bytes([255,0,0,255]) for i in range(0,len(bank['visible_reference']),4))
 for i,case in enumerate(cases[3:10]):
  ref='base' if case in ('hidden_cold','hidden_warm','hidden_again') else 'visible_reference'
  assert bank[case]==bank[ref] and rows[case]['draws']==rows[ref]['draws']
  assert rows[case]['pipeline']==int(case not in ('hidden_cold','hidden_warm'))
  assert rows[case]['resource']==(old if phase=='old' else new)[i]
 assert bank['recovered']==bank['base'] and rows['recovered']['draws']==rows['base']['draws']
 mode_rows.append({'mode':mode,'tier':tier,'samples':samples,'adapter':adapter,'rows':rows,'typedExtent':extent})
assert next(it)=='R114_CUSTOM_CASTER_TERMINAL modes=3 target_rows=21' and list(it)==[]
print(json.dumps({'schema':'tria-r114-custom-caster-residency-v1','phase':phase,'exit':int(code),'nativeSoftwareOnly':True,'targetRows':21,'raw':inventory,'modes':mode_rows,'stdoutSha256':sha((root/'stdout').read_bytes()),'stderrSha256':sha((root/'stderr').read_bytes())},sort_keys=True))
