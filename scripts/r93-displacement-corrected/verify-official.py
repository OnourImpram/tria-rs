#!/usr/bin/env python3
"""Observe six exact current r188 displacement source files, no external fetch."""
import hashlib,io,json,pathlib,sys,tarfile
P=pathlib.Path('scripts/r93-displacement-corrected')
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
e=json.loads((P/'official-source.json').read_bytes())
b=pathlib.Path(sys.argv[1]).read_bytes()
assert pair(b)==e['tar']=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
tokens={
 'package/src/renderers/shaders/ShaderChunk/displacementmap_vertex.glsl.js':('normalize( objectNormal )','texture2D( displacementMap, vDisplacementMapUv ).x','displacementScale','displacementBias'),
 'package/src/renderers/shaders/ShaderChunk/displacementmap_pars_vertex.glsl.js':('uniform sampler2D displacementMap','uniform float displacementScale','uniform float displacementBias'),
 'package/src/renderers/shaders/ShaderChunk/uv_vertex.glsl.js':('displacementMapTransform','vDisplacementMapUv'),
 'package/src/materials/MeshStandardMaterial.js':('displacementMap','displacementScale','displacementBias','normal map'),
 'package/src/renderers/shaders/ShaderLib/meshphysical.glsl.js':('#include <displacementmap_pars_vertex>','#include <displacementmap_vertex>'),
 'package/src/renderers/webgl/WebGLMaterials.js':('displacementMap','displacementScale','displacementBias'),
}
assert set(tokens)==set(e['modules']) and len(tokens)==6
out={}
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
 assert len(t.getnames())==len(set(t.getnames()))
 for n,ts in tokens.items():
  m=t.getmember(n);assert m.isfile()
  raw=t.extractfile(m).read()
  assert pair(raw)==e['modules'][n] and all(s in raw.decode() for s in ts),n
  out[n]=pair(raw)
print(json.dumps({'tar':pair(b),'modules':out},sort_keys=True,separators=(',',':')))
