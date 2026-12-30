#!/usr/bin/env python3
"""Exact prior immutable r188 source, comparator concept only."""
import hashlib,io,json,sys,tarfile
from pathlib import Path
P=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
want={
 'package/src/core/Object3D.js':(44065,'14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7'),
 'package/src/objects/Mesh.js':(14315,'420c1074414ad2473d19bbcdca064fb47124ca552364019ebd7efe64b3419e4d'),
 'package/src/renderers/WebGLRenderer.js':(113579,'522c2a70395877ac696957259c1ee544b4432584e9082f31690413dbfc53bab9'),
 'package/src/math/Frustum.js':(8360,'5793648712fb6602d9ab19adfdc9594d80af5c768b2e50cb0b064930138257ac'),
 'package/src/core/BufferGeometry.js':(34902,'79c0b84ed8b320aedad9b3a2e64e114d774989a605c7845fe830d7d09432132d'),
}
b=Path(sys.argv[1]).read_bytes();assert P(b)=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
 rows={}
 for n,(l,h)in want.items():
  m=[x for x in t.getmembers()if x.name==n];assert len(m)==1 and m[0].isfile()
  v=t.extractfile(m[0]).read();assert P(v)=={'bytes':l,'sha256':h};rows[n]=v.decode()
 assert 'this.frustumCulled = true' in rows['package/src/core/Object3D.js']
 assert 'intersectsFrustum' in rows['package/src/objects/Mesh.js'] and 'intersectsObject' in rows['package/src/objects/Mesh.js']
 assert 'object.frustumCulled' in rows['package/src/renderers/WebGLRenderer.js'] and 'objects.update' in rows['package/src/renderers/WebGLRenderer.js']
 assert 'intersectsSphere' in rows['package/src/math/Frustum.js'] and 'computeBoundingSphere' in rows['package/src/core/BufferGeometry.js']
 print(json.dumps({'tar':P(b),'modules':{n:{'bytes':l,'sha256':h}for n,(l,h)in want.items()},'scope':'r188 whole-object frustum before update comparator concept; not same sphere/arithmetic, runtime or timing claim'},indent=2,sort_keys=True))
