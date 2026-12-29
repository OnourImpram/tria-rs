#!/usr/bin/env python3
"""R90 DDS uncompressed bounded positive/negative pure actual observer."""
import argparse,hashlib,io,json,math,re,runpy,struct,tarfile
from pathlib import Path
def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def pair(b):return dict(bytes=len(b),sha256=sha(b))
def unique(ps):
    out={}
    for k,v in ps:need(k not in out,"duplicate key "+k);out[k]=v
    return out
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
decode=lambda x:"decoding failed: "+x
unsupported=lambda x:"unsupported asset feature: "+x
limit=lambda x:"asset limit exceeded: "+x
eh=lambda x:x.encode().hex()
OLD=decode("invalid ordinary DDS header flags")
LEGACY=unsupported("DDS supports only the legacy DXT5/BC3 FourCC")
RAW_LAYOUT=unsupported("DDS supports only tightly packed legacy BGR24 or BGRA32")
PROFILE=unsupported("DDS supports only ordinary single-level 2D textures")
UNKNOWN=unsupported("unrecognized image encoding (expected PNG, JPEG, WebP or TGA)")
ROWS=((255,0,0,0),(0,255,0,1),(0,0,255,127),(17,33,65,128),(255,128,3,254),(2,5,9,255))
# Independent complete literal wire and channel oracle, not a Tria decoder.
PINS={
 "bgr24":("0d0536bb264004b66f267cad57f4be5a81f23340f2d434c9b95639c5e006d79b","9646df3faa79e2219311b615dc01717105333777060332dac5b83bb9a5894d38","ff0000ff00ff00ff0000ffff112141ffff8003ff020509ff"),
 "bgra32":("6a38f02259bd334bb8d81e0fea5bcb6f842236f27501f3bc3ddaf994517dd571","78cb7ca2353248092161a1d7461a9b6270b4cfae634e7b7abff6c68a992d43e4","ff00000000ff00010000ff7f11214180ff8003fe020509ff"),
}
def wire(n):
    need(n in (3,4),"strict authored sample")
    w=[0]*31
    w[:7]=[124,0x100f,2,3,3*n,0,0]
    w[18:26]=[32,0x40 if n==3 else 0x41,0,8*n,0xff0000,0xff00,0xff,0 if n==3 else 0xff000000]
    w[26]=0x1000
    return b"DDS "+struct.pack("<31I",*w)+bytes(c for r,g,b,a in ROWS for c in ((b,g,r)if n==3 else(b,g,r,a)))
def valid_cases():
    out={}
    for name,n in (("bgr24",3),("bgra32",4)):
        raw=wire(n);wsh,rsh,rhex=PINS[name];rgba=bytes.fromhex(rhex)
        expected=bytes(c for r,g,b,a in ROWS for c in (r,g,b,255 if n==3 else a))
        need(len(raw)==128+6*n and len(rgba)==24 and sha(raw)==wsh and sha(rgba)==rsh and rgba==expected,"all exact independent raw bytes")
        need(struct.unpack_from("<7I",raw,4)==(124,0x100f,2,3,3*n,0,0)and struct.unpack_from("<8I",raw,76)==(32,0x40 if n==3 else 0x41,0,n*8,0xff0000,0xff00,0xff,0 if n==3 else 0xff000000)and struct.unpack_from("<5I",raw,108)==(0x1000,0,0,0,0),"ordinary exact tight single-level raw DDS header")
        out[name]=(3,2,raw,rgba)
    return out
def prior_guard(repo):
    p=repo/"scripts/verify-r88-dds-bc1.py";need(sha(p.read_bytes())=="330c5369e39f591c435d40cb65b8f109f6b48568d94bfe978ba6ebff8d7957a0","unchanged frozen R88 independent reference")
    return runpy.run_path(str(p),run_name="r90_retained_frozen_r88")
def patch(raw,at,x):return raw[:at]+struct.pack("<I",x)+raw[at+4:]
def prior_cases(g,repo):
    retained=g["retained_cases"](repo);retained.update(g["valid_cases"]())
    need(len(retained)==17,"all prior eight BC1, five BC3, four decoded image controls")
    bc1=retained["four-color"][2];bc3=retained["bc3-crop"][2]
    denied={
      "r79-dxt1-forgery":(patch(bc3,84,int.from_bytes(b"DXT1","little")),unsupported("DDS DXT1/BC1 block payload length mismatch")),
      "r79-pf-rgb-legacy-fourcc":(patch(bc3,80,0x40),LEGACY),
      "r79-dxt3-legacy":(patch(bc3,84,int.from_bytes(b"DXT3","little")),LEGACY),
      "r88-mixed-pitch-linear":(patch(bc1,8,0x8100f),OLD),
      "r88-bc1-dxt3":(patch(bc1,84,int.from_bytes(b"DXT3","little")),LEGACY),
    }
    return retained,denied
