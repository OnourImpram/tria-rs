> Historical scope. Updated in [ADR 0007](0007-frame-and-distribution.md).

# ADR 0002: Layering and runtime boundaries

- Status: Proposed
- Date: 2026-12-14

## Decision

Use a layered architecture: math/foundation → scene/resource model → render extraction and graph → backend → platform adapters. Keep scene authoring independent of wgpu and separate mutable authoring data from immutable frame data.

## Rationale

This reduces backend coupling, enables native and browser targets, and gives the renderer a data-oriented representation suitable for culling, sorting and batching.

## Consequences

- Public scene types must not expose backend handles.
- Resource registries own GPU objects and define explicit destruction semantics.
- Browser bindings should exchange batches rather than invoke JS per object.
- ECS integrations remain optional adapters.
