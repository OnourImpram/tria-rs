#!/usr/bin/env python3
"""R75 corrected bounded ordinary PLY proof: existing native and one canonical fresh Web build.

Do not rerun old native or Web. Revalidate immutable old raw receipts; current Web
uses the one actual enclosing SDK suite/canonical package and installed TAP block.
"""
import argparse,hashlib,io,json,os,re,subprocess,sys,tarfile,tempfile
from pathlib import Path,PurePosixPath
OLD={'native': {'outer': {'bytes': 78217, 'sha256': '1cd4c1ab7c9bf6dbeb3e0070e741491c19b5c2dd2e92d73a5394f404e4933e7d'}, 'count': 114, 'manifest': [17226, '099c2b0c020bac29ab76e1afc5fe743361b8febcba1447840c3392fc6091849a'], 'source': [1731, 'b88495c56f489442912da36c993337ba5a6f548543bb2ee518e74f20b8721fbe'], 'summary': [114, 'b64d89ae4a2619086d65ceeebafe7803f77250b883a195f8f147234e0a94cbd7'], 'sourcePin': {'accepted': 'a36f07a7518b4dc631627225895ff6f54f23f13c', 'acceptedTree': '7b8f113a5c4f366cd998b1acbb37eab0e4617496', 'fixtures': {'crates/tria-geometry/tests/r75_ply_bounded.rs': {'bytes': 4646, 'sha256': '0d442dbd883ca0e6cfd47bddc6757a08388d87373cb915626593486b63b95a36'}, 'crates/tria-wasm/src/geometry.rs': {'bytes': 34750, 'sha256': 'acf438538565a49fcb895128b13b6d8e93243c4ba3b7928d495537b3cf9dcba8'}, 'crates/tria-wasm/src/geometry/r75_ply_controls.rs': {'bytes': 8881, 'sha256': 'd1243cd0e9bfcf32d4d7eb230010fe68d94e34cd3a66a6672b86b7d8b58a3384'}, 'crates/tria-wasm/src/geometry/r75_ply_import_tests.rs': {'bytes': 5016, 'sha256': '6d9c42a90219f44046bfc9119e3f81bab00f9a2ae97573128d62d8126385815e'}, 'packages/tria-web/test/r75-ply-geometry.test.mjs': {'bytes': 16107, 'sha256': '8d267f8d2d7a9944d89ad9e28592b83193e86d2db849b2d8da611a6840add2c6'}, 'packages/tria-web/test/r75-ply-geometry.types.ts': {'bytes': 773, 'sha256': 'ea134fbd42b7a258de6c17271757112601986ddd3a1cb12c74a99c0988b7577b'}}, 'helper': '6ff978a81385a4e1d5adfa65f900946e9cbe7d38', 'helperTree': '822d4bde8c142dfef8fbe57bbd483e0ac2d1296a', 'scope': ['A\tcrates/tria-geometry/tests/r75_ply_bounded.rs', 'M\tcrates/tria-wasm/src/geometry.rs', 'A\tcrates/tria-wasm/src/geometry/r75_ply_controls.rs', 'A\tcrates/tria-wasm/src/geometry/r75_ply_import_tests.rs', 'A\tpackages/tria-web/test/r75-ply-geometry.test.mjs', 'A\tpackages/tria-web/test/r75-ply-geometry.types.ts'], 'test': '828ec12e9111a02294f862fdd2b588690f340864', 'testTree': '720f9fafdea06aac35d14022f833a8549c42addb'}, 'receipts': {'bounded-debug-compile': [692, '0333d6828f57d1e7211b6d3791c89587a0d0b8ed986f7ee84752451918d33d89'], 'bounded-release-compile': [692, '900432e06efa9d634327134bed881fd02bed823dabf9e08ae10715c67f26faf9'], 'native-assets-debug-compile': [689, 'cf061c264c0e6e6482a833eefbc347ddfb0396a5eca0d9b08ce1ef0ab5b72379'], 'native-assets-debug-healthy': [1123, 'cb70f86f31c76f0f247eacde26e4d863b3fcab3e26530a1c1a44635bee93a589'], 'native-assets-release-compile': [689, '144d07643751113923e4ea1d626840f354b511358e230250fb287b838f6ab9a5'], 'native-assets-release-healthy': [1123, '725a3d2a7ab61014ebb060621dabff4a32f698865589a0d4a0be2847dedd4560'], 'native-base-debug-compile': [690, '77de2ae2c2b2b5de13c5f4ae4e926f03842ed0d3b35c101c7e8d71682fe939bd'], 'native-base-debug-healthy': [1123, '970bbb0fac7389434b409219737a7cac91bb14b5feb85baad668079f86756b37'], 'native-base-release-compile': [690, '3cb65e55be20017e9c020375d5e57bc93ef6a578ceb568dfbc03b527d9a29dcb'], 'native-base-release-healthy': [1123, '39361bff9aadcc66c404602764ba953fcb7bf6374196d014f50c53199f80464d'], 'official-reference': [5905, '626bce207882d4a9a763d1387faece3fe2f78cafd2bb3b8cdbaf64790272a856']}}, 'web': {'outer': {'bytes': 44052, 'sha256': '7131be8df9d80ff2c83ee566ac59f75575498991eb08e5fe5e92bcd616b0fccb'}, 'count': 80, 'manifest': [11568, '8e3061ef0db0a7bcd7d18c027100938389fd76fb70c52ee92cbe194acc5d0daf'], 'source': [1731, 'd534f6b72d6290be8d9ab4667e96936d58178bb5c09253b51be7c16dedaed46f'], 'summary': [112, 'd0aa73441f7a52467f53d873280b79e06e99e9e12ce2bbce868bc09ee47b87c7'], 'sourcePin': {'accepted': 'a36f07a7518b4dc631627225895ff6f54f23f13c', 'acceptedTree': '7b8f113a5c4f366cd998b1acbb37eab0e4617496', 'fixtures': {'crates/tria-geometry/tests/r75_ply_bounded.rs': {'bytes': 4646, 'sha256': '0d442dbd883ca0e6cfd47bddc6757a08388d87373cb915626593486b63b95a36'}, 'crates/tria-wasm/src/geometry.rs': {'bytes': 34750, 'sha256': 'acf438538565a49fcb895128b13b6d8e93243c4ba3b7928d495537b3cf9dcba8'}, 'crates/tria-wasm/src/geometry/r75_ply_controls.rs': {'bytes': 8881, 'sha256': 'd1243cd0e9bfcf32d4d7eb230010fe68d94e34cd3a66a6672b86b7d8b58a3384'}, 'crates/tria-wasm/src/geometry/r75_ply_import_tests.rs': {'bytes': 5016, 'sha256': '6d9c42a90219f44046bfc9119e3f81bab00f9a2ae97573128d62d8126385815e'}, 'packages/tria-web/test/r75-ply-geometry.test.mjs': {'bytes': 16228, 'sha256': '746285476b4cca744d74188b0bc2487aa4cdd73ce1c92792c53b7576380802c8'}, 'packages/tria-web/test/r75-ply-geometry.types.ts': {'bytes': 773, 'sha256': 'ea134fbd42b7a258de6c17271757112601986ddd3a1cb12c74a99c0988b7577b'}}, 'helper': 'd79310fd5b1ab8540cff3b9eef4d168d61adfec5', 'helperTree': 'adc2a739f2fede6b653f3427aeae921f2ccf8f98', 'scope': ['A\tcrates/tria-geometry/tests/r75_ply_bounded.rs', 'M\tcrates/tria-wasm/src/geometry.rs', 'A\tcrates/tria-wasm/src/geometry/r75_ply_controls.rs', 'A\tcrates/tria-wasm/src/geometry/r75_ply_import_tests.rs', 'A\tpackages/tria-web/test/r75-ply-geometry.test.mjs', 'A\tpackages/tria-web/test/r75-ply-geometry.types.ts'], 'test': 'ba75d9d6c4817d943e17d0e7dd5578691ad0b018', 'testTree': 'c55d977e3bf45125f162f242ece00cec75e5e951'}, 'receipts': {'installed-types-Bundler': [758, '4479b434d06ab8fcf8686ffe416375c9caa34797c7c9e4b4391059144eb2453f'], 'installed-types-NodeNext': [758, '4479b434d06ab8fcf8686ffe416375c9caa34797c7c9e4b4391059144eb2453f'], 'installed': [9938, 'b2ce4563b9f81966f491a805305303e0ee1be975ef73a34e011fe50b82fdb6b8'], 'source-types-Bundler': [758, '8463004fa28cd00f5c588a525b8c9021e8a223daa9e4f0184b3f31fb20418723'], 'source-types-NodeNext': [758, '8463004fa28cd00f5c588a525b8c9021e8a223daa9e4f0184b3f31fb20418723'], 'source': [9938, 'b91b6905f03d21b566d877d8e538fea84029294d0c9476280f3ac48a9049d1b1']}}}
ROOT="scripts/r75-ply-geometry-corrected/"
GUARD="verify-r75-ply-geometry.py";ORACLE="wire-oracle.json"
HELPER_PINS={GUARD:(17473,"d79a254ecf04965a2946a1036983cb6366398dcde5065e3f0eee460ac1c9af84"),ORACLE:(14847,"faf471a0596c031dfedc0921211faa6de46ea3ae7233199b41c83cdaeee3f392"),"wire-oracle.py":(5119,"ddacd578b7f42762b733716208c311766bf42e67cee043942a41916d93f87211")}
FIXTURE="packages/tria-web/test/r75-ply-geometry.test.mjs";TYPES="packages/tria-web/test/r75-ply-geometry.types.ts"
FIXTURE_PINS={FIXTURE:(16228,"746285476b4cca744d74188b0bc2487aa4cdd73ce1c92792c53b7576380802c8"),TYPES:(773,"ea134fbd42b7a258de6c17271757112601986ddd3a1cb12c74a99c0988b7577b")}
CANONICAL_INSTALLED=(16265,"fc12e7bd7eaa6c2c2b92354927742329e6b223310a47ff7766ead862ca5bf3ef")
# The root binds exact product source/formatter output and fresh Web input closure once integrated.
NORMALIZED_PINS={'crates/tria-geometry/src/formats.rs': (77834, '936f3a1378201aab03cb086afd3f3dbb005dcb75ed5ee9d34b6c258b9324359d'), 'crates/tria-geometry/src/lib.rs': (1470, 'f1acf695099992edf7c365281874efa15d1e22675d28d6152d95326e1ede7510'), 'crates/tria-geometry/tests/r75_ply_bounded.rs': (6432, '4456749ea9cdbbb0b36c763176a349fcdac25088776a4d27a3dcbfa05fa3535f'), 'crates/tria-wasm/src/geometry.rs': (35317, 'bb010759a0f5e537ba4f8b9ee3779afe1b09ab5f9beac48adb56cce4117169da'), 'crates/tria-wasm/src/geometry/r75_ply_controls.rs': (10492, '024848247505e169db966478d55f4b4a00f6125f646e9c797305e7e72708b3ac'), 'crates/tria-wasm/src/geometry/r75_ply_import_tests.rs': (5814, 'd5a8d308c3af26f2d7153f9e7dbd17ba0d4296cd7d6d1c3287182ab0b5224dbb'), 'packages/tria-web/src/engine.ts': (113111, '7555bf258eaf20b3891f09e4abf31bb054ab607f982f9b247dde1f5e8137d1d5'), 'scripts/npm_consumer.py': (112854, '219bafcdc2f541dd9d31aa044432bf7075f7a9a29a73926d1592e8f88c3474d7'), 'docs/ASSETS.md': (96546, '033ce7bfd2a9c0f215f4e0151182e6e16377e435cca4f7ae3ee932f87c42e8ab'), 'docs/THREEJS_REFERENCE.md': (30281, '496a08e4361a06385357c5b6e8ee1ca09cf898e61c904617a2fce583075f291f'), 'packages/tria-web/README.md': (83525, 'b884e41dbdd5baee98fb916bf83fd7d4aae55ae90c930129437d23d7e1638dcd')}
WEB_INPUT_COUNT=285
WEB_INPUT_SHA="55150209ac764fe63670a70dd04e060061041df2f2ddaa7d1683c9e9cbd64f85"
def need(ok,m):
 if not ok:raise ValueError(m)
