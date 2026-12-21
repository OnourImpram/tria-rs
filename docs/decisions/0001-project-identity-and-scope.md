# ADR 0001: Project identity and scope

- Status: Accepted
- Date: 2026-12-14

## Decision

The project is named **Tria.rs**. It is an independent Rust-native 3D graphics framework, not a Three.js transpiler and not a port of Three.js source code.

## Context

Three.js is used as a capability reference. Rust's ownership, type system and concurrency model should inform the design rather than be retrofitted onto JavaScript object semantics.

## Consequences

- API compatibility with Three.js is not a goal.
- Capability parity is tracked as a reference matrix, not as an implementation mandate.
- Rust-native ergonomics and explicit resource lifetimes take precedence.
- A future JavaScript/TypeScript adapter is an integration layer, not the core architecture.
