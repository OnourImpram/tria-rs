#!/usr/bin/env python3
"""Exact R68 corrected source/resource/complete raw proof, fail-closed partial evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

H=Path(__file__).resolve().parent
O=H.parent/"r68-shadow-map-old"
M=runpy.run_path(str(O/"verify-r68-shadow-map-old-manifest.py"))
P=M["PRIMARY"]
OLD_HELPER="aa6ab868b1c416982986da29fef7ef0f846e6265"
OLD_TREE="d788ddc32e9098b2c7ccef34942b42963c6aeb62"
OLD_TEST="388ba9a22aeec200aa1685ce564ce48028dfb9fc"
OLD_TEST_TREE="17a09126d4a7767258866200c02777c3e5dec0f0"
OLD_BASE="ad845e7d3c6435d3fa74d65a88683f8d4a88ab49"
OLD_BASE_TREE="be664522efa33ff16afde0b61bfc7d49a16d279e"
OLD_MANIFEST="9b74c15479fcbed0542b3bbc980bdca084a854ab1089f8363d2a9023903e4e96"
OLD_PRIMARY="b4a67d6c8e94b3124a73e0e21e8cd87a5d2290cd11d174a086d753fd0391f677"
OLD_PINS="c23ca75cb8263d295aeacd0ed8ee7548fb68e53c4e6b178acb574bad398f53e5"
OLD_SOURCE_FILES={
    "run-lane.sh":"392525e6863d4d28de4a37a6d721bd92f84f155cc49fc2b90d7ebba1e016d544",
    "source-and-helper.sha256":OLD_PINS,
    "verify-r68-shadow-map-old-manifest.py":"56ce280f92d69d7d53f7b0c7eb8bf7c9420f4fde7bdb14155eebbb85760abbdf",
    "verify-r68-shadow-only-maps.py":"10e51136741d0d4516c3b63c15a728b17bfafe29b508eb62bb6200289adc49e4",
}
HEX40=re.compile(r"[0-9a-f]{40}")
HEX64=re.compile(r"[0-9a-f]{64}")
STEMS=("identity-check","source-check","old-replay","synthetic","gpu","guard")
N=P["N"]


def need(ok,why):
    if not ok:raise AssertionError(why)


def sha(b):return hashlib.sha256(b).hexdigest()


def row(b):return dict(bytes=len(b),sha256=sha(b))


def dump(r):return (json.dumps(r,sort_keys=True,indent=2)+"\n").encode()


def git(source,*a):
    return subprocess.check_output(["git","-C",str(source),*a],
                                   env={**os.environ,"GIT_SHALLOW_FILE":"/dev/null"})


def direct_pin_lines(pins):
    names=[];rs={}
    for line in pins.decode().splitlines():
        digest,n=line.split("  ",1);path=Path(n)
        need(HEX64.fullmatch(digest) and n and not path.is_absolute() and ".." not in path.parts
             and path.as_posix()==n and n not in rs,"strict unique source pin row")
        names.append(n);rs[n]=digest
    return names,rs


def old_proof(root,source):
    g=lambda *a:git(source,*a)
    need(g("rev-parse",OLD_HELPER+"^{tree}",OLD_HELPER+"^",OLD_HELPER+"~1^{tree}",
           OLD_HELPER+"^^",OLD_HELPER+"~2^{tree}").decode().splitlines()==
         [OLD_TREE,OLD_TEST,OLD_TEST_TREE,OLD_BASE,OLD_BASE_TREE],"exact old direct lineage")
    for commit,parent in ((OLD_HELPER,OLD_TEST),(OLD_TEST,OLD_BASE)):
        need([l for l in g("cat-file","-p",commit).decode().splitlines() if l.startswith("parent ")]==
             ["parent "+parent],"old sole direct parent")
    for n,d in OLD_SOURCE_FILES.items():
        b=(O/n).read_bytes()
        need(sha(b)==d and g("show",OLD_HELPER+":scripts/r68-shadow-map-old/"+n)==b,
             "old exact helper source "+n)
    pin=O/"source-and-helper.sha256"
    names,rs=direct_pin_lines(pin.read_bytes())
    need(len(names)==39 and sum(n.startswith("scripts/r68-shadow-map-old/") for n in names)==3,
         "old exact source/helper pin count")
    for n,d in rs.items():
        b=g("show",OLD_HELPER+":"+n)
        need(sha(b)==d,"old exact archived source pin "+n)
        if not n.startswith("scripts/r68-shadow-map-old/"):
            need(g("show",OLD_TEST+":"+n)==b,"old helper unchanged test source "+n)
    files=M["hashes"](root)
    need(len(files)==101,"all101 old artifact files")
    got=files.pop("scope-manifest.json")
    m=(root/"scope-manifest.json").read_bytes()
    need(got==row(m) and sha(m)==OLD_MANIFEST,"exact previous independently admitted old manifest")
    need(sha((root/"verified.json").read_bytes())==OLD_PRIMARY,"exact prior primary receipt")
    proof=M["verify"](root,pin,files)
    need(dump(dict(verified=True,complete=True,proof=proof,files=files))==m,
         "literal independent replay of all previous old proof bytes")
    need(proof["source"]=={"helper":OLD_HELPER,"test":OLD_TEST,"testTree":OLD_TEST_TREE,
                           "base":OLD_BASE,"baseTree":OLD_BASE_TREE} and proof["helperTree"]==OLD_TREE,
         "old direct source and receipt binding")
    need((proof["oldModes"],proof["rawCount"],proof["rawBytes"],proof["coldUploads"],
          proof["coldSideMaps"],proof["coldSideLogicalBytes"])==(3,78,78*N,65,64,1398016),
         "actual old resource and raw scope")
    return dict(verified=True,providerRun=51937541650,providerJob=160580439120,
                providerArtifact=17908480219,providerOriginalBytes=97351,
                providerOriginalSha256="457f151bdc156c5a703e33fe80f891fd7c67fca8780aab742f7bdbc4dfd5a200",
                archivedOriginalManifestSha256=OLD_MANIFEST,primaryReceiptSha256=OLD_PRIMARY,
                proof=proof,qualification="Existing actual old provider artifact contents from exact manifest; no old rerender.")


def current_expected():
    raw={f"raw/{mode}-{role}.rgba" for mode,_,_ in P["MODES"] for role in P["ROLES"]}
    meta={f"{s}.{e}" for s in STEMS for e in ("log","exit")}
    meta|={"source-identity.txt","expected-source.txt","helper-tree.txt","source-pins.sha256",
           "icd-path.txt","icd.sha256","icd.json","rustc.txt","cargo.txt","mesa.txt",
           "old-replay.json","verified.json","terminal.txt"}
    need((len(raw),len(meta))==(78,25),"exact new scope inventory")
    return raw,meta


def current_source(root,source,pins):
    identity=(root/"source-identity.txt").read_text()
    keys=("helper","product","productTree")
    ls=identity.splitlines()
    need(len(ls)==3 and identity.endswith("\n") and all(x.startswith(k+"=") and HEX40.fullmatch(x[len(k)+1:])
        for k,x in zip(keys,ls)),"strict corrected direct identity")
    need(identity==(root/"expected-source.txt").read_text() and (root/"identity-check.log").read_bytes()==b"",
         "exact expected source identity")
    values=dict(x.split("=",1) for x in ls)
    tree=(root/"helper-tree.txt").read_text()
    need(tree.endswith("\n") and HEX40.fullmatch(tree[:-1]),"current helper tree")
    g=lambda *a:git(source,*a)
    need(g("rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}").decode().splitlines()==
         [values["helper"],tree.strip(),values["product"],values["productTree"]],
         "actual exact current helper/product Git identities")
    need([l for l in g("cat-file","-p","HEAD").decode().splitlines() if l.startswith("parent ")]==
         ["parent "+values["product"]],"current helper sole product parent")
    b=pins.read_bytes()
    need((root/"source-pins.sha256").read_bytes()==b,"exact actual current source/helper pin file")
    names,rs=direct_pin_lines(b)
    helper=lambda n:n.startswith(("scripts/r68-shadow-map-old/","scripts/r68-shadow-map-corrected/"))
    need(len(names)==42 and sum(helper(n) for n in names)==6,
         "exact36 current source plus6 helper pins")
    for n,d in rs.items():
        payload=g("show","HEAD:"+n)
        need(sha(payload)==d and (source/n).read_bytes()==payload,"exact current direct path "+n)
        if not helper(n):
            need(g("show",values["product"]+":"+n)==payload,"helper did not change current product source")
    need((root/"source-check.log").read_text()=="".join(n+": OK\n" for n in names),
         "exact current source pin check log")
    return dict(source=values,helperTree=tree.strip(),sourcePinsSha256=sha(b),sourcePinsCount=len(names))


def manifest_proof(root,source,pins,files):
    current_raw,meta=current_expected()
    prior={n for n in files if n.startswith("prior/")}
    need(len(prior)==101 and set(files)==prior|current_raw|meta and len(files)==204,
         "complete old and new actual file inventory")
    for n in STEMS:
        need((root/f"{n}.exit").read_text()=="0\n","exact current selected exit "+n)
    identity=current_source(root,source,pins)
    old=old_proof(root/"prior",source)
    need((root/"old-replay.json").read_bytes()==dump(old) and
         (root/"old-replay.log").read_text()=="R68_SHADOW_MAP_OLD_REPLAY PASS 78\n",
         "literal previous old proof replay")
    need((root/"synthetic.log").read_text()=="R68_SHADOW_MAP_SYNTHETIC_PASS positives=4 negatives=14; not native evidence\n",
         "exact pure primary controls")
    need((root/"terminal.txt").read_text()=="R68_SHADOW_MAP_CORRECTED old=0 gpu=0 guard=0\n",
         "actual complete independent old/current terminal")
    rustc,cargo=(root/"rustc.txt").read_text(),(root/"cargo.txt").read_text()
    need(rustc.startswith("rustc 1.101.0 ") and "release: 1.101.0\n" in rustc and cargo.startswith("cargo 1.101.0 "),
         "actual pinned native toolchain")
    icd=(root/"icd-path.txt").read_text().strip()
    need(icd.startswith("/usr/share/vulkan/icd.d/lvp_icd") and icd.endswith(".json") and
         (root/"icd.sha256").read_text()==f"{sha((root/'icd.json').read_bytes())}  {icd}\n","actual software Vulkan ICD bytes")
    need(all(n in (root/"mesa.txt").read_text() for n in ("mesa-vulkan-drivers","libvulkan1","libgl1-mesa-dri")),
         "actual Mesa package inventory")
    old_receipt=json.loads((root/"prior/verified.json").read_bytes())
    new_receipt=P["verify"]((root/"gpu.log").read_text(),root/"raw","corrected",0)
    new_receipt["priorParity"]=P["prior_exact"](root/"raw",root/"prior/raw",old_receipt,new_receipt)
    new_receipt["priorReceiptSha256"]=OLD_PRIMARY
    b=(root/"verified.json").read_bytes()
    need(b==dump(new_receipt),"literal independent current full primary receipt replay")
    need((new_receipt["oldModes"],new_receipt["rawCount"],new_receipt["rawBytes"],
          new_receipt["coldSideMapCount"],new_receipt["coldSideLogicalBytes"])==(0,78,78*N,0,0),
         "genuine corrected exact resource target")
    need(new_receipt["priorParity"]=={"exact":True,"retained":78,"bytes":78*N} and
         {Path(n).name:files[n] for n in current_raw}==new_receipt["raw"],
         "all78 complete current and previous raw bytes exactly equal")
    return dict(**identity,previousOld=old,correctedPrimaryReceiptSha256=sha(b),
                oldRaw=78,currentRaw=78,totalRaw=156,rawBytesPerArm=78*N,
                coldUploads=1,coldSideMaps=0,coldSideLogicalBytes=0,retainedRgba=78,
                oldModes=3,correctedOldModes=0,
                qualification="Exact same-backend whole old/current raw bytes; actual native allocation descriptors and logical decoded payload only, not driver memory or latency.")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("old","manifest"),required=True)
    for n in ("root","source","out"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--pins",type=Path)
    a=p.parse_args()
    need(a.root.is_dir() and not a.root.is_symlink() and not a.out.exists(),"fresh scoped evidence")
    if a.mode=="old":
        need(a.pins is None,"old replays immutable pin file")
        r=old_proof(a.root,a.source)
        a.out.write_bytes(dump(r));print("R68_SHADOW_MAP_OLD_REPLAY PASS 78");return 0
    need(a.pins and a.out==a.root/"scope-manifest.json","fresh exact corrected manifest")
    files={}
    try:
        files=M["hashes"](a.root)
        r=dict(verified=True,complete=True,proof=manifest_proof(a.root,a.source,a.pins,files),files=files)
    except Exception as e:
        r=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(r))
    print("R68_SHADOW_MAP_CORRECTED_MANIFEST",r["verified"],len(files))
    return 0 if r["verified"] else 1


if __name__=="__main__":raise SystemExit(main())