def H(b):return hashlib.sha256(b).hexdigest()
def meta(b):return dict(bytes=len(b),sha256=H(b))
def exact(b,p):return (len(b),H(b))==tuple(p)
def uniq(items):
 d={}
 for k,v in items:need(k not in d,"duplicate JSON key");d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=uniq)
def canon(v):return (json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
def dump(p,v):p.write_bytes(canon(v))
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def show(r,c,n):return git(r,"show",c+":"+n)
def capture(root,name,argv,cwd):
 command=[str(x) for x in argv]
 try:p=subprocess.run(command,cwd=cwd,capture_output=True,check=False);rc,b,e=p.returncode,p.stdout,p.stderr
 except OSError as x:rc,b,e=127,b"",str(x).encode()
 (root/(name+".stdout")).write_bytes(b);(root/(name+".stderr")).write_bytes(e);(root/(name+".exit")).write_text(f"{rc}\n");dump(root/(name+".command.json"),dict(argv=command,cwd=str(cwd),exit=rc));return rc,b,e
def lineage(repo,source,tree,root):
 head,ht,parent,pt=git(repo,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}").decode().splitlines()
 need(head==os.environ.get("GITHUB_SHA") and parent==source and pt==tree,"exact hosted helper direct normalized parent")
 need(re.fullmatch("[a-f0-9]{40}",source) and re.fullmatch("[a-f0-9]{40}",tree),"exact source IDs")
 for n,p in HELPER_PINS.items():b=(repo/ROOT/n).read_bytes();need(exact(b,p) and b==show(repo,head,ROOT+n),"immutable proof helper "+n)
 for n,p in {**FIXTURE_PINS,**NORMALIZED_PINS}.items():
  b=(repo/n).read_bytes();need(exact(b,p) and b==show(repo,source,n)==show(repo,head,n),"exact normalized product/fixture "+n)
 dump(root/"source-pin.json",dict(helper=head,helperTree=ht,source=source,sourceTree=tree,files={n:meta((repo/n).read_bytes()) for n in {**FIXTURE_PINS,**NORMALIZED_PINS}}))
 return head

def old_proof(folder,lane,root):
 pin=OLD[lane];raw=(folder/"manifest.json").read_bytes();need(exact(raw,pin["manifest"]),"immutable actual old manifest")
 m=load(raw);actual={}
 for p in sorted(folder.rglob("*")):
  need(not p.is_symlink(),"unsafe old evidence path")
  if p.is_dir():continue
  need(p.is_file(),"unsafe old evidence member")
  if p==folder/"manifest.json":continue
  actual[p.relative_to(folder).as_posix()]=meta(p.read_bytes())
 need(len(actual)==pin["count"] and m==dict(scope="R75 exact owner old proof complete or inconclusive",files=actual),"complete old proof manifest")
 b=(folder/"source.json").read_bytes();need(exact(b,pin["source"]) and load(b)==pin["sourcePin"],"exact admitted old helper/test/base source")
 s=(folder/"summary.json").read_bytes();need(exact(s,pin["summary"]) and load(s)==dict(classification="confirmed_guarded_red",lane="native" if lane=="native" else "node",expectedOnly=True,failedGuards=[]),"complete admitted old proof scope")
 (root/"old-manifest.json").write_bytes(raw);(root/"old-source.json").write_bytes(b);(root/"old-summary.json").write_bytes(s)

def guard_receipt(folder,name,g,oracle,kind,mode,prior=None):
 raw=(folder/(name+".stdout")).read_bytes();err=(folder/(name+".stderr")).read_bytes();ex=(folder/(name+".exit")).read_bytes();rc=int(ex);need(ex==f"{rc}\n".encode(),"actual exit wire "+name)
 if kind in ("raw-compile","budget-compile"):d=g["native_compile"](raw,err,rc,kind)
 elif kind in ("raw-host","budget-host"):d=g["native_host"](raw,err,rc,mode,kind,prior)
 elif kind=="node":d=g["node"](raw,err,rc,mode,load(oracle),prior)
 elif kind=="types":d=g["types"](raw,err,rc,mode)
 else:raise ValueError(kind)
 d.update(stderrBytes=len(err),stderrSha256=H(err),exitSha256=H(ex),oracleSha256=H(oracle));return d

def prior_receipt(old,root,lane,g,oracle,name,kind):
 d=guard_receipt(old,name,g,oracle,kind,"old");raw=(old/(name+".receipt.json")).read_bytes()
 need(exact(raw,OLD[lane]["receipts"][name]) and raw==canon(d),"independent exact old raw guard replay "+name)
 (root/("old-"+name+".receipt.json")).write_bytes(raw);return d

def native(repo,root,old,g,oracle):
 for n,args,version in (("rustc",["rustc","-Vv"],b"rustc 1.101.0 "),("cargo",["cargo","-V"],b"cargo 1.101.0 ")):
  rc,b,e=capture(root,n,args,repo);need(rc==0 and not e and b.startswith(version),"pinned Rust native tool "+n)
 # Reuse the exact old genuine r188 actual reference; original wire and guard are unchanged.
 raw=(old/"official-reference.json").read_bytes();err=(old/"official-reference.stderr").read_bytes();ex=(old/"official-reference.exit").read_bytes();need(err==b"" and ex==b"0\n","actual old genuine upstream terminal");u=g["upstream"](raw,load(oracle),oracle);u.update(stderrBytes=0,stderrSha256=H(err),exitSha256=H(ex),oracleSha256=H(oracle))
 prior_raw=(old/"official-reference.receipt.json").read_bytes();need(exact(prior_raw,OLD["native"]["receipts"]["official-reference"]) and prior_raw==canon(u),"exact old genuine r188 receipt");(root/"old-official-reference.receipt.json").write_bytes(prior_raw)
 records={};failed=[]
 for prof in ("debug","release"):
  release=["--release"] if prof=="release" else []
  for feature,flags in (("base",[]),("assets",["--features","assets"])):
   pre=f"native-{feature}-{prof}"
   prior_receipt(old,root,"native",g,oracle,pre+"-compile","raw-compile")
   prior=prior_receipt(old,root,"native",g,oracle,pre+"-healthy","raw-host")
   args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+release+flags+["r75_ply_","--","--show-output","--test-threads=1"]
   capture(root,pre,args,repo)
   try:
    d=guard_receipt(root,pre,g,oracle,"raw-host","corrected",prior);dump(root/(pre+".receipt.json"),d);records[pre]=d
   except (ValueError,KeyError,TypeError) as e:failed.append(dict(scope=pre,error=str(e)))
  prior_receipt(old,root,"native",g,oracle,"bounded-"+prof+"-compile","budget-compile")
  name="bounded-"+prof
  capture(root,name,["cargo","test","--locked","-p","tria-geometry","--test","r75_ply_bounded"]+release+["--","--show-output","--test-threads=1"],repo)
  try:
   d=guard_receipt(root,name,g,oracle,"budget-host","corrected");dump(root/(name+".receipt.json"),d);records[name]=d
  except (ValueError,KeyError,TypeError) as e:failed.append(dict(scope=name,error=str(e)))
 need(not failed,"actual corrected PLY native failures "+str(failed));need(len(records)==6,"four actual native host plus two bounded parser profiles")
 hosts=[v for n,v in records.items() if n.startswith("native-")];bounds=[v for n,v in records.items() if n.startswith("bounded-")]
 need(len(hosts)==4 and all(x["markers"]==hosts[0]["markers"] for x in hosts) and len(bounds)==2 and bounds[0]["markers"]==bounds[1]["markers"],"all four raw and both budget profiles exact markers")
 need(not git(repo,"status","--porcelain","--untracked-files=all"),"native source unchanged")
 dump(root/"native-join.json",dict(allExact=True,profiles=records,rawHostTests=16,boundedParserTests=6,oldHealthyExact=True,oldOfficialRows=7))

def extract_tap(raw,marker):
 lines=raw.splitlines(keepends=True);chunks=[];starts=[i for i,l in enumerate(lines) if l==b"TAP version 13\n"]
 for i in starts:
  end=next((j for j in range(i+1,len(lines)) if lines[j]==b"TAP version 13\n"),len(lines));block=lines[i:end]
  if not any(l.startswith(marker) for l in block):continue
  finishes=[j for j,l in enumerate(block) if re.fullmatch(rb"# duration_ms [0-9]+(?:\.[0-9]+)?\n",l)];need(len(finishes)==1,"single actual canonical installed TAP terminal");need(not any(l.startswith(marker) for l in block[finishes[0]+1:]),"marker outside actual installed TAP");chunks.append(b"".join(block[:finishes[0]+1]))
 need(len(chunks)==1,"one actual canonical installed PLY TAP block");return chunks[0]
def package(repo,source,root,archive,report,emission):
 ar=archive.read_bytes();rp=report.read_bytes();r=load(rp);need(r["archiveBytes"]==len(ar) and r["archiveSha256"]==H(ar),"actual fresh canonical archive")
 files={}
 with tarfile.open(fileobj=io.BytesIO(ar),mode="r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/");need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe canonical member");b=tar.extractfile(m).read();need(len(b)==m.size,"actual member bytes");files[n]=b
 need(len(files)==len({n.casefold() for n in files})==70 and r["files"]==[dict(path=n,**meta(b)) for n,b in sorted(files.items())] and sum(map(len,files.values()))==r["unpackedBytes"],"all70 exact actual current canonical package files")
 b=load(files["wasm/BUILD_BINDING.json"]);i=b["inputs"]["files"];o=b["outputs"];need(b["mode"]=="fresh_build" and len(i)==WEB_INPUT_COUNT and b["inputs"]["sha256"]==WEB_INPUT_SHA==H(json.dumps(i,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()) and len(o)==11,"actual both native modules bound to exact normalized source")
 need(all(H(show(repo,source,n))==v and H((repo/n).read_bytes())==v for n,v in i.items()),"all direct bound input bytes")
 need(all(H((repo/n).read_bytes())==v for n,v in o.items()),"all actual generated bound outputs")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{d}  {n}\n" for n,d in sorted({**i,**o}.items())).encode(),"exact current source/output stamp")
 tracked={n:v for n,v in files.items() if not n.startswith("dist/")};emit={n:v for n,v in files.items() if n.startswith("dist/")};e=load(emission.read_bytes());need(len(tracked)==40 and len(emit)==30 and e["compiler"]=="Version 6.0.2" and e["outputHashes"]=={n:H(v) for n,v in emit.items()} and e["sourceHashes"]=={n:H(v) for n,v in tracked.items() if n.startswith("src/")},"exact all tracked and emitted actual TS/JS")
 need(all((repo/"packages/tria-web"/n).read_bytes()==v for n,v in tracked.items()),"all actual canonical tracked package member bytes")
 need(b"import_ply(" in files["wasm/tria_wasm.d.ts"] and b"import_ply(" in files["wasm/tria_wasm_gpu.d.ts"],"generated bounded raw API on both CPU entries")
 dump(root/"package-pin.json",dict(archive=meta(ar),report=meta(rp),emission=meta(emission.read_bytes()),members=70,boundInputs=len(i),boundOutputs=len(o),stampRows=len(i)+len(o)))
 return r

def web(repo,source,root,old,g,oracle,a):
 r=package(repo,source,root,a.archive,a.report,a.emission)
 ps=prior_receipt(old,root,"web",g,oracle,"source","node");pi=prior_receipt(old,root,"web",g,oracle,"installed","node")
 for scope in ("source","installed"):
  for res in ("Bundler","NodeNext"):prior_receipt(old,root,"web",g,oracle,scope+"-types-"+res,"types")
 need(ps["controls"]==pi["controls"] and ps["witnesses"]==pi["witnesses"],"actual admitted V2 old source and installed exact")
 n,b,e=capture(root,"node-version",["node","--version"],repo);need(n==0 and b==b"v24.22.3\n" and not e,"pinned current Node")
 capture(root,"source",["node","--test","--test-reporter=tap",repo/FIXTURE],repo);d=guard_receipt(root,"source",g,oracle,"node","corrected",ps);dump(root/"source.receipt.json",d)
 sr=a.sdk_log.read_bytes();sx=a.sdk_exit.read_bytes();need(sx==b"0\n","actual enclosing full source SDK suite exit")
 marker=b"R75_PLY_WEB ";rows=[load(l.removeprefix(marker)) for l in sr.splitlines() if l.startswith(marker)];need(rows==d["witnesses"] and len(rows)==8,"actual full SDK source raw markers equal focused proof")
 dump(root/"source-suite-origin.json",dict(sdkLog=meta(sr),sdkExit=meta(sx),markers=len(rows)))
 whole=a.consumer_log.read_bytes();ex=a.consumer_exit.read_bytes();need(ex==b"0\n","actual enclosing canonical consumer exit")
 raw=extract_tap(whole,b"# R75_PLY_WEB ");(root/"installed.stdout").write_bytes(raw);(root/"canonical-consumer.exit").write_bytes(ex)
 dump(root/"installed-origin.json",dict(kind="exact merged TAP stdout slice from successful canonical installed consumer",childExitDerivedFromCanonicalCheck=0,separateChildStderr=False,consumerExit=meta(ex),consumerLog=meta(whole),raw=meta(raw)))
 i=g["node"](raw,b"",0,"corrected",load(oracle),pi);dump(root/"installed.receipt.json",i);need(i["controls"]==d["controls"] and i["witnesses"]==d["witnesses"],"actual current source/installed exact marker rows")
 w=r["plyGeometryWitness"]
 want=dict(sourceFixtureSha256=FIXTURE_PINS[FIXTURE][1],installedFixtureSha256=CANONICAL_INSTALLED[1],literalReplacements=6,inverseExact=True,tests=8,cases=i["witnesses"],explicitOrdinaryPlyGeometry=True,sourceCap=8388608,logicalNativeLimits=True,separateFromGaussian=True,independentGeometryId=True,noAutomaticNodeMaterial=True,invalidViewRawCalls=0,retainedOldReferenceExact=True,types=dict(fixtureSha256=FIXTURE_PINS[TYPES][1],resolutions=["Bundler","NodeNext"]))
 need(canon(w)==canon(want),"actual canonical installed witness and both strict declarations")
 for mode in ("Bundler","NodeNext"):need(whole.splitlines().count(("Packed strict declarations passed: "+mode).encode())==1,"actual installed strict "+mode)
 need(any(l.startswith(b"Verified packed consumer: ") for l in whole.splitlines()),"actual successful canonical installed package summary")
 compiler=repo/"packages/tria-web/node_modules/typescript/bin/tsc";n,b,e=capture(root,"typescript-version",["node",compiler,"--version"],repo);need(n==0 and b==b"Version 6.0.2\n" and not e,"actual existing pinned source TS compiler")
 source_types={}
 with tempfile.TemporaryDirectory(prefix="r75-ply-source-types-") as tmp:
  for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
   cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(repo/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(repo/"packages/tria-web/src/gpu.ts")]}),files=[str(repo/TYPES)]);p=Path(tmp)/(res+".json");dump(p,cfg);(root/("source-types-"+res+".json")).write_bytes(p.read_bytes());n="source-types-"+res;capture(root,n,["node",compiler,"--project",p,"--pretty","false"],repo);source_types[res]=guard_receipt(root,n,g,oracle,"types","corrected");dump(root/(n+".receipt.json"),source_types[res])
 dump(root/"ply-geometry-join.json",dict(allExact=True,source=d,installed=i,currentCanonicalWitness=w,priorExactControls=True,allEightCases=True,strictModes=["Bundler","NodeNext"],strictSource=source_types))

