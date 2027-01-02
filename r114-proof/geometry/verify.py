"""Independent ordinal oracle for actual native debug/release and r188 visibility."""
import ast, hashlib, json, re, sys
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()

def check(phase, stdout, stderr, status, reference):
    assert phase in ('old','new')
    baseline=[64*g+l for g in range(0,16,2) for l in range(4,64)]
    edited=baseline[:60]+[196]+list(range(68,128))+baseline[60:]
    legacy=[64*g+l for g in range(16) for l in (0,*range(4,64))]
    old_edited=legacy.copy();old_edited.remove(196);old_edited.insert(61,196)
    old_restored=legacy.copy();old_restored.remove(196);old_restored.insert(244-1,196)
    # At group3 tail: four original groups of 61, minus its removed leaf.
    assert old_restored[243]==196
    wanted={'baseline':baseline,'edited':edited,'restored':baseline,
            'healthy-tag-layer':[1,4],'healthy-all-layers':[1,4,2,3],
            'healthy-no-layer':[],'healthy-parent-sidecar':[0,1,4,2]}
    old=dict(wanted,baseline=legacy,edited=old_edited,restored=old_restored)
    ref=json.loads(reference)
    assert ref==dict(revision='188',archiveSha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9',
      coreSha256='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7',
      sourceSha256='14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7',
      baseline=baseline,edited=edited,restored=baseline)
    text=stdout.decode(); rows={}
    for m in re.finditer(r'R114_QUERY ([\w-]+) actual=(\[[^\n]*?\]) expected=(\[[^\n]*?\])$',text,re.M):
        label=m[1];assert label not in rows and label in wanted
        actual,expected=ast.literal_eval(m[2]),ast.literal_eval(m[3])
        assert expected==wanted[label] and actual==(old if phase=='old' else wanted)[label], label
        rows[label]=actual
    assert set(rows)==set(wanted)
    assert text.count('running 2 tests')==1
    target='inherited_visibility_and_reparented_large_tagged_scene'
    healthy='visible_tree_preserves_metadata_layer_tag_and_dfs_controls'
    for name,outcome,labels in [(target,'FAILED' if phase=='old' else 'ok',('baseline','edited','restored')),
                                (healthy,'ok',('healthy-tag-layer','healthy-all-layers','healthy-no-layer','healthy-parent-sidecar'))]:
        pattern=r'^test '+name+r' \.\.\. '+r'\n'.join(r'R114_QUERY '+label+r' actual=\[[^\n]*\] expected=\[[^\n]*\]' for label in labels)+r'\n'+outcome+r'$'
        assert len(re.findall(pattern,text,re.M))==1
    assert status==('101' if phase=='old' else '0')
    if phase=='old':
        assert re.search(r'test result: FAILED\. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out;',text)
        assert stderr.count(b'authored ancestor and local visibility')==1 and stderr.count(b'panicked at')==1
        assert target in stderr.decode()
    else:
        assert re.search(r'test result: ok\. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;',text)
        assert b'panicked at' not in stderr
    return dict(phase=phase,counts={k:len(v) for k,v in rows.items()},stdoutSha256=sha(stdout),stderrSha256=sha(stderr),referenceSha256=sha(reference))

if __name__=='__main__':
    phase,out,err,status,ref=sys.argv[1:]
    print(json.dumps(check(phase,Path(out).read_bytes(),Path(err).read_bytes(),Path(status).read_text().strip(),Path(ref).read_bytes()),sort_keys=True))
