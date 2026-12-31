#!/usr/bin/env python3
"""Strict actual positive native R103 supplemental suite. No build."""
import json,re,sys
from pathlib import Path
prefix='textures::r103_texture_read_region_tests::'
expected={
 'r103_selected_last_texel_of_large_legal_atlas':'R103_TEXTURE_READ_REGION_NATIVE_LARGE selected=4 packet=48 atlas=67125248 full_denied=true linear_level_zero=true owned=true',
 'r103_selected_rows_preserve_original_alpha_and_sampler':'R103_TEXTURE_READ_REGION_NATIVE_ROWS top_first=true alpha0_rgb=true exact_caps=true overflow_denied=true clone_unchanged=true owned=true',
 'r103_decoded_mips_admitted_and_compressed_placeholder_denied':'R103_TEXTURE_READ_REGION_NATIVE_STORAGE decoded_mips=3 level_zero=true compressed_placeholder_denied=true unchanged=true',
}
stdout,stderr,exitfile=map(Path,sys.argv[1:])
out=stdout.read_text();err=stderr.read_text()
assert exitfile.read_text()=='0\n'
assert not re.search(r'(^|\n)error(?:\[|:)',err)
assert out.splitlines().count('running 3 tests')==1
results=re.findall(r'^test (\S+) \.\.\. (R103_TEXTURE_READ_REGION_NATIVE_[^\n]+)\nok$',out,re.M)
assert len(results)==3 and len({n for n,_ in results})==3
assert dict(results)=={prefix+n:m for n,m in expected.items()}
assert len(re.findall(r'^test \S+ \.\.\. ',out,re.M))==3
assert len(re.findall(r'^ok$',out,re.M))==3
assert len(re.findall(r'^test result: ',out,re.M))==1
assert re.search(r'^test result: ok\. 3 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [0-9.]+s$',out,re.M)
assert sum('R103_TEXTURE_READ_REGION_NATIVE_' in l for l in out.splitlines())==3
print(json.dumps({'tests':3,'passed':3,'failed':0,'markers':dict(results)},sort_keys=True,indent=2))