def manifest(root):
 files={}
 for p in sorted(root.rglob("*")):
  need(not p.is_symlink(),"unsafe evidence path")
  if p.is_dir():continue
  need(p.is_file() and p.name!="manifest.json","evidence member");files[p.relative_to(root).as_posix()]=meta(p.read_bytes())
 dump(root/"manifest.json",dict(files=files,scope="R75 supplemental corrected PLY proof; complete or partial actual"))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ("repo","old-proof","out"):p.add_argument("--"+n,required=True,type=Path)
 p.add_argument("--source",required=True);p.add_argument("--source-tree",required=True);p.add_argument("--lane",choices=("native","web"),required=True)
 for n in ("sdk-log","sdk-exit","consumer-log","consumer-exit","archive","report","emission"):p.add_argument("--"+n,type=Path)
 a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();old=a.old_proof.resolve();need(not out.exists() and (not out.is_relative_to(repo) or a.lane=="web" and out==repo/"dist/r75-combined-fresh-web/ply-geometry"),"new exact evidence directory");out.mkdir(parents=True);rc=1
 try:
  lineage(repo,a.source,a.source_tree,out);old_proof(old,a.lane,out);oracle=(repo/ROOT/ORACLE).read_bytes();g={"__name__":"r75_frozen_ply_guard"};exec(compile((repo/ROOT/GUARD).read_bytes(),GUARD,"exec"),g)
  if a.lane=="native":native(repo,out,old,g,oracle)
  else:
   need(all(getattr(a,n) for n in ("sdk_log","sdk_exit","consumer_log","consumer_exit","archive","report","emission")),"actual enclosing source and installed canonical inputs");web(repo,a.source,out,old,g,oracle,a)
  dump(out/"summary.json",dict(classification="no_gap_observed",lane=a.lane));rc=0
 except Exception as e:dump(out/"summary.json",dict(classification="inconclusive",lane=a.lane,type=type(e).__name__,error=str(e)))
 finally:manifest(out)
 print(load((out/"summary.json").read_bytes())["classification"]);sys.exit(rc)
if __name__=="__main__":main()
