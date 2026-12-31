#!/usr/bin/env python3
"""Independent offline OLD/NEW raw join; reuses the immutable original, no provider or GPU execution."""
import argparse,hashlib,json,os,re,stat,subprocess,sys,zipfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,"literal regular "+str(p));return p.read_bytes()
def main():
    a=argparse.ArgumentParser();a.add_argument("old",type=Path);a.add_argument("new",type=Path);a.add_argument("oracle",type=Path)
    x=a.parse_args();old,new,oracle=(q.resolve()for q in (x.old,x.new,x.oracle))
    ob=read(old)
    need(len(ob)==1372215 and H(ob)=="970061305ef3466b49782375808c779dc5957e1c2cc8fb8ff50a5d212bc709e0","exact actual original OLD V2 archive")
    need(H(read(oracle))=="f69010a39e09ec62fb90b89c028f75b11838d3c394b570c26ee12688adc7b2ad","frozen V2 oracle")
    with zipfile.ZipFile(old)as z:
        names=z.namelist();need(len(names)==len(set(names))==211 and z.testzip()is None,"exact CRC-clean old archive")
        need(all(not i.is_dir()and not stat.S_ISLNK(i.external_attr>>16)and not PurePosixPath(i.filename).is_absolute()and ".."not in PurePosixPath(i.filename).parts for i in z.infolist()),"regular old inventory")
        ledger={}
        for line in z.read("ROOT-SHA256SUMS").decode().splitlines():
            h,n=line.split("  ",1);n=n.removeprefix("./");need(n not in ledger and re.fullmatch("[0-9a-f]{64}",h),"unique OLD ledger");ledger[n]=h
        need(len(ledger)==210 and set(ledger)==set(names)-{"ROOT-SHA256SUMS"}and all(H(z.read(n))==h for n,h in ledger.items()),"actual OLD manifest")
        receipt=z.read("strict-old.json");need(H(receipt)=="24e33b44b63e464a2594a79910448eaabc8f66df958dc2add5b9b8f7116ae8bb","exact admitted OLD strict receipt")
        r=json.loads(receipt);need(r["phase"]=="legacy"and r["unresolved"]==28 and len(r["raw"])==201,"exact actual old outcome")
        q=subprocess.run([sys.executable,"-B",str(oracle),"--raw",str(new/"raw"),"--log",str(new/"test.log"),"--exit",str(new/"exit.txt")],capture_output=True)
        need(q.returncode==0 and not q.stderr and q.stdout==read(new/"strict-new.json"),"actual NEW same frozen oracle replay")
        nr=json.loads(q.stdout);need(nr["phase"]=="desired"and nr["unresolved"]==0 and len(nr["raw"])==201,"actual NEW desired")
        need(set(nr["raw"])==set(r["raw"]),"literal same raw inventory")
        expected={f"{m}-{p}-candidate.upload"for m in ("full1","full4")for p in ("repeat","camera","model","active","signed-zero","excess","shrink","regrow","sentinel","cap-repeat","typed-abort","backend-abort","portable-recovery","final-repeat")}
        changed=set();images=0
        for n in sorted(r["raw"]):
            before=z.read("raw/"+n);after=read(new/"raw"/n)
            need({"bytes":len(before),"sha256":H(before)}==r["raw"][n],"literal OLD "+n)
            need({"bytes":len(after),"sha256":H(after)}==nr["raw"][n],"literal NEW "+n)
            if before!=after:changed.add(n)
            if n.endswith(".rgba"):
                images+=1;need(before==after,"actual new pixel changed "+n)
        need(changed==expected and len(changed)==28 and images==99,"exact changed actual queue payloads only")
        print(json.dumps(dict(schema="tria-r105-morph-old-new-raw-join-v1",oldArchiveSha256=H(ob),oldReceiptSha256=H(receipt),newReceiptSha256=H(q.stdout),rawFiles=201,identical=173,identicalRGBA=images,changedQueuePayloads=sorted(changed),scope="Actual native software Vulkan only; no physical speed or hardware claim."),sort_keys=True,indent=2))
if __name__=="__main__":main()
