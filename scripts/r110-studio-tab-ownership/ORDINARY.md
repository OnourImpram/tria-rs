# R110 Studio tab keyboard ownership

The ordinary Pages job retains the frozen source test at
`scripts/r110-studio-tab-modifier-ownership.test.cjs` and runs it once with
Node 24. The six required OLD red cases become green; eight existing healthy
controls remain unchanged. This VM-controlled source test is not DOM evidence.

The same job's already built standalone Studio, compiler binding, source
closure and all 37 Pages files are independently checked using the existing
R109 Pages provenance validator. No second compiler, install or Pages build
is performed. The current template's exact corrected tab handler is also
compared with the generated standalone HTML. The browser lane opens this
exact HTML in the existing pinned headless Chromium/Playwright runtime.
The recorded browser event must be trusted and carry the expected modifier,
target and default-prevention state, together with the selected tab, roving
tab index, visible panel, focus and the real CPU/WASM ready state.

Five modified chords (Alt+Left, Alt+Right, Ctrl+Home, Meta+End and Ctrl+Meta+Left)
must leave tab UI state unchanged and unconsumed. The page's actual history
is reset to a single current entry before interaction, so the test cannot
accidentally move to an earlier or later document. No OS/browser-wide
Back/Forward or document-scroll result is claimed. AltGraph is tested only
in the frozen controlled source fixture; the browser runner never synthesizes
a KeyboardEvent for it. Twelve browser healthy controls cover six plain
navigation cases, preserved Shift-only navigation, Enter, Space, Escape,
letter and actual mouse click. Neither accessibility tree/assistive-technology
conformance nor physical GPU performance is claimed.

Raw per-case JSON records survive failures. The independent verifier binds all
17 literal records to the current build and exact event/state invariants;
the wrapper seals every emitted file, including failed commands and exits.
