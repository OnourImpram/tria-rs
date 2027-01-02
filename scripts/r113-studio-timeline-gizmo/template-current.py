#!/usr/bin/env python3
"""Exact R113 product-template inverse. Historical observers remain immutable."""
import hashlib
H=lambda b:hashlib.sha256(b).hexdigest()
CURRENT='a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246'
HISTORICAL='c71d3af966a397e856081234b7c3c72243bc34149bfc8135232e6d7143d41cda'
PAIRS=(
 (b'  const orbitYaw = mode === 10 ? (capturedOrbitYaw ?? (yaw + t * 0.22)) : yaw;\n',b'  const orbitYaw = mode === 10 ? yaw + t * 0.22 : yaw;\n'),
 (b'  lastOrbitYaw = orbitYaw; // Match the native camera used for the next admitted pointer.\n',b''),
 (b'let lastOrbitYaw = null, capturedOrbitYaw = null;\n',b''),
 (b'  if (capturedOrbitYaw !== null && capturedOrbitYaw !== yaw + t * 0.22) dirty = true;\n  capturedOrbitYaw = null;\n',b''),
 (b'        capturedOrbitYaw = mode === 10 ? lastOrbitYaw : null;\n',b''),
)
def previous_template(current):
    assert H(current)==CURRENT
    for new,old in PAIRS:
        assert current.count(new)==1
        current=current.replace(new,old,1)
    assert H(current)==HISTORICAL
    return current
