# R105: Studio modifier-key ownership (frozen OLD controls)

Current accepted R104 Studio keyboard control first handles Ctrl/Cmd+Z/Y, then
applies viewport commands to any remaining key regardless of Ctrl, Meta or Alt.
The user's modified scene shortcut can replace the current Exhibit, e.g. the
native selectScene frees the old wrapper and constructs a new document. The
fixture tests the listener and actual page-delivered trusted events, **not**
OS-level/browser-global shortcut behavior or a claim about tab navigation.

Run in a separate test-only proof host with **exact B** accepted main
e962137a1b61ae4a4b923966d8e082dcef0f54ac, tree
5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0, no product edits. Reuse its actual main
Pages output (artifact 18358679375, actual verified deployment map) and actual
Studio build binding (browser evidence artifact 18360395372), source and bytes
independently verified by prepare-old.py. Node 24 and Playwright 1.62.1 pinned
Chromium 151.0.7922.34 are required. Preserve the source and all raw on failure.

    bash scripts/r105-studio-modifier-keys/run-old.sh BASE PAGES BINDING EVIDENCE

- Controlled Node listener: 35 cases, 14 exact old modifier-action reds and 21
  healthy cases. An independently authored matrix retains old observed routes
  as well as intended ignored modifier and preserved valid action routes.
- Actual desktop paused #cpu browser: five targeted old red cases (Control+2
  after trusted local import and unsaved native rename, Control+ArrowRight,
  Alt+ArrowUp, Meta+ArrowLeft, and Control+Alt+ArrowDown). All require exactly
  one trusted page-delivered principal DOM event and literal app prevention;
  a chord intercepted before the page is not silently counted as a red.
  Four healthy lanes preserve plain scene switch, plain orbit, Ctrl/Cmd
  undo/redo native rename history, and ordinary focused text selection.
- Independent raw browser guard joins the existing local fixture, real
  filechooser and UI events, actual native document identity/scene/tree/history,
  real camera, event routing, no navigation/reload, and 21 complete opaque
  visible CPU canvas RGBA captures (nine traces; 30 raw files). Browser is
  forced CPU/WASM; no physical GPU, OS or screen-reader claim.
- OLD expects named exact red exits (1) and independent guard success, no
  uncaught failure/alternate fallback or runtime rerun. Canonical source-only
  proof is separate from the actual browser witness; no production edits here.
