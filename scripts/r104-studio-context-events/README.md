# R104 Studio canvas context event ownership
The active Studio must ignore delayed context events from an obsolete detached
canvas without retiring or replacing the current owner. A current attached
canvas's genuine loss/recovery remains supported, including the CPU fallback.
The guard checks current DOM identity and attachment before any state mutation
or loss default prevention. It does not compare a captured generation number.

## Ordinary Pages gate
Run `bash scripts/r104-studio-context-events/current/run-current.sh ROOT PAGES BINDING EVIDENCE`
after the ordinary fresh Pages build and existing Playwright install, with the
same current Git checkout, existing Pages directory and fresh Studio binding.
The evidence directory must be new. This is one actual controlled Node source
witness (six formerly red assertions, four healthy controls) plus one actual
Chromium browser witness (two explicitly untrusted detached-canvas events,
one genuine current native extension loss/recovery, seven fenced PNGs). The
same actual 37-file Pages build, literal current compiler inputs, and built
handler are independently verified. No second build or browser run, no
physical GPU or historical hardware root-cause claim.

The primary/supplemental Node fixtures and the complete browser scenario are
frozen; the ordinary browser changes only provenance from a separate proof
host/lane to the current canonical checkout. The original OLD and corrected
isolated NEW runtime evidence were obtained in separate actual hosted jobs.
Both original provider gates failed due to independent Python observer defects
(native restore listener ordering assumption for OLD, missing `sys` import
for NEW). Their raw build/runtime output was separately audited with narrowly
amended offline observers, never relabeled as original provider successes.
The ordinary gate must pass its original provider checks, with `sys` imported.
