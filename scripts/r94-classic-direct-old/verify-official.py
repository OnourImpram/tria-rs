#!/usr/bin/env python3
"""Six pinned official Three.js r188 classic direct source modules; no provider."""
import hashlib,io,json,pathlib,sys,tarfile
P=pathlib.Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
e=json.loads((P/'official-source.json').read_bytes());b=pathlib.Path(sys.argv[1]).read_bytes()
assert pin(b)==e['tar']=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
prefix='package/src/renderers/shaders/ShaderChunk/'
tokens={
 prefix+'lights_phong_pars_fragment.glsl.js':('BRDF_Lambert','BRDF_BlinnPhong','specularStrength'),
 prefix+'bsdfs.glsl.js':('D_BlinnPhong','G_BlinnPhong_Implicit','F_Schlick','BRDF_BlinnPhong'),
 prefix+'lights_lambert_pars_fragment.glsl.js':('BRDF_Lambert','RE_Direct','RE_IndirectDiffuse'),
 prefix+'common.glsl.js':('BRDF_Lambert','F_Schlick','exp2','RECIPROCAL_PI'),
 prefix+'lights_phong_fragment.glsl.js':('specularColor','specularStrength','shininess'),
 'package/src/materials/MeshPhongMaterial.js':('MeshPhongMaterial','shininess','specular'),
}
assert set(tokens)==set(e['modules'])and len(tokens)==6
out={}
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
 assert len(t.getnames())==len(set(t.getnames()))
 for n,ts in tokens.items():
  row=t.getmember(n);assert row.isfile();raw=t.extractfile(row).read()
  assert pin(raw)==e['modules'][n]and all(s in raw.decode()for s in ts),n;out[n]=pin(raw)
print(json.dumps({'tar':pin(b),'modules':out},sort_keys=True,separators=(',',':')))
