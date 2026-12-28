# Hide or show a local node in Studio without deleting it

Open a supported static local GLB in [Studio](https://onourimpram.github.io/tria-rs/studio/). Select its node in the scene hierarchy. Under **Local visibility**, choose **Hide in place** or **Show in place**. The status distinguishes the node's own visibility flag from its effective visibility through ancestors.

For example, hiding a parent makes its children effectively hidden without changing any child flags. Select a child in the existing hierarchy to inspect its own flag. Showing the parent restores only those descendants whose own local flags allow it. Hiding the last drawable does not remove the hierarchy or the ability to show it again.

Each real change is one undoable native history command. Undo and redo restore the authored local flag without renaming other nodes, detaching mesh/material bindings, changing descendants' local flags, or replacing the selected identity. An effectively hidden node cannot render or acquire the transform gizmo. Finish an active pointer drag before editing visibility.

This is the admitted static local GLB workflow, not a new general Web SDK visibility API, an animation/physics editor, a tombstone deletion route, or a change to arbitrary import/export semantics. Ineligible selection, stale node/state, and unchanged requests do not create a history command. Browser controls are available to keyboard and touch interaction; without JavaScript they do not pretend to edit native state.