def denial_cases(valid):
    bgr=valid["bgr24"][2];bgra=valid["bgra32"][2]
    dim=limit("DDS image dimensions");pitch=decode("DDS row pitch mismatch");payload=decode("DDS raw pixel payload length mismatch")
    entries=[
      ("wrong-magic",b"XDDS"+bgr[4:],UNKNOWN),
      ("short-header",bgr[:127],decode("invalid or truncated DDS header")),
      ("header-size",patch(bgr,4,123),decode("invalid DDS header sizes")),
      ("pixel-format-size",patch(bgr,76,31),decode("invalid DDS header sizes")),
      ("flags-missing-pitch",patch(bgr,8,0x1007),OLD),
      ("flags-missing-format",patch(bgr,8,0xf),OLD),
      ("flags-mixed",patch(bgr,8,0x8100f),OLD),
      ("flags-extra",patch(bgr,8,0x101f),OLD),
      ("flags-mip",patch(bgr,8,0x2100f),OLD),
      ("depth",patch(bgr,24,2),PROFILE),
      ("mip-count",patch(bgr,28,2),PROFILE),
      ("no-caps-texture",patch(bgr,108,0),PROFILE),
      ("cube",patch(bgr,112,0x200),PROFILE),
      ("volume",patch(bgr,112,0x200000),PROFILE),
      ("caps3",patch(bgr,116,1),PROFILE),
      ("caps4",patch(bgr,120,1),PROFILE),
      ("bgr-pf-flags",patch(bgr,80,0x41),RAW_LAYOUT),
      ("bgra-pf-flags",patch(bgra,80,0x40),RAW_LAYOUT),
      ("fourcc",patch(bgra,84,int.from_bytes(b"DXT5","little")),RAW_LAYOUT),
      ("bit-count",patch(bgr,88,16),RAW_LAYOUT),
      ("red-mask",patch(bgr,92,0xff),RAW_LAYOUT),
      ("green-mask",patch(bgr,96,0xff0000),RAW_LAYOUT),
      ("blue-mask",patch(bgra,100,0xff00),RAW_LAYOUT),
      ("bgr-alpha-mask",patch(bgr,104,0xff000000),RAW_LAYOUT),
      ("bgra-alpha-mask",patch(bgra,104,0),RAW_LAYOUT),
      ("zero-width",patch(bgr,16,0),decode("zero-sized DDS image")),
      ("zero-height",patch(bgra,12,0),decode("zero-sized DDS image")),
      ("huge-width",patch(bgr,16,2**32-1),dim),
      ("huge-height",patch(bgra,12,2**32-1),dim),
      ("pitch-short",patch(bgr,20,8),pitch),
      ("pitch-long",patch(bgr,20,12),pitch),
      ("pitch-zero",patch(bgra,20,0),pitch),
      ("truncated-payload",bgra[:-1],payload),
      ("extra-payload",bgra+b"\0",payload),
    ]
    out={n:(b,(len(b),3,6),err)for n,b,err in entries}
    out.update({
      "dimension-cap":(bgra,(len(bgra),2,6),dim),
      "pixel-cap":(bgra,(len(bgra),3,5),limit("DDS image pixels")),
      "encoded-cap":(bgra,(len(bgra)-1,3,6),limit("encoded image bytes")),
      "encoded-cap-short-header":(bgra[:127],(126,3,6),limit("encoded image bytes")),
      "huge-grid-pixel-cap":(patch(patch(bgra,16,2**32-1),12,2**32-1),(len(bgra),2**32-1,6),limit("DDS image pixels")),
    })
    changed=set(n for n,_,_ in entries[9:])|{"dimension-cap","pixel-cap","huge-grid-pixel-cap"}
    need(len(out)==39 and len(changed)==28 and all(out[k][2]!=OLD for k in changed),"all39 exact negatives and exactly28 old priority gaps")
    return out,changed
