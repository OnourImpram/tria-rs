#!/usr/bin/env python3
"""Verify project and dependency payloads after extracting the archive."""
import hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
rows=(root/'SHA256SUMS').read_text(encoding='utf8').splitlines()
for row in rows:
    digest,name=row.split('  ',1)
    path=(root/name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise SystemExit('Entry missing or unsafe: '+name)
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
            raise SystemExit('Changed: '+name)
print('Matched',len(rows),'SHA-256 digests')
