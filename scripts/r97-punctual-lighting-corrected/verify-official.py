#!/usr/bin/env python3
"""Pinned official Three.js r188 source comparator; no fetch or runtime."""
import hashlib,io,json,pathlib,sys,tarfile
P=pathlib.Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest();pin=lambda b:{'bytes':len(b),'sha256':H(b)}
e=json.loads((P/'official-source.json').read_bytes());b=pathlib.Path(sys.argv[1]).read_bytes()
assert e['schema']=='tria-r97-punctual-lighting-official-source-v1' and pin(b)==e['tar']=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
prefix='package/src/'
tokens={
 'renderers/shaders/ShaderChunk/lights_pars_begin.glsl.js':('1.0 / max( pow( lightDistance, decayExponent ), 0.01 )','if ( cutoffDistance > 0.0 )','pow2( saturate( 1.0 - pow4( lightDistance / cutoffDistance ) ) )','smoothstep( coneCosine, penumbraCosine, angleCosine )','getDistanceAttenuation( lightDistance, pointLight.distance, pointLight.decay )','getSpotAttenuation( spotLight.coneCos, spotLight.penumbraCos, angleCos )','getDistanceAttenuation( lightDistance, spotLight.distance, spotLight.decay )'),
 'renderers/shaders/ShaderChunk/lights_fragment_begin.glsl.js':('getPointLightInfo( pointLight, geometryPosition, directLight );','getSpotLightInfo( spotLight, geometryPosition, directLight );','RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );'),
 'lights/PointLight.js':('constructor( color, intensity, distance = 0, decay = 2 )','this.distance = distance;','this.decay = decay;'),
 'lights/SpotLight.js':('constructor( color, intensity, distance = 0, angle = Math.PI / 3, penumbra = 0, decay = 2 )','this.distance = distance;','this.decay = decay;'),
 'renderers/webgl/WebGLLights.js':('uniforms.coneCos = Math.cos( light.angle );','uniforms.penumbraCos = Math.cos( light.angle * ( 1 - light.penumbra ) );','uniforms.decay = light.decay;','uniforms.distance = light.distance;')}
assert {prefix+n for n in tokens}==set(e['modules'])
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
 assert len(t.getnames())==len(set(t.getnames()))
 pkg=t.getmember('package/package.json');assert pkg.isfile();p=json.loads(t.extractfile(pkg).read());assert p['name']=='three'and p['version']=='0.188.0'
 for n,ts in tokens.items():
  m=t.getmember(prefix+n);assert m.isfile();s=t.extractfile(m).read();assert pin(s)==e['modules'][prefix+n] and all(x in s.decode()for x in ts),n
print(json.dumps({'tar':e['tar'],'modules':e['modules']},sort_keys=True,separators=(',',':')))