NAMES={"r90_dds_rgb_legacy_controls","r90_dds_rgb_valid_owned_pixels","r90_dds_rgb_malformed_and_caps","r90_dds_rgb_mtl_stage_and_glb"}
SENT=["R90_DDS_RGB_REQUIRED "+n for n in ("valid","content","facade")]
def named_result(stdout,stderr,rc,old):
    failed=NAMES-{"r90_dds_rgb_legacy_controls"}if old else set()
    need(rc==(101 if old else 0),"actual runtime terminal return")
    need(not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr),"no unrelated compile/tool error")
    names=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ",stdout)
    need(len(names)==4 and set(names)==NAMES,"exact all four test names")
    need(stdout.count(f"test result: {'FAILED'if old else'ok'}. {4-len(failed)} passed; {len(failed)} failed; 0 ignored;")==1,"exact completed test counts")
    for n in NAMES:need(len(re.findall(r"(?m)^[ \t]+(?:[A-Za-z0-9_]+::)*"+re.escape(n)+r"$",stdout))==(n in failed),"exact failed test list "+n)
    comb=stdout+"\n"+stderr
    for n in SENT:need(comb.count(n)==int(old),"exact intended terminal "+n)
    need(len(re.findall(r"(?m)^thread .* panicked at ",comb))==len(failed),"no unrelated panic")
    return dict(names=sorted(NAMES),passed=4-len(failed),failed=len(failed),failedNames=sorted(failed))
OBJ=(b"mtllib dds-rgb-sheet.mtl\no r90-sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\n"
     b"vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n")
MTL=b"newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./color map.dds\n"
def facade(g,row,b,want):
    expected=dict(old="false",source=OBJ.hex(),mtl=MTL.hex(),wire=b.hex(),rgba=want.hex(),resource_exact="true",stage_budget_exact="true",workers_exact="true",reopen_exact="true")
    need(set(row)=={"case","frame","depth","glb","covered",*expected} and all(row[k]==v for k,v in expected.items()),"exact complete facade row")
    f=g["binary"](row,"frame",65*49*4);d=g["binary"](row,"depth",65*49*4);b=g["binary"](row,"glb")
    covered=sum(any(f[i:i+3])for i in range(0,len(f),4))
    need(covered>100 and str(covered)==row["covered"]and all(math.isfinite(x[0])for x in struct.iter_unpack("<f",d)),"complete nonvacuous frame and depth")
    return dict(frame=pair(f),depth=pair(d),glb=g["glb_info"](b,3,2,want),covered=covered)
def native(stdout,stderr,rc,phase,repo):
    old=phase=="old";result=named_result(stdout,stderr,rc,old);g=prior_guard(repo);valid=valid_cases();held,held_denied=prior_cases(g,repo)
    keyed=g["keyed"];row_exact=g["row_exact"];tagged=g["tagged"]
    lr=keyed(stdout,"R90_DDS_RGB_LEGACY",held)
    for n,(w,h,b,want)in held.items():row_exact(lr,n,dict(width=str(w),height=str(h),wire=b.hex(),rgba=want.hex(),source_owned="true"))
    pr=keyed(stdout,"R90_DDS_RGB_PRIOR_DENIAL",held_denied)
    for n,(b,error)in held_denied.items():row_exact(pr,n,dict(wire=b.hex(),error=eh(error),rejected="true"))
    vr=keyed(stdout,"R90_DDS_RGB_VALID",valid)
    for n,(w,h,b,want)in valid.items():
        row=dict(old=str(old).lower(),width=str(w),height=str(h),wire=b.hex())
        row.update(dict(rgba="none",error=eh(OLD))if old else dict(rgba=want.hex(),source_owned="true"))
        row_exact(vr,n,row)
    need(tagged(stdout,"R90_DDS_RGB_VALID_TERMINAL")==[f"missing={2 if old else 0} total=2"],"both actual positive terminal rows")
    ds,changed=denial_cases(valid);dr=keyed(stdout,"R90_DDS_RGB_DENIAL",ds)
    for n,(b,caps,error)in ds.items():
        miss=old and n in changed
        row_exact(dr,n,dict(old=str(miss).lower(),bytes_cap=str(caps[0]),dimension_cap=str(caps[1]),pixels_cap=str(caps[2]),wire=b.hex(),error=eh(OLD if miss else error)))
    need(tagged(stdout,"R90_DDS_RGB_DENIAL_TERMINAL")==[f"missing={28 if old else 0} total=39"],"exact all39 typed negative terminal")
    names=["healthy-tga-bgr24","target-bgr24","healthy-tga-bgra32","target-bgra32"]
    mr=keyed(stdout,"R90_DDS_RGB_MTL",names);healthy={}
    for n,(_,_,b,want)in valid.items():
        h,t="healthy-tga-"+n,"target-"+n
        healthy[h]=facade(g,mr[h],g["tga"](3,2,want),want)
        if old:row_exact(mr,t,dict(old="true",source=OBJ.hex(),mtl=MTL.hex(),wire=b.hex(),error=eh(OLD),resource_exact="true"))
        else:need(facade(g,mr[t],b,want)==healthy[h]and all(mr[t][k]==mr[h][k]for k in ("rgba","frame","depth","glb")),"actual full DDS and TGA facade bytes exact "+n)
    need(tagged(stdout,"R90_DDS_RGB_MTL_TERMINAL")==[f"missing={2 if old else 0} total=2"],"both actual facade terminal rows")
    return dict(status="PASS",phase=phase,namedResult=result,legacy=17,legacyDenials=5,selectedValid=2,typedDenials=39,facade=4,oldMissing=32 if old else 0,healthyFacade=healthy,raw=pair(stdout.encode()),stderr=pair(stderr.encode()),rows=dict(legacy=lr,legacyDenials=pr,valid=vr,denials=dr,facade=mr))
