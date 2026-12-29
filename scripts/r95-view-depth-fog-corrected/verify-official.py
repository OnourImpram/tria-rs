"""Independent exact official source bytes and fog order, no provider."""
import hashlib,io,json,pathlib,sys,tarfile
P=pathlib.Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
e=json.loads((P/'official-source.json').read_bytes());b=pathlib.Path(sys.argv[1]).read_bytes()
assert pin(b)==e['tar']=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
prefix='package/src/'
tokens={
 'renderers/shaders/ShaderChunk/fog_vertex.glsl.js':('vFogDepth = - mvPosition.z;',),
 'renderers/shaders/ShaderChunk/fog_fragment.glsl.js':('1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth )','smoothstep( fogNear, fogFar, vFogDepth )','gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor )'),
 'renderers/shaders/ShaderLib/meshbasic.glsl.js':('#include <colorspace_fragment>','#include <fog_fragment>'),
 'renderers/shaders/ShaderLib/meshphysical.glsl.js':('#include <colorspace_fragment>','#include <fog_fragment>'),
 'renderers/webgl/WebGLMaterials.js':('getUnlitUniformColorSpace( renderer )','fog.color.getRGB'),
 'renderers/shaders/UniformsUtils.js':('getUnlitUniformColorSpace','outputColorSpace','workingColorSpace'),
 'scenes/Fog.js':('class Fog','near','far'),
 'scenes/FogExp2.js':('class FogExp2','density'),
}
assert {prefix+n for n in tokens}==set(e['modules'])and len(tokens)==8
out={}
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
 assert len(t.getnames())==len(set(t.getnames()))
 for n,ts in tokens.items():
  p=prefix+n;m=t.getmember(p);assert m.isfile();raw=t.extractfile(m).read();s=raw.decode()
  assert pin(raw)==e['modules'][p] and all(q in s for q in ts),p
  if 'ShaderLib/'in n:assert s.index(ts[0])<s.index(ts[1])
  out[p]=pin(raw)
print(json.dumps({'tar':pin(b),'modules':out},sort_keys=True,separators=(',',':')))
