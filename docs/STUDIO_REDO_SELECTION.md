# Studio: Undo/Redo and retired selection

When **Hide Selected** soft-deletes a branch, Studio removes its logical
hierarchy identities from the active scene. Undo makes the hidden branch
available again, and you may select it or a descendant. If you then Redo the
Hide, Studio clears that now-retired selection and its gizmo target just as
direct Hide does. The Picked label returns to “—”, and the hierarchy no
longer indicates a selection.

This matters if the temporary Material Inspector PBR override is enabled.
With no live selection its existing scope is all eligible shaded scene
draws; it must not silently continue filtering draws by an ID that Redo
retired. The override setting itself is not changed. Authored material and
visibility values, hierarchy identities of unrelated live nodes, current
camera and history stacks remain unchanged.

A different operation, the authored local visibility toggle, does not retire
a node. An effectively hidden but live selected node therefore stays
selected (its manipulation gizmo is not available until visible). Likewise,
a selected unaffected sibling stays selected across Redo. Requested gizmo
mode, space and visibility are retained, and the existing cancellation of
an active pointer drag before history edits is unchanged.

## Evidence scope

R100's test fixture contains a meshless root with a child mesh and an
unrelated visible peer. In the unchanged R99 main old proof, both a reselected
root and reselected child remained stale after Redo despite being absent
from the tree. Native software rendering and real desktop/mobile-viewport
Chromium CPU/WASM captures showed that the surviving peer's raw image was
identical to the override-OFF reference even though the override was enabled.
Direct Hide with override ON and explicit Clear Selection are independent
positive references. The corrected gate requires automatic reconciliation
and exact raw image equality with the ON reference, without altering
authored JSON or static GLB exports. It also retains the independent
unaffected-sibling and authored-hidden-node controls.

The ordinary R100 gate uses the existing same-host Pages Studio build and
native test target. It does not claim physical GPU or physical mobile-device
performance. The prior R97 history-preview browser/verifier and its
historical artifacts remain unchanged; the explicitly versioned current
R97 Pages gate uses the corrected retired-selection expectation.
