# ADR 0006 — Scene identities, pose ownership and immutable picking

Accepted on 2026-12-15 for the CPU foundation.

## Decision

A process-wide monotonic allocator issues opaque 64-bit node IDs. A scene alone owns its topology. The edit guard exposes local transform, visibility and naming changes while preserving its private links. Child and root order determines traversal, regardless of the numeric IDs.

Animation tracks bind to live IDs after scene selection. A pose stages local edits and validates every target before committing. The mixer owns a sparse copy of the original rest properties. Skin palettes consume immutable world snapshots and produce mesh-local transforms. A frame picker borrows the frame, indexes instance bounds and shares a triangle hierarchy across instances of one mesh allocation.

## Reasons

A per-scene counter starting at zero can accidentally resolve an animation target from a different scene. Exposing an unrestricted mutable node lets a caller swap a node out of its own graph. Both operations can create valid-looking but inconsistent render output. Keeping the identity and structural links under a single owner closes these failure modes. Computing a pose against a fixed reference avoids repeated partial blends accumulating drift.

## Consequences

- Node numbers are environment-local diagnostics. An asset stores its source indices and resolves them for each scene.
- Reparenting that preserves world pose is fallible when the new local transform would contain shear. Failure leaves all links and transforms unchanged.
- Callers that saved a mutable node reference must now bind the guard with `let mut`.
- Snapshot extraction currently visits every node. Refitting bounds or caching dirty transforms could reduce rebuild work for large, sparsely changing scenes.
- Triangles and world bounds are indexed only for the lifetime of a snapshot. Deformation, instance edits or a new frame require a fresh picker. Geometric picking ignores material alpha.

See [scene and animation contracts](../SCENE_AND_ANIMATION.md) and [numerical validation](../NUMERICAL_VALIDATION.md).
