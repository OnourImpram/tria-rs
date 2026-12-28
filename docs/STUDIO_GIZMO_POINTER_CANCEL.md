# Studio: owner-bound gizmo interruption

Studio's viewport transform gizmo assigns a successful handle drag to the
pointer that began it. Only that pointer can move or normally complete the
drag. An additional touch during the drag does not orbit, pinch, pick, move
the gizmo, or end the owner's edit. A release from a retired gesture does not
pick or commit another edit.

For a static local binary glTF (GLB) import with no physics simulation,
pressing Escape while the viewport owns keyboard focus, a pointer cancel, or
unexpected loss of the owner's pointer capture restores the frozen
drag-start local transform. This is the complete translation, rotation and
scale snapshot, not an opposite translation approximation. The undo and
redo stacks remain unchanged. A normal owner release still uses the existing
single transform history command when a transform changed; its undo and redo
are unchanged.

Escape does not intercept an active input, button, select, textarea or
non-viewport focus. The native scene remains authoritative and existing
selection, hierarchy search, camera, edit commands and control focus remain
separate from pointer ownership. When the active source scene is replaced,
a stale pointer from the previous scene cannot complete a new scene edit.

This rollback is deliberately scoped to the static local GLB import. For
unsupported sources, including simulated built-in physics scenes, the
owner's cancel/capture-loss retains the previous completion behavior; it
does not claim rollback of simulated poses, velocities or forces. No public
Web SDK or renderer API, animation semantics, orbit/pinch policy outside a
gizmo gesture or hardware performance guarantee is added.

The native reference test exercises complete raw CPU frames and canonical
scene/GLB exports across cancellation and ordinary one-command undo/redo.
The frozen source-bound desktop and mobile browser observer requires
trusted input and compares complete raw frames, native document/export,
history branches, stale-release frame serial, and unchanged hierarchy,
keyboard and no-JavaScript controls. The native and browser observations are
separate; the direct reference is not substituted for actual browser
interaction.
