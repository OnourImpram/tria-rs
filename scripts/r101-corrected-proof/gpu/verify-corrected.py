#!/usr/bin/env python3
"""Join the corrected original GPU proof to the actual admitted old raw receipt."""
import argparse,hashlib,json,pathlib,re
def need(ok,what):
    if not ok: raise AssertionError(what)
def hashbytes(b):return hashlib.sha256(b).hexdigest()
def pin(b):return {"bytes":len(b),"sha256":hashbytes(b)}
p=argparse.ArgumentParser()
p.add_argument("--evidence",required=True)
p.add_argument("--old-receipt",required=True)
p.add_argument("--receipt",required=True)
args=p.parse_args();d=pathlib.Path(args.evidence)
oldraw=pathlib.Path(args.old_receipt).read_bytes()
need(pin(oldraw)=={"bytes":98625,"sha256":"e2a84a8c12c622011631df715876b49d4c0429937c70f82aee193c6541ba327c"},"actual admitted old receipt pin")
old=json.loads(oldraw)
need(old["classification"]=="strict_old_red_with_positive_actual_queue_and_readback" and old["exit"]==101,"actual old strict RED")
need(old["source"]["commit"]=="342bac267228bba7e51e1dcd91972f290fbd9ff7" and old["source"]["tree"]=="34348c7094e089c809130b720e2f0e62984bb5ce" and old["actualLog"]["sha256"]=="f1f4afaa5543e5cc98e493ace8f275f3f610f0dc5358f8b5ef1b0a84a6916311","actual old source and log identity")
curraw=(d/"independent-receipt.json").read_bytes();cur=json.loads(curraw)
need(cur["classification"]=="strict_corrected_actual_queue_and_readback" and cur["exit"]==0,"actual corrected strict GREEN")
m=json.loads((d/"metadata.json").read_bytes())
need(m==cur["source"],"fresh corrected source metadata")
need(m["parent"]==old["source"]["parent"]=="04604566bb3818e2dc8721cf27d21734ddabc000" and m["baseTree"]==old["source"]["baseTree"]=="067aa0537c9001a71e2251ed8ae2c8a498906c2a","same exact accepted parent")
need(m["tree"]=="2dc39a76ee0d248c95949d0735c2406705983a19" and m["productTree"]=="e5f7981569928dccd331c028be7d4350dd7643ff","exact corrected and product trees")
need(m["productPatchSha256"]=="38a0daab93933a353b3d9d462978c04dba0c5240857cfdac1e47a0a400678023" and m["observerPatchSha256"]=="6b9220b6d2197e98669fc73421caaf09387441f55322b8227b1dd9c440b375c9","exact product and observer pins")
need(m["oldProofCommit"]==old["source"]["commit"] and m["oldArtifact"]=={"id":18301178561,"bytes":2647131,"sha256":"d9e0851a9210b4e4f25ebca88edf835df0ad49aeb9b5e2a09accead25999849a"} and m["oldProviderLog"]=={"bytes":82208,"sha256":"c843390441b8388ae5b82041f77fb3e55bf7db47fc866132cb3cd2071ae6c83f"},"exact prior original evidence identity")
need(cur["frozenPhases"]==old["frozenPhases"],"unchanged frozen independent phase oracle")
oldfiles=old["rawFiles"];newfiles=cur["rawFiles"];need(len(oldfiles)==len(newfiles)==262 and set(oldfiles)==set(newfiles),"same complete raw inventory")
same={n for n in oldfiles if oldfiles[n]==newfiles[n]};diff=set(oldfiles)-same
need(len(same)==220 and len(diff)==42,"actual prior raw equalities")
images={n for n in oldfiles if n.endswith(".rgba")};refuploads={n for n in oldfiles if n.endswith("-reference.upload")};portable={n for n in oldfiles if "-portable-denial-" in n}
need(len(images)==128 and len(refuploads)==66 and len(portable)==2 and (images|refuploads|portable)<=same,"all original actual images, cold reference tables, portable preflight unchanged")
need(all(n.endswith("-candidate.upload") and n not in portable for n in diff),"only intended candidate write payloads differ")
modes={}
for mode in ("full1","full4"):
    x,y=old["modes"][mode],cur["modes"][mode]
    need((x["calls"],x["bytes"],x["unresolved"])==(33,19726528,21) and (y["calls"],y["bytes"],y["unresolved"])==(18,10293760,0),"actual mode totals")
    need(x["referenceBytes"]==y["referenceBytes"]==19726528 and len(x["results"])==len(y["results"])==33,"all original same reference work")
    changes=[]
    for a,b in zip(x["results"],y["results"]):
        n=a["phase"]
        need(n==b["phase"] and all(a[k]==b[k] for k in ("rows","capacity","oracle","reference","image","actualAbort")),"exact original scenario/reference/image/fault")
        rawname=f"{mode}-{n}-candidate.upload"
        aobs,bobs=a["observed_from_trace"],b["observed_from_trace"]
        need((rawname in diff)==(aobs!=bobs),"actual trace and original raw difference")
        if aobs!=bobs:changes.append({"phase":n,"old":aobs,"corrected":bobs})
    need(len(changes)==21,"exact old mismatch closures per mode")
    modes[mode]={"oldCalls":x["calls"],"correctedCalls":y["calls"],"oldBytes":x["bytes"],"correctedBytes":y["bytes"],"differenceBytes":x["bytes"]-y["bytes"],"closedOldMismatches":x["unresolved"],"changes":changes}
unit=(d/"unit.log").read_bytes();ut=unit.decode("utf-8","strict")
need((d/"unit.exit").read_text().strip()=="0","actual isolated unit exit 0")
need(len(re.findall(r"running 1 test",ut))==1 and re.search(r"test draw_upload::tests::native_skin_matrix_mirror_preserves_exact_64_byte_rows_and_cap \.\.\. ok",ut) is not None,"actual named new unit")
need(re.search(r"test result: ok\. 1 passed; 0 failed;",ut) is not None and "panicked at" not in ut and "could not compile" not in ut,"actual unit success not skip")
result={"classification":"strict_corrected_actual_gpu_with_prior_original_byte_comparison","source":m,"oldActualReceipt":pin(oldraw),"correctedActualReceipt":pin(curraw),"actualUnit":pin(unit),"rawSameCount":len(same),"rawChangedCount":len(diff),"all128ActualImagesByteExact":True,"all66ReferenceUploadTablesByteExact":True,"same":sorted(same),"changed":sorted(diff),"modes":modes,"scope":"Actual software llvmpipe CPU Vulkan Full1/Full4 queue-call counts and byte payloads; independent source-bound exact image readbacks. No physical GPU, timing or VRAM claim."}
pathlib.Path(args.receipt).write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(result["classification"],"raw exact",len(same),"raw changed intended",len(diff),"all 128 actual RGBA images and 66 reference tables byte-exact")

