#!/usr/bin/env python3
"""Compare complete guarded R60 native old/new raw identities without rendering."""
import argparse,hashlib,json
from pathlib import Path
OLD_SHA='608c537fd1062efd9e97b031278a3dccfe9a020a4bf0e23ea362fb28c8fcbeab'
def need(v,m):
    if not v: raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser()
    for n in ('old','new','out'):p.add_argument('--'+n,required=True,type=Path)
    a=p.parse_args()
    try:
        old_raw=a.old.read_bytes();new_raw=a.new.read_bytes()
        need(len(old_raw)==53002 and sha(old_raw)==OLD_SHA,'exact prior actual guarded red receipt')
        old=json.loads(old_raw);new=json.loads(new_raw)
        for r,label,mode,rc in ((old,'red',2,101),(new,'green',0,0)):
            need(r['verified'] is True and r['expected']==label and r['redModes']==mode and r['exit']==rc and (r['validPairs'],r['rgba'],r['diagnostics'],r['rawFiles'])==(132,264,80,344),'complete actual guarded '+label)
            need(len(r['cases'])==2 and all(c['mode']==i and c['priorVariants']==33 and c['rejected']==40 and c['allRecovered'] is True for i,c in enumerate(r['cases'])),'both exact actual tier controls '+label)
        need(all(c['pending']==list(range(1,41)) for c in old['cases']),'actual old cumulative rejected-program history')
        # The narrow next-admitted-attempt cleanup retains the current failed
        # entry only; it does not add an immediate-failure resource policy.
        need(all(c['pending']==[1]*40 for c in new['cases']),'actual next-attempt bounded policy, exactly one current pending')
        names=set(old['raw']);need(names==set(new['raw']) and len(names)==344,'exact old/new raw inventory')
        images={n for n in names if n.endswith('.rgba')};errors={n for n in names if n.endswith('.txt')}
        need(len(images)==264 and len(errors)==80 and all(old['raw'][n]==new['raw'][n] for n in images),'all complete old/new RGBA digests byte-exact')
        need(all(old['raw'][n]==new['raw'][n] for n in errors),'all exact old/new own backend diagnostics')
        r={'verified':True,'oldReceiptSha256':sha(old_raw),'newReceiptSha256':sha(new_raw),'sameReportedAdapter':old['actualAdapters']==new['actualAdapters'],'rgbaExact':264,'diagnosticsExact':80,'rawFiles':344,'oldPendingPerMode':40,'newPendingPerMode':1,'oldSubmittedPreserved':33,'scope':'These exact actual native image/diagnostic buffers and cache entries only; no driver memory, timing, general failure or cross-host causality claim'}
    except Exception as e:
        r={'verified':False,'error':str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print(json.dumps(r,sort_keys=True));raise SystemExit(0 if r['verified'] else 1)
if __name__=='__main__':main()
