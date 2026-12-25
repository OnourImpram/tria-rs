# R22: accept genuine cross-realm unsigned texture bytes

Baseline checkout: `9fd8062ec14a09c53f46b895ca4724e0b73d0e77`.
The untouched generated modules at that checkout have SHA-256:
- CPU: `12234b3cabf9a83f263f9a9ec653933225bbe3e04130cf132dbd192377bfd41f`
- GPU-capable: `507b74feb4d7354e3febf0af8924fa63d00cd8db9312dcb69320e798d213cdcd`

Node v24.24.0, genuine separate JS realms via `node:vm`. `PixelSource.data`
documents Uint8Array or Uint8ClampedArray, but images.ts rejected both if
created outside the SDK's global realm, even though ArrayBuffer.isView
recognized the genuine typed array. No browser or iframe runtime is
claimed by this evidence; both tests wrapped the actual emitted WASM
modules and used their CPU readback for pixel equality.

The regression checks separate create and update for both documented
byte-view types and both modules. It constructs subarrays with nonzero
byte offsets and surrounding unrelated bytes, matches their exact
RGBA render against local-realm references, checks resize and both
brand and byte-length rejections. Wrong-brand inputs include signed and
wider arrays, DataView, spoofed Symbol.toStringTag on views/objects,
and a fabricated prototype. A real unsigned view with an overwritten
tag remains accepted because its internal brand is unchanged.
Rejected create/update calls leave the live texture's pixels, size,
and subsequent resource ID intact.

`red.txt`: exact baseline 0/10; eight valid create/update inputs
rejected, two malformed-layout tests rejected with wrong type error.
`green.txt`: exact same tests after wrapper-only patch 10/10.
`typecheck.txt`: tsc --noEmit passed.
`full-node.txt`: actual full SDK suite 173/173 passed.
No generated WASM, raw ABI, renderer, native source, or package
dependencies changed. The existing dimension and RGBA layout guards
remain in place; only the unsigned view type recognition is adjusted.
