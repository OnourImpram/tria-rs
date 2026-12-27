#!/usr/bin/env python3
"""Check exact downloaded admitted legacy artifact content, not a new old run."""
from pathlib import Path, PurePosixPath
import argparse,hashlib,json,re

def h(b):return hashlib.sha256(b).hexdigest()
def row(b):return dict(bytes=len(b),sha256=h(b))
def need(ok,why):
    if not ok:raise AssertionError(why)

p=argparse.ArgumentParser()
p.add_argument("old",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
need(a.old.is_dir() and not a.out.exists(),"literal prior original directory/fresh receipt")
manifest=(a.old/"MANIFEST.sha256").read_bytes()
need(row(manifest)==dict(bytes=9008,sha256="b804d6be8af0d82e7e8a4bddac9209fc2fa410780ee9a9dc467fccec8d25b77c"),
     "exact previously admitted legacy archive member manifest")
pins={}
for line in manifest.decode("ascii").splitlines():
    sha,sep,n=line.partition("  ");path=PurePosixPath(n)
    need(sep and re.fullmatch(r"[0-9a-f]{64}",sha) and n==str(path) and not n.startswith("/")
         and ".." not in path.parts and "\\" not in n and n not in pins,"safe unique legacy member")
    pins[n]=sha
need(len(pins)==99 and list(pins)==sorted(pins),"complete99 old manifest members")
all_files={p.relative_to(a.old).as_posix() for p in a.old.rglob("*") if p.is_file()}
need(all_files==set(pins)|{"MANIFEST.sha256"} and all(not p.is_symlink() for p in a.old.rglob("*")),"exact100 extracted old original members")
for n,sha in pins.items():
    need(h((a.old/n).read_bytes())==sha,"literal actual old raw/metadata "+n)
oldguard=(a.old/"verified.json").read_bytes()
need(row(oldguard)==dict(bytes=31240,sha256="21dc9b1bd21e71a5181db7bf61438997903adfff85189b17a290c3888beda4a1"),"exact prior actual hosted guard")
need((a.old/"runner.exit").read_bytes()==b"0\n" and (a.old/"test.exit").read_bytes()==b"101\n","actual legacy expected terminal")
need(h((a.old/"helper.commit").read_bytes())=="3a53ff5e322f564c7b1dedea7f50bc85a2b9eb388d38f83fdf0a6d6d08c5e84f"
     and h((a.old/"canonical.commit").read_bytes())=="1f1d4a42e4764f8a1780fe040756551f3141e1eac36446c2197177fa9564cf69"
     and h((a.old/"accepted.commit").read_bytes())=="35945163891aafa02129423429366d7169bb53b6782c420a96eeaccd2750e1cd",
     "exact old literal commit artifacts")
prior=json.loads(oldguard)
need(prior["verified"] and prior["actualExit"]==101 and prior["phase"]=="legacy" and prior["unresolved"]==20
     and prior["healthyRows"]==23 and len(prior["trace"])==43 and len(prior["rawMembers"])==79
     and len(prior["images"])==36,"actual independently admitted scoped old red")
for n,v in prior["rawMembers"].items():need(row((a.old/"raw"/n).read_bytes())==v,"actual full old raw member receipt "+n)
out=dict(verified=True,oldRun=52103142136,oldJob=161108549160,oldArtifact=17973985565,
         oldOriginalZip=dict(bytes=1977899,sha256="0f9c0c3aeeb4d86fa02ca11c83c7826d5f1e218b1dc7a1d9811b62f052b7b4b5"),
         oldIndependentReceipt=dict(bytes=57463,sha256="f09c0ead2889d037ef82869ef54844b0136707c016e8ddc15ef36ad9f42b319e"),
         manifest=row(manifest),hostedGuard=row(oldguard),verifiedMembers=100,rawMembers=prior["rawMembers"],
         actualOldExit=101,oldRunnerExit=0,oldTargetObservations=20,oldHealthyObservations=23,
         qualification="Same run/artifact downloaded member contents matched admitted exact old manifest. No old native execution and no transfer of a new original ZIP claimed.")
a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print("R80 exact admitted legacy artifact member proof PASS 100 files, 79 raw")
