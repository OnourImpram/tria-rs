#!/usr/bin/env python3
"""Create helper-only continuation wrappers from immutable existing source; no product write."""
import pathlib,hashlib,sys,ast,json
src=pathlib.Path(sys.argv[1]);out=pathlib.Path(sys.argv[2]);assert not out.exists();out.mkdir(parents=True)
pins={'r59':'17b7a4cb274ed7ecb2db82bb916d75359ac022dd83fef12cf8a50e7a2f0945b8','r60':'8c7f8a5d91c7790a41ce8e7a82c2f3bb39e5e75e73be0e813ced3d21666b3594','r61':'a11a8bb60ddac35807217f24d312432b2b933bdc474705c2875a1fd6a3e885b7','r63':'b8d33e879545170fde1382dc458d71dd9bf7b395f58cdb7fbc2306004fe36297'}
H=lambda b:hashlib.sha256(b).hexdigest()
def remove(s,n):
    assert s.count(n)==1,n
    return s.replace(n,'')
result={}
for r,sha in pins.items():
    p=src/f'run-{r}-combined-gpu.sh';data=p.read_bytes();assert H(data)==sha,p
    s=data.decode()
    nested={'r59':'bash scripts/run-r58-combined-gpu.sh "$E/r58-retained"\n','r60':'bash scripts/run-r59-combined-gpu.sh "$E/r59-retained"\n','r61':'bash scripts/run-r60-combined-gpu.sh "$E/r60-retained"\n','r63':'bash scripts/run-r62-combined-gpu.sh "$E/r62-retained"\n'}[r]
    s=remove(s,nested)
    if r=='r60':
        s=remove(s,'capture joined python3 -B scripts/verify-r60-combined-gpu.py --root "$E" --out "$E/combined-verified.json"\n')
        s=remove(s,'printf \'R60_COMBINED_GPU_ALL_PASS\\n\' > "$E/terminal.txt"\n')
    elif r=='r61':
        s=remove(s,'capture joined python3 -B scripts/verify-r61-combined-gpu.py --root "$E" --out "$E/combined-verified.json"\n')
        s=remove(s,'printf \'R61_COMBINED_GPU_FAILURES %s\\n\' "$failures" > "$E/terminal.txt"\n')
    elif r=='r63':
        tail='capture joined python3 -B scripts/verify-r63-combined-gpu.py --root "$E" --out "$E/combined-verified.json"\nrc=$(cat "$D/joined.exit")\nprintf \'R63_COMBINED_GPU_FAILURES %s\\n\' "$((rc != 0))" > "$E/terminal.txt"\ntest "$rc" -eq 0\n'
        assert s.endswith(tail)
        s=s[:-len(tail)]+'''rc=0
for n in pure actual guard parity r8-temporal-lifecycle; do
    if [[ $(cat "$D/$n.exit") != 0 ]]; then rc=1; fi
done
test "$rc" -eq 0
'''
    n=f'run-{r}-tail.sh';(out/n).write_text(s)
    result[r]={'originalSha256':sha,'derivedSha256':H(s.encode()),'qualification':'Only prior nested wrapper invocation and cumulative join removed; exact actual selectors/guards preserved.'}
print(json.dumps(result,sort_keys=True,indent=2))
