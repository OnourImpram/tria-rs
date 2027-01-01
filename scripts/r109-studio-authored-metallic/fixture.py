#!/usr/bin/env python3
"""Deterministic independent GLB fixtures for authored metallic history."""
import argparse, json, pathlib, struct
POS=[(.5,0,0),(-.5,0,0),(0,.5,0),(0,-.5,0),(0,0,.5),(0,0,-.5)]
IND=[4,0,2,4,2,1,4,1,3,4,3,0,5,2,0,5,1,2,5,3,1,5,0,3]
def fixture(animated=False):
    b=struct.pack('<36f24H',*[v for p in POS for v in p],*[2*v for p in POS for v in p],*IND)
    views=[{'buffer':0,'byteOffset':0,'byteLength':72,'target':34962},{'buffer':0,'byteOffset':72,'byteLength':72,'target':34962},{'buffer':0,'byteOffset':144,'byteLength':48,'target':34963}]
    acc=[{'bufferView':0,'componentType':5126,'count':6,'type':'VEC3','min':[-.5]*3,'max':[.5]*3},{'bufferView':1,'componentType':5126,'count':6,'type':'VEC3'},{'bufferView':2,'componentType':5123,'count':24,'type':'SCALAR'}]
    doc={'asset':{'version':'2.0','generator':'Tria R109 authored metallic fixture'},'scene':0,'scenes':[{'nodes':[0,2,3]}],'nodes':[{'name':'Root','children':[1]},{'name':'Unique','mesh':0,'translation':[-1.25,0,0]},{'name':'Shared A','mesh':1},{'name':'Shared B','mesh':1,'translation':[1.25,0,0]}],'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'indices':2,'material':i}]} for i in (0,1)],'materials':[{'name':'Copper','pbrMetallicRoughness':{'baseColorFactor':[.875,.25,.125,1],'metallicFactor':.125,'roughnessFactor':.35}},{'name':'Blue','pbrMetallicRoughness':{'baseColorFactor':[.25,.5,.875,1],'metallicFactor':.5,'roughnessFactor':.5}}],'buffers':[{'byteLength':len(b)}],'bufferViews':views,'accessors':acc}
    if animated:
        b+=struct.pack('<8f',0,1,-1.25,0,0,-1,0,0);doc['buffers'][0]['byteLength']=len(b)
        views.extend([{'buffer':0,'byteOffset':192,'byteLength':8},{'buffer':0,'byteOffset':200,'byteLength':24}]);acc.extend([{'bufferView':3,'componentType':5126,'count':2,'type':'SCALAR','min':[0],'max':[1]},{'bufferView':4,'componentType':5126,'count':2,'type':'VEC3'}])
        doc['animations']=[{'name':'Move','samplers':[{'input':3,'output':4,'interpolation':'LINEAR'}],'channels':[{'sampler':0,'target':{'node':1,'path':'translation'}}]}]
    j=json.dumps(doc,separators=(',',':')).encode();j+=b' '*(-len(j)%4)
    return struct.pack('<4s4I',b'glTF',2,28+len(j)+len(b),len(j),0x4e4f534a)+j+struct.pack('<2I',len(b),0x004e4942)+b
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('directory',type=pathlib.Path);p=a.parse_args().directory;p.mkdir(parents=True,exist_ok=True)
    for name,data in [('static.glb',fixture()),('animated.glb',fixture(True))]:
        with (p/name).open('xb') as f:f.write(data)
