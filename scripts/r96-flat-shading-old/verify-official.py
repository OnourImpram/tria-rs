"""Independent exact official source bytes and flat versus smooth normal source, no provider."""
import hashlib,io,json,pathlib,sys,tarfile
P=pathlib.Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
e=json.loads((P/'official-source.json').read_bytes());b=pathlib.Path(sys.argv[1]).read_bytes()
assert pin(b)=={k:e['tar'][k]for k in ('bytes','sha256')}=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
prefix='package/src/'
tokens={'materials/MeshNormalMaterial.js': ('this.flatShading = false;', 'this.flatShading = source.flatShading;'), 'materials/MeshStandardMaterial.js': ('this.flatShading = false;', 'this.flatShading = source.flatShading;'), 'renderers/shaders/ShaderChunk/normal_fragment_begin.glsl.js': ('#ifdef FLAT_SHADED', 'vec3 fdx = dFdx( vViewPosition );', 'vec3 fdy = dFdy( vViewPosition );', 'vec3 normal = normalize( cross( fdx, fdy ) );', 'vec3 normal = normalize( vNormal );'), 'renderers/shaders/ShaderChunk/normal_pars_fragment.glsl.js': ('#ifndef FLAT_SHADED', 'varying vec3 vNormal;'), 'renderers/shaders/ShaderChunk/normal_vertex.glsl.js': ('#ifndef FLAT_SHADED', 'vNormal = normalize( transformedNormal );'), 'renderers/shaders/ShaderLib/meshnormal.glsl.js': ('defined( FLAT_SHADED )', 'vViewPosition = - mvPosition.xyz;', '#include <normal_fragment_begin>'), 'renderers/webgl/WebGLProgram.js': ("parameters.flatShading ? '#define FLAT_SHADED'", 'parameters.vertexNormals'), 'renderers/webgl/WebGLPrograms.js': ('flatShading: material.wireframe === false && (', 'material.flatShading === true', 'geometry.attributes.normal === undefined')}
assert {prefix+n for n in tokens}==set(e['modules'])and len(tokens)==8
out={}
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
 assert len(t.getnames())==len(set(t.getnames()))
 for n,ts in tokens.items():
  p=prefix+n;m=t.getmember(p);assert m.isfile();raw=t.extractfile(m).read();s=raw.decode()
  assert pin(raw)==e['modules'][p] and all(q in s for q in ts),p
  out[p]=pin(raw)
print(json.dumps({'tar':pin(b),'modules':out},sort_keys=True,separators=(',',':')))
