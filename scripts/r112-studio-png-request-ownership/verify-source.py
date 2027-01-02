#!/usr/bin/env python3
"""Independent exact literal raw markers and OLD/NEW outcome."""
import hashlib,json,pathlib,sys
phase,source,tap,stderr,exitfile=sys.argv[1:];assert phase in ('old','new')
source,tap,stderr,exitfile=map(pathlib.Path,(source,tap,stderr,exitfile))
h=lambda b:hashlib.sha256(b).hexdigest()
b=source.read_bytes();lines=tap.read_text().splitlines();assert stderr.read_bytes()==b''
assert exitfile.read_text().strip()==('1' if phase=='old' else '0')
spans=[('scenes',b'const SCENES = [',b'// Exact scene-builder file'),('state',b'let t = 0, yaw =',b'const forcedCpu ='),('replacement',b'function resetCamera() {',b'function resetGpuCanvas() {'),('render',b'function renderFrame() {',b'function tick(now) {'),('shot-handler',b"$('shot').onclick =",b"$('play').onclick =")]
source_record={'sourceSha256':h(b),'segments':{}}
for n,a,z in spans:
 assert b.count(a)==b.count(z)==1 and b.index(a)<b.index(z)
 source_record['segments'][n]=h(b[b.index(a):b.index(z)])
if phase=='old':assert source_record['sourceSha256']=='079229b3542a9a4ee5e6cd0d53ef9da58b1d11350220673ed355684f5a544c47'
assert [json.loads(x.split('R112_STUDIO_PNG_SOURCE ',1)[1]) for x in lines if x.startswith('# R112_STUDIO_PNG_SOURCE ')]==[source_record]
names=['R112_REQUIRED pending PNG must not download the successful replacement Exhibit','R112_POSITIVE pending PNG survives same Exhibit skipped GPU draw exactly once','R112_POSITIVE rejected replacement preserves still-current PNG request','R112_POSITIVE already encoded old Exhibit PNG keeps correct original name','R112_POSITIVE diagnostic PNG remains available while gizmo captured']
assert lines[0]=='TAP version 13'
assert [x for x in lines if x.startswith('# Subtest: ')]==['# Subtest: '+n for n in names]
assert [x for x in lines if x.startswith(('ok ','not ok '))]==[('not ok ' if i==1 and phase=='old' else 'ok ')+str(i)+' - '+n for i,n in enumerate(names,1)]
for x in ['1..5','# tests 5','# suites 0','# pass '+('4' if phase=='old' else '5'),'# fail '+('1' if phase=='old' else '0'),'# cancelled 0','# skipped 0','# todo 0']:assert lines.count(x)==1
rows=[json.loads(x.split('R112_PNG_REQUEST ',1)[1]) for x in lines if x.startswith('# R112_PNG_REQUEST ')]
assert [r['label'] for r in rows]==['replacement']*3+['same-exhibit-retry','rejected-replacement','rejected-replacement','already-encoded','held-gizmo-diagnostic']
gallery='Tria-Studio-gltf-pbr-gallery.png';matrix='Tria-Studio-physical-pbr-matrix.png'
def output(filename,scene,serial):return {'filename':filename,'frame':{'scene':scene,'serial':serial}}
def encode(canvas,scene,serial):return {'canvas':canvas,'frame':{'scene':scene,'serial':serial}}
for r,route in zip(rows[:3],['cpu-before-render','gpu-skipped','same-preset-new-exhibit']):
 assert r['route']==route
 initial,rep,fresh=(r[k] for k in ('initial','replaced','fresh'));target=0 if route=='same-preset-new-exhibit' else 1;canvas='gpu' if route=='gpu-skipped' else 'cpu'
 assert initial['mode']==0 and initial['serial']==1 and initial['renderSerial']==1 and initial['encodes']==initial['downloads']==[]
 assert rep['mode']==fresh['mode']==target and rep['serial']==fresh['serial']==2 and rep['renderSerial']==2 and fresh['renderSerial']==3
 expected=output(gallery if target==0 else matrix,target,2);enc=encode(canvas,target,2)
 assert rep['downloads']==([expected] if phase=='old' else []) and rep['encodes']==([enc] if phase=='old' else [])
 assert fresh['downloads']==[expected]*(2 if phase=='old' else 1) and fresh['encodes']==[enc]*(2 if phase=='old' else 1)
 if route=='gpu-skipped':assert rep['draws']==[{'scene':0,'serial':1,'skipped':False},{'scene':0,'serial':1,'skipped':True},{'scene':1,'serial':2,'skipped':False}]
r=rows[3];assert r['before']['renderSerial']==r['skipped']['renderSerial']==1 and r['skipped']['dirty'] is True and r['skipped']['encodes']==[]
assert r['after']['downloads']==[output(gallery,0,1)] and r['after']['encodes']==[encode('gpu',0,1)] and r['after']['serial']==1
for r,cause in zip(rows[4:6],['busy','constructor']):
 assert r['cause']==cause and r['after']['serial']==1 and r['after']['mode']==0 and r['after']['downloads']==[output(gallery,0,1)] and r['after']['encodes']==[encode('cpu',0,1)]
assert rows[6]['after']['serial']==2 and rows[6]['after']['mode']==1 and rows[6]['after']['downloads']==[output(gallery,0,1)] and rows[6]['after']['encodes']==[encode('cpu',0,1)]
assert rows[7]['after']['gizmo']==7 and rows[7]['after']['downloads']==[output(gallery,0,1)] and rows[7]['after']['encodes']==[encode('cpu',0,1)]
print(json.dumps({'schema':'tria-r112-studio-png-controlled-v1','phase':phase,'source':source_record,'oldRed':1 if phase=='old' else 0,'fixed':1 if phase=='new' else 0,'targetRoutes':3,'healthyTests':4,'healthyRows':5,'rawMarkers':8,'tapBytes':tap.stat().st_size,'tapSHA256':h(tap.read_bytes()),'scope':'literal Studio source VM and native/canvas spies; not actual browser or GPU'},sort_keys=True,indent=2))
