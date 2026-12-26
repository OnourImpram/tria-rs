#!/usr/bin/env python3
"""Strict prospective native RGB norm old/corrected proof; no runtime in classifier."""
import argparse
import hashlib
import json
import re
import struct
import zlib
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
SUMMARY=r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$"
TEST=r"(?m)^test ([A-Za-z0-9_]+) \.\.\. "
ROW=r"R68_NORM_[^\r\n]+"
ASSET={
 "r68_prior_diffuse_emissive_and_height_omission":None,
 "r68_desired_independent_normal_slot_and_complete_uv":"R68 complete explicit normal slot must be retained",
 "r68_desired_last_accepted_and_unresolved_literal":"R68 independent normal map resolution and last accepted selection",
 "r68_desired_malformed_prefix_and_resource_bounds":"R68 explicit normal prefix and resource admission",
}
FACADE={
 "r68_prior_plain_cpu_and_independent_normal_axes":None,
 "r68_desired_normal_cpu_and_glb_exchange":"R68 explicit normal image must reach the native CPU and ordinary GLB",
 "r68_desired_stage_byte_cap_and_unresolved_error":"R68 normal image must retain existing decoded-byte and missing-resource bounds",
}
RETAINED={
 "r56-asset":("crates/tria-assets/tests/r56_mtl_map_transform.rs",7),
 "r56-facade":("crates/tria/tests/r56_mtl_map_transform.rs",2),
 "r65-asset":("crates/tria-assets/tests/r65_mtl_emissive_map.rs",7),
 "r65-facade":("crates/tria/tests/r65_mtl_emissive_map.rs",3),
 "r46-facade":("crates/tria/tests/r46_gltf_normal_dual_uv.rs",11),
}
WIDTH,HEIGHT=81,63
N=WIDTH*HEIGHT
CENTER=(HEIGHT//2*WIDTH+WIDTH//2)*4
PATTERN=bytes([230,128,255,255,128,230,255,255,25,128,255,255,128,25,255,255])
CONSTANT=bytes([230,200,255,255]*4)
CASES={
 "plain":("",[1,1],[0,0],PATTERN),
 "triplet":("-s 2 .5 1 -o .25 .625 0",[2,.5],[.25,-.125],PATTERN),
 "reflected":("-s -1 1 7 -o 1 0 -5",[-1,1],[1,0],CONSTANT),
}
OBJ=b"mtllib relief.mtl\no relief\nv -0.5 -0.5 .25\nv .5 -0.5 .25\nv .5 .5 .25\nv -0.5 .5 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Relief\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n"
POS=(-.5,-.5,.25,.5,-.5,.25,.5,.5,.25,-.5,.5,.25)
UV=(0.,1.,1.,1.,1.,0.,0.,0.)
IDX=(0,1,2,0,2,3)

def phases(phase):
 return ("true","false") if phase=="old" else ("false","true")

def parse_actual(dir,name,fixture,expected,phase):
 old=phase=="old"
 log=(dir/(name+".log")).read_text()
 assert (dir/(name+".exit")).read_bytes()==(b"101\n" if old else b"0\n")
 assert not re.search(r"(?m)^error\[E\d+\]:|^error: could not compile",log)
 want=("FAILED" if old else "ok",str(1 if old else len(expected)),str(len(expected)-1 if old else 0),"0","0","0")
 assert re.findall(SUMMARY,log)==[want],(name,re.findall(SUMMARY,log))
 heads=list(re.finditer(TEST,log));assert len(heads)==len(expected) and {x[1] for x in heads}==set(expected)
 all_rows={}
 for i,x in enumerate(heads):
  end=heads[i+1].start() if i+1<len(heads) else min(m.start() for m in re.finditer(r"(?m)^failures:$|^test result:",log) if m.start()>x.end())
  body=log[x.end():end]
  failed=old and expected[x[1]] is not None
  statuses=re.findall(r"(?m)^(ok|FAILED)\s*$",body)
  assert statuses==["FAILED" if failed else "ok"],(x[1],statuses)
  panics=re.findall(r"(?m)^thread '([^']+)'[^\n]* panicked at ([^\n]+)",body)
  if failed:
   assert len(panics)==1 and panics[0][0]==x[1]
   lines=[i for i,line in enumerate(fixture.read_text().splitlines(),1) if expected[x[1]] in line]
   assert len(lines)==1 and re.search(r"tests/r68_mtl_normal_map\.rs:"+str(lines[0])+r":\d+:?$",panics[0][1]),panics
   assert expected[x[1]] in body
  else:assert not panics
  rows=re.findall(ROW,body);assert rows
  all_rows[x[1]]=rows
 assert sorted(row for rows in all_rows.values() for row in rows)==sorted(re.findall(ROW,log))
 return all_rows

def asset_rows(rows,phase):
 o,g=phases(phase)
 prior=[f"R68_NORM_PRIOR case={case} geometry=true diffuse=true emissive=true absent=true calls=3" for case in ("none","empty","bump","map_bump","map_Bump","bm","short","unknown","prefix_unknown")]
 slot=[f"R68_NORM_SLOT case={case} old={o} selected={g} geometry=true peers=true" for case in ("literal","combined","reverse_order","scale","offset","reflect","zero")]
 replacement=[f"R68_NORM_LAST old={o} selected={g} ignored_later=true",f"R68_NORM_MISSING old={o} selected={g} literal=true"]
 invalid=[f"R68_NORM_INVALID case={case} old={o} rejected={g} no_image_request=true" for case in ("duplicate_scale","duplicate_offset","missing","nonfinite","offset_overflow")]
 invalid += [f"R68_NORM_LIMIT case={case} old={o} selected={g}" for case in ("exact","batch_one_short","entry_before_request","encoded_one_short")]
 want=dict(zip(ASSET,(prior,slot,replacement,invalid)))
 assert rows==want,(rows,want)
 flat=[x for group in want.values() for x in group];assert len(flat)==27
 return {"markers":len(flat),"marker_digest":D(flat)}

def unpack_glb(raw):
 assert raw[:4]==b"glTF" and len(raw)>=20
 version,length,jsize=struct.unpack_from("<III",raw,4);assert version==2 and length==len(raw) and jsize%4==0 and raw[16:20]==b"JSON"
 end=20+jsize;doc=json.loads(raw[20:end]);assert end+8<=len(raw)
 n=struct.unpack_from("<I",raw,end)[0];assert n%4==0 and raw[end+4:end+8]==b"BIN\0" and end+8+n==len(raw)
 assert doc["asset"]["version"]=="2.0";return doc,raw[end+8:]
def accessor(doc,b,i,component,kind,count):
 a=doc["accessors"][i];assert (a["componentType"],a["type"],a["count"])==(component,kind,count)
 v=doc["bufferViews"][a["bufferView"]];assert v["buffer"]==0
 fmt={5123:"H",5126:"f",5125:"I"}[component];width={"SCALAR":1,"VEC2":2,"VEC3":3}[kind]
 s=struct.calcsize("<"+fmt)*width;offset=a.get("byteOffset",0)+v.get("byteOffset",0)
 assert v.get("byteStride",s)==s and offset+s*count<=v.get("byteOffset",0)+v["byteLength"]<=len(b)
 return struct.unpack_from("<"+fmt*width*count,b,offset)
def decode_png(raw):
 assert raw[:8]==b"\x89PNG\r\n\x1a\n"
 at=8;chunks=[]; data=[];header=None
 while at<len(raw):
  n=struct.unpack_from(">I",raw,at)[0];name=raw[at+4:at+8];body=raw[at+8:at+8+n];assert len(body)==n and at+12+n<=len(raw)
  assert zlib.crc32(name+body)==struct.unpack_from(">I",raw,at+8+n)[0]
  if name==b"IHDR":assert header is None;header=struct.unpack(">IIBBBBB",body)
  elif name==b"IDAT":data.append(body)
  chunks.append(name);at+=n+12
 assert chunks[0]==b"IHDR" and chunks[-1]==b"IEND" and at==len(raw) and header==(2,2,8,6,0,0,0)
 z=zlib.decompress(b"".join(data));assert len(z)==18
 previous=[0]*8;out=[]
 def paeth(a,b,c):
  p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
  return a if pa<=pb and pa<=pc else b if pb<=pc else c
 for i in range(2):
  f=z[9*i];assert 0<=f<=4
  row=[]
  for j,value in enumerate(z[9*i+1:9*i+9]):
   left=row[j-4] if j>=4 else 0;up=previous[j];ul=previous[j-4] if j>=4 else 0
   predictor=(0,left,up,(left+up)//2,paeth(left,up,ul))[f]
   row.append((value+predictor)&255)
  out+=row;previous=row
 return bytes(out)
def glb(raw,case,mapped):
 j,b=unpack_glb(raw)
 assert len(j["meshes"])==1 and len(j["meshes"][0]["primitives"])==1 and len(j["materials"])==1
 p=j["meshes"][0]["primitives"][0];attrs=p["attributes"]
 assert p.get("mode",4)==4 and set(attrs)=={"POSITION","NORMAL","TEXCOORD_0"}
 assert accessor(j,b,attrs["POSITION"],5126,"VEC3",4)==POS
 assert accessor(j,b,attrs["NORMAL"],5126,"VEC3",4)==(0.,0.,1.)*4
 assert accessor(j,b,attrs["TEXCOORD_0"],5126,"VEC2",4)==UV
 assert accessor(j,b,p["indices"],5123,"SCALAR",6)==IDX
 mat=j["materials"][p["material"]];f=mat["pbrMetallicRoughness"]
 assert f["baseColorFactor"]==[.75,.5,.25,1] and f["metallicFactor"]==.125 and f["roughnessFactor"]==.625
 assert mat["emissiveFactor"]==[.125,.25,.375]
 assert "baseColorTexture" not in f and "emissiveTexture" not in mat
 if not mapped:
  assert "normalTexture" not in mat and "textures" not in j and "images" not in j;return {"normal":False}
 _,scale,offset,pixels=CASES[case]
 n=mat["normalTexture"];assert n["scale"]==1 and n.get("texCoord",0)==0
 if (scale,offset)==([1,1],[0,0]):assert "extensions" not in n
 else:
  assert n["extensions"]=={"KHR_texture_transform":{"offset":offset,"scale":scale,"rotation":0}}
  assert "KHR_texture_transform" in j["extensionsUsed"]
 assert len(j["textures"])==len(j["images"])==len(j["samplers"])==1
 texture=j["textures"][n["index"]];sampler=j["samplers"][texture["sampler"]]
 assert sampler=={"magFilter":9729,"minFilter":9987,"wrapS":10497,"wrapT":10497}
 image=j["images"][texture["source"]];assert image["mimeType"]=="image/png"
 v=j["bufferViews"][image["bufferView"]];at=v.get("byteOffset",0);assert at+v["byteLength"]<=len(b)
 image_raw=b[at:at+v["byteLength"]];assert decode_png(image_raw)==pixels
 return {"normal":True,"transform":{"scale":scale,"offset":offset},"png_sha256":H(image_raw)}

def raw_proof(raw,rows,phase):
 old=phase=="old";expected={"source.obj","prior-plain.glb"}
 stems=["prior-plain","prior-axis-identity-mapped","prior-axis-identity-baked","prior-axis-reflected-mapped","prior-axis-reflected-baked"]
 for case in CASES:
  stems += [f"{case}-{s}" for s in ("actual","reference","no-normal","normal-actual","normal-reference","normal-flat")]
  expected|={f"{case}-{s}" for s in ("source.mtl","source.png","actual.glb","reference.glb")}
 expected|={f"{stem}.{kind}" for stem in stems for kind in ("rgba","depth")}
 assert len(expected)==60 and {p.name for p in raw.iterdir()}==expected
 data={p.name:p.read_bytes() for p in raw.iterdir()}
 assert data["source.obj"]==OBJ
 prior=rows["r68_prior_plain_cpu_and_independent_normal_axes"];assert len(prior)==3
 rgba={s:data[s+".rgba"] for s in stems};depth={s:data[s+".depth"] for s in stems}
 assert all(len(v)==N*4 for v in (*rgba.values(),*depth.values()))
 assert len(set(depth.values()))==1
 depths=struct.unpack("<"+"f"*N,depth["prior-plain"]);assert all(0<=d<=1 for d in depths);cov=sum(d<1 for d in depths);assert cov>1000
 for pixels in rgba.values():
  assert all((pixels[4*i:4*i+4]==b"\0"*4 if d==1 else pixels[4*i+3]==255) for i,d in enumerate(depths))
 def diff(a,b):return sum(rgba[a][i:i+4]!=rgba[b][i:i+4] for i in range(0,N*4,4))
 assert prior[2]==f"R68_NORM_CPU_PRIOR coverage={cov} plain_exact=true glb_exact=true"
 for i,case in enumerate(("identity","reflected")):
  p=rgba[f"prior-axis-{case}-mapped"][CENTER:CENTER+4];q=rgba[f"prior-axis-{case}-baked"][CENTER:CENTER+4]
  assert all(abs(a-b)<=2 for a,b in zip(p,q))
  assert p[1]>145 and (p[0]>165 if case=="identity" else p[0]<90)
  assert prior[i]==f"R68_NORM_AXIS case={case} linear=true analytic_center=true depth_exact=true rgba={list(p)}"
 glb(data["prior-plain.glb"],"plain",False)
 result={}
 targets=rows["r68_desired_normal_cpu_and_glb_exchange"];assert len(targets)==3
 o,g=phases(phase)
 for i,(case,(options,_,_,pixels)) in enumerate(CASES.items()):
  mtl=f"newmtl Relief\nKd .75 .5 .25\nKe .125 .25 .375\nPm .125\nPr .625\nnorm {options} ../normal%20A  B.png?rev=2\n".encode()
  assert data[case+"-source.mtl"]==mtl
  assert decode_png(data[case+"-source.png"])==pixels
  assert rgba[case+"-no-normal"]==rgba["prior-plain"]
  effect=diff(case+"-reference",case+"-no-normal");a=diff(case+"-actual",case+"-reference");b=diff(case+"-actual",case+"-no-normal")
  ne=diff(case+"-normal-reference",case+"-normal-flat")
  assert effect>500 and ne>500
  assert (a,b)==((effect,0) if old else (0,effect))
  assert diff(case+"-normal-actual",case+("-normal-flat" if old else "-normal-reference"))==0
  assert targets[i]==f"R68_NORM_CPU case={case} old={o} selected={g} coverage={cov} effect={effect} desired_diff={a} plain_diff={b} normal_effect={ne} workers_exact=true glb_exact=true"
  result[case]={"coverage":cov,"effect":effect,"desired_diff":a,"plain_diff":b,"normal_effect":ne,
                "actual_glb":glb(data[case+"-actual.glb"],case,not old),
                "reference_glb":glb(data[case+"-reference.glb"],case,True)}
 assert rows["r68_desired_stage_byte_cap_and_unresolved_error"]==[f"R68_NORM_STAGE_LIMIT old={o} selected={g} byte_boundary=true missing_boundary=true"]
 allrows=[x for v in rows.values() for x in v];assert len(allrows)==7
 return {"markers":7,"marker_digest":D(allrows),"raw_files":60,"raw_bytes":sum(map(len,data.values())),
         "raw":{n:{"bytes":len(b),"sha256":H(b)} for n,b in data.items()},"cases":result}

def retained(dir,name,fixture,n):
 log=(dir/(name+".log")).read_text()
 assert (dir/(name+".exit")).read_bytes()==b"0\n"
 names=re.findall(TEST,log)
 fixtures=re.findall(r"(?m)^#\[test\]\s*\nfn ([a-zA-Z0-9_]+)\(",Path(fixture).read_text())
 assert len(names)==len(fixtures)==n and set(names)==set(fixtures)
 assert re.findall(SUMMARY,log)==[("ok",str(n),"0","0","0","0")]
 assert not re.search(r"(?m)^error\[E\d+\]:|^thread .* panicked at|^error: could not compile",log)
 rows=re.findall(r"R(?:46|56|65)_[^\r\n]+",log)
 return {"tests":n,"names":sorted(names),"markers":len(rows),"marker_digest":D(rows)}

def official(root):
 assert (root/"official.exit").read_bytes()==b"0\n"
 raw=(root/"official.log").read_bytes();r=json.loads(raw)
 assert r["classification"]=="official_r188_mtl_explicit_norm_metadata" and r["revision"]=="188"
 assert r["archiveSha256"]=="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
 assert r["mtlLoaderBlob"]=="0f883136bb2011fea51efbc7ffd55dbcca33cb48" and re.fullmatch(r"[0-9a-f]{64}",r["mtlLoaderSha256"])
 assert r["calls"]==["fixture/paint.png","fixture/lamp.png","fixture/normal.png","fixture/height.png"]
 assert r["normalMap"]=="fixture/normal.png" and r["bumpMap"]=="fixture/height.png"
 assert all(r[k] is True for k in ("distinctNormalAndHeight","normalDataColor","diffuseSrgb","emissiveSrgb","repeatWrapping"))
 assert r["authoredRepeat"]==[2,.5] and r["authoredOffset"]==[.25,.625]
 return {"sha256":H(raw),"reference":r}

def main():
 p=argparse.ArgumentParser();p.add_argument("--phase",choices=("old","corrected"),required=True);p.add_argument("--dir",type=Path,required=True)
 a=p.parse_args();r={}
 for profile in ("debug","release"):
  d=a.dir/profile
  x=parse_actual(d,"asset",Path("crates/tria-assets/tests/r68_mtl_normal_map.rs"),ASSET,a.phase)
  y=parse_actual(d,"facade",Path("crates/tria/tests/r68_mtl_normal_map.rs"),FACADE,a.phase)
  r[profile]={"asset":asset_rows(x,a.phase),"facade":raw_proof(d/"raw",y,a.phase),
              "retained":{k:retained(d,k,*v) for k,v in RETAINED.items()}}
 assert r["debug"]==r["release"],"strict debug/release raw, marker and prior scope parity"
 print(json.dumps({"classification":"guarded_old_mtl_norm_gap" if a.phase=="old" else "mtl_norm_exchange_green",
    "phase":a.phase,"profiles":r,"official":official(a.dir),"scope":"native explicit RGB norm metadata and actual CPU/ordinary GLB; official r188 metadata only"},indent=2,sort_keys=True))
if __name__=="__main__":main()