def official_source(raw):
    need(pair(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact single official r188 original")
    pins={
      "package/examples/jsm/loaders/DDSLoader.js":(9084,"c0ebc0ccd6ab51852958f2fcd5b04d99c550b016c750b87c94e96e50460f9301"),
      "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
      "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
      "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
    };data={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        members=t.getmembers()
        for n,v in pins.items():
            found=[q for q in members if q.name==n]
            need(len(found)==1 and found[0].isfile(),"one regular official source")
            b=t.extractfile(found[0]).read();need((len(b),sha(b))==v,"exact official source "+n);data[n]=b
    src=data["package/examples/jsm/loaders/DDSLoader.js"]
    need(all(x in src for x in (b"function loadARGBMip",b"function loadRGBMip",b"isRGBAUncompressed = true;",b"isRGBUncompressed = true;",b"byteArray = loadARGBMip( buffer, dataOffset, width, height );",b"byteArray = loadRGBMip( buffer, dataOffset, width, height );",b"byteArray[ dst ] = 255;"))and load(data["package/package.json"])["version"]=="0.188.0","exact documented oracle branch")
    return dict(tar=pair(raw),members={n:pair(b)for n,b in data.items()},sourceOnly=False)
def official(stdout,stderr,rc,tar):
    need(not stderr and rc==0,"genuine actual official positive terminal")
    rows=[l.removeprefix("R90_DDS_RGB_OFFICIAL ")for l in stdout.splitlines()if l.startswith("R90_DDS_RGB_OFFICIAL ")]
    need(len(rows)==1 and len(stdout.splitlines())==1,"sole actual official scope marker")
    data=load(rows[0]);expected=dict(revision=188,scope="positive ordinary tightly packed legacy uncompressed DDS only; exact decoded BGR24/BGRA32 straight RGBA bytes; no negative-policy or renderer parity",results=[dict(case=n,width=w,height=h,wire=b.hex(),rgba=want.hex(),format=1023,mipmapCount=1,isCubemap=False)for n,(w,h,b,want)in valid_cases().items()])
    need(data==expected,"genuine both actual official decoded wire/byte results exact")
    return dict(status="PASS",reference=data,source=official_source(tar),stdout=pair(stdout.encode()))
if __name__=="__main__":
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="mode",required=True)
    n=s.add_parser("native");n.add_argument("--phase",choices=("old","corrected"),required=True);n.add_argument("--repo",type=Path,required=True)
    o=s.add_parser("official");o.add_argument("--tar",type=Path,required=True)
    for x in (n,o):
        x.add_argument("--stdout",type=Path,required=True);x.add_argument("--stderr",type=Path,required=True);x.add_argument("--exit",type=int,required=True)
    a=p.parse_args();b=a.stdout.read_text();e=a.stderr.read_text()
    result=native(b,e,a.exit,a.phase,a.repo)if a.mode=="native"else official(b,e,a.exit,a.tar.read_bytes())
    print(json.dumps(result,sort_keys=True,indent=2))
