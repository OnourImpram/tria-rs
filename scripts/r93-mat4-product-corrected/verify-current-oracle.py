#!/usr/bin/env python3
"""Verify frozen normalized Mat4 fixture with already admitted exact Fraction oracle."""
import json,subprocess,sys,hashlib,os
from pathlib import Path
HERE=Path(__file__).resolve().parent;P=json.loads((HERE/'current-pins.json').read_bytes())
R=Path.cwd();n='crates/tria/tests/r93_mat4_product.rs'
assert P['status']=='bound_exact_normalized_and_formatter'
b=(R/n).read_bytes();pins=P['focusedNormalized']['files'][n]
assert len(b)==pins['bytes'] and hashlib.sha256(b).hexdigest()==pins['sha256']
g=lambda *a:subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
assert b==g('show',P['normalized']+':'+n)==g('show','HEAD:'+n)
# No source projection accepted by default. If actual formatter syntax
# changes the parser seam, root must authorize and pin a narrow separate
# exact inverse; never alter the old oracle or frozen assertions.
assert P['fixtureOracleProjection']=='none_frozen_oracle_accepts_exact_normalized'
x=subprocess.check_output(['python3','-B',str(HERE/'old/oracle.py'),'--fixture',str(R/n)])
assert x==(HERE/'old/expected.json').read_bytes()
sys.stdout.buffer.write(x)
