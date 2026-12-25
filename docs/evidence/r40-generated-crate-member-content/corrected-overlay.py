#!/usr/bin/env python3
"""Causal R40 local corrected replay: one in-memory package.py overlay only.

The accepted R39 ZIP/source tree is never rewritten. The exact unmodified R40
test-only guard performs its original inventory checks and the four disposable
mutations/restorations. Only package.py's Python module object is replaced;
its origin metadata points at the old, pinned source and its imported support
modules are the exact already verified R39 bytes. No compiler/network.
"""
import hashlib
import json
from pathlib import Path
import sys
import types

SHA = lambda b: hashlib.sha256(b).hexdigest()
GUARD = "47a56044e1b40dc9e928e34c07e4a1127561154cf869c95df54d4308b87bf8b4"
OLD = "af6fbb0f429c124f058f911cd13c702b88e524935ab7f2bdf369368b84ba5870"
NEW = "b8a3169bc5e0e3c05703fa7d4eac683b6c941cec7b0b43125e9702b881d4eeea"
INNER = "4859a90cc1665e4d290f3cce4252e6fede515ec547e51b8b81730ab78ae6da0b"
SUPPORT = {"artifact_inputs.py": "7433ee28888450c97a0ba28b0e4072f4746fe4fc924e12fc17bb428f99a5775a",
           "verify_bundle.py": "6a86f13572650d21f41ee4371977f5dc269f427aa029f9469a51f7962792fd13"}


def main():
    assert len(sys.argv) == 7
    guard, corrected, original_scripts, archive, evidence, overlay_receipt = (
        Path(x).resolve() for x in sys.argv[1:])
    old = original_scripts / "package.py"
    g, prior, new = guard.read_bytes(), old.read_bytes(), corrected.read_bytes()
    assert SHA(g) == GUARD and SHA(prior) == OLD and SHA(new) == NEW
    assert len(prior) == 24255 and len(new) == 27027
    assert all(SHA((original_scripts / f).read_bytes()) == h for f, h in SUPPORT.items())
    assert SHA(archive.read_bytes()) == INNER and archive.stat().st_size == 25611546
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(original_scripts))
    assert all(n not in sys.modules for n in ("package", "artifact_inputs", "verify_bundle"))
    module = types.ModuleType("package")
    module.__file__ = str(old)
    sys.modules["package"] = module
    exec(compile(new, str(corrected), "exec"), module.__dict__)
    for name in SUPPORT:
        mod = sys.modules[Path(name).stem]
        assert Path(mod.__file__).resolve() == original_scripts / name
    ns = {"__name__": "r40_original_guard_replay"}
    exec(compile(g, str(guard), "exec"), ns)
    returned = ns["run"](archive, evidence)
    assert sys.modules["package"] is module and SHA(old.read_bytes()) == OLD
    assert SHA(corrected.read_bytes()) == NEW and SHA(guard.read_bytes()) == GUARD
    assert SHA(archive.read_bytes()) == INNER
    actual = json.loads((evidence / "receipt.json").read_text())
    facts = {"scope": "immutable R39 original, exact R40 guard, corrected package.py in-memory only",
             "originalPackageSha256": OLD, "correctedPackageSha256": NEW,
             "guardSha256": GUARD, "supportSha256": SUPPORT, "originalInnerSha256": INNER,
             "actualOriginalGuardExit": returned, "receiptSha256": SHA((evidence / "receipt.json").read_bytes()),
             "originalUnchanged": True,
             "classificationVerified": actual["classificationVerified"],
             "classification": actual["classification"], "targetPass": actual["targetPass"]}
    assert returned == 0 and actual["classificationVerified"] and actual["targetPass"]
    assert actual["classification"] == "no_gap_observed"
    assert actual["originalInnerUnchanged"] and actual["allRestoredOriginalInventory"]
    overlay_receipt.write_text(json.dumps(facts, indent=2) + "\n", encoding="utf8")
    print(json.dumps(facts, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
