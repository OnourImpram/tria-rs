> Historical scope. Updated in [ADR 0007](0007-frame-and-distribution.md).

# ADR 0004: Resource-Aware Render Graph

- Status: accepted as an initial CPU planning model.
- Date: 2026-12-14

Passes declare resource reads, writes or read-modify-writes. Compilation derives RAW/WAR/WAW edges
in pass declaration order, combines explicit dependencies and creates a deterministic topological plan.
It does not emit GPU barriers, allocate transient resources, schedule queues or execute callbacks.
