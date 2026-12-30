"""Independently authored, unanimated static GLB group+child and unrelated peer."""
import json,struct,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
p=[(-.375,-.375,0),(.375,-.375,0),(0,.5,0)]
bin=b''.join(struct.pack('<3f',*v)for v in p)+struct.pack('<9f',0,0,1,0,0,1,0,0,1)+struct.pack('<3H',0,1,2)
assert len(bin)==78
j=dict(asset={'version':'2.0','generator':'Tria R100 independently authored redo-selection witness'},scene=0,scenes=[{'nodes':[0,2]}],
       nodes=[{'name':'R100Branch','children':[1],'translation':[-.625,0,0]},{'name':'R100Child','mesh':0},{'name':'R100Peer','mesh':1,'translation':[.625,0,0]}],
       meshes=[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'indices':2,'material':k}]}for k in range(2)],
       materials=[{'name':'R100ChildStandard','pbrMetallicRoughness':{'baseColorFactor':[.75,.25,.125,1],'metallicFactor':0,'roughnessFactor':.70}},
                  {'name':'R100PeerStandard','pbrMetallicRoughness':{'baseColorFactor':[.125,.25,.75,1],'metallicFactor':0,'roughnessFactor':.75}}],
       buffers=[{'byteLength':78}],bufferViews=[{'buffer':0,'byteOffset':0,'byteLength':36,'target':34962},{'buffer':0,'byteOffset':36,'byteLength':36,'target':34962},{'buffer':0,'byteOffset':72,'byteLength':6,'target':34963}],
       accessors=[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3','min':[-.375,-.375,0],'max':[.375,.5,0]},{'bufferView':1,'componentType':5126,'count':3,'type':'VEC3'},{'bufferView':2,'componentType':5123,'count':3,'type':'SCALAR'}])
js=json.dumps(j,separators=(',',':'),ensure_ascii=True).encode()
js+=b' '*(-len(js)%4);bin+=b'\0'*(-len(bin)%4)
wire=struct.pack('<4sII',b'glTF',2,28+len(js)+len(bin))+struct.pack('<II',len(js),0x4e4f534a)+js+struct.pack('<II',len(bin),0x004e4942)+bin
(root/'fixture.glb').write_bytes(wire)
(root/'fixture.sha256').write_text(hashlib.sha256(wire).hexdigest()+'  fixture.glb\n')
print(len(wire),hashlib.sha256(wire).hexdigest())
