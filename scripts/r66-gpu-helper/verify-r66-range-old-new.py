#!/usr/bin/env python3
"""Exact R66 old/full corrected raw bridge. No historical discrepancy tolerance."""
import argparse, copy, hashlib, json, re
from pathlib import Path

OLD = "2feb2251ac734f0f25d61ca6413afcc4004b6d5ab6b6b8265cd070ec0067557f"
PROVENANCE = "75634cf1bdc0aab1c2d1348fc8d0f47138203b80b0873f6282c657d35b057ab2"
MODES = ("full1", "full4", "tier1")
KINDS = ("point", "spot")
CASES = ("zero", "negative", "tiny_outside", "tiny_inside", "floor", "normal", "jitter_outside", "jitter_inside")
ROLES = ("dark", "reference", "all", "all-repeat", "clustered", "clustered-repeat")
OUTSIDE = ("zero", "negative", "tiny_outside", "jitter_outside")
N = 257 * 257 * 4


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def h(b):
    return hashlib.sha256(b).hexdigest()


def read_pinned(path, pin):
    b = path.read_bytes()
    need(h(b) == pin, "exact admitted input SHA: " + path.name)
    return json.loads(b)


def inventory(raw, modes):
    want = {f"{m}-{k}-{c}-{r}.rgba" for m in modes for k in KINDS for c in CASES for r in ROLES}
    files = list(raw.iterdir())
    need(raw.is_dir() and not raw.is_symlink() and {p.name for p in files} == want and
         all(p.is_file() and not p.is_symlink() for p in files), "exact native RGBA file inventory")
    return {p.name: dict(bytes=len(b), sha256=h(b)) for p in files for b in [p.read_bytes()]}


def expected_changes():
    return {f"{m}-{k}-{c}-{r}.rgba" for m in MODES for k in KINDS for c in OUTSIDE
            for r in (("all", "all-repeat") if c in ("zero", "negative")
                      else ("all", "all-repeat", "clustered", "clustered-repeat"))}


def compare(old, provenance, current, actual):
    need(provenance["verified"] is True and provenance["exactJoinedGuardSha256"] == OLD and
         provenance["gpuOriginalProviderConclusion"] == "failure" and provenance["cpuProviderConclusion"] == "success" and
         provenance["gpuOriginalArtifactId"] == 17901675103 and provenance["cpuArtifactId"] == 17901258401 and
         provenance["gpuLiteralSourceUnchangedByV3"] is True and provenance["cpuEffectiveMatricesExactAll16"] is True and
         (provenance["actualGPUOldTargets"], provenance["actualGPUControls"], provenance["fullRawCount"],
          provenance["expectedProductChangedRaw"], provenance["expectedProductRetainedRaw"]) == (24, 24, 384, 72, 312),
         "exact admitted V2 GPU + V3 CPU join, original failure remains visible")
    target = expected_changes()
    need(len(target) == 72, "exact independently derived target roles")
    for obj, phase, red in ((old, "old", 24), (current, "corrected", 0)):
        need(obj["verified"] is True and obj["phase"] == phase and
             (obj["analyticRows"], obj["cpuRows"], obj["gpuRows"], obj["gpuTargetRows"], obj["gpuControls"],
              obj["gpuRedRows"], obj["rawCount"], obj["rawBytes"], obj["expectedRetained"]) ==
             (16, 16, 48, 24, 24, red, 384, 384*N, 312) and
             obj["expectedChangedOnCorrection"] == sorted(target), "exact complete primary " + phase)
    need(current["cpu"] == old["cpu"] and len(current["cpu"]) == 16, "all CPU effective VP and color markers unchanged")
    need(current["adapters"] == old["adapters"] and len(current["adapters"]) == 3,
         "same reported native adapter modes as admitted old")
    paths = {f"{m}-{k}-{c}-{r}.rgba" for m in ("cpu", *MODES) for k in KINDS for c in CASES for r in ROLES}
    omit = old["raw"]
    new = current["raw"]
    need(set(omit) == set(new) == set(actual) == paths and new == actual and len(paths) == 384,
         "exact full inventory rehashed against corrected primary")
    for records in (omit, new):
        need(all(set(x) == {"bytes", "sha256"} and x["bytes"] == N and re.fullmatch("[0-9a-f]{64}", x["sha256"])
                 for x in records.values()), "all complete raw lengths and SHA")
    unexpected = []; missing = []; changed = []; retained = []
    for name in sorted(paths):
        if name in target:
            stem = name.split("-", 3)[:3]
            dark = "-".join(stem) + "-dark.rgba"
            ref = "-".join(stem) + "-reference.rgba"
            need(omit[name] == omit[ref] and omit[name] != omit[dark],
                 "actual historical target was positive and not cold: " + name)
            if new[name] == omit[dark] == new[dark] and new[name] != omit[name]:
                changed.append(name)
            else:
                missing.append(dict(path=name, old=omit[name], oldCold=omit[dark], current=new[name], currentCold=new[dark]))
        elif new[name] == omit[name]:
            retained.append(name)
        else:
            unexpected.append(dict(path=name, old=omit[name], current=new[name]))
    ok = not unexpected and not missing and len(changed) == 72 and len(retained) == 312
    return dict(verified=ok, rawCount=384, rawBytes=384*N, expectedChanged=sorted(target),
                exactChangedToOldCold=changed, exactRetained=retained,
                changedCount=len(changed), retainedCount=len(retained), unexpected=unexpected, missingExpected=missing,
                oldReceiptSha256=OLD, oldProvenanceSha256=PROVENANCE, sameReportedAdapter=True,
                cpuEffectiveVpExactAll16=True, originalV2ProviderFailurePreserved=True,
                scope="Actual complete historical old/current corrected exact finite authored range; 72 intended GPU buffers must equal old cold and all312 others must remain exact. No tolerance, host-drift waiver, timing or hardware inference.")


def self_test(old, prov):
    # Synthetic metadata exercise using the admitted old hashes; no rendered
    # corrected bytes exist here. The actual CLI separately rehashes all files.
    current = copy.deepcopy(old); current["phase"] = "corrected"; current["gpuRedRows"] = 0
    for name in expected_changes():
        current["raw"][name] = copy.deepcopy(old["raw"]["-".join(name.split("-", 3)[:3])+"-dark.rgba"])
    assert compare(old, prov, current, current["raw"])["verified"]
    negatives = 0
    for action in ("target-unchanged", "retained-mutated", "unknown-adapter", "cpu-vp-changed", "extra-file", "missing-file", "raw-map-drift", "old-scope"):
        x = copy.deepcopy(current); a = copy.deepcopy(x["raw"]); p = copy.deepcopy(prov)
        changed = sorted(expected_changes())[0]; kept = sorted(set(a)-expected_changes())[0]
        if action == "target-unchanged": x["raw"][changed] = a[changed] = copy.deepcopy(old["raw"][changed])
        elif action == "retained-mutated": x["raw"][kept] = a[kept] = dict(bytes=N, sha256="0"*64)
        elif action == "unknown-adapter": x["adapters"][0] += " other"
        elif action == "cpu-vp-changed": x["cpu"][0]["effectiveVp"] += "0"
        elif action == "extra-file": a["extra.rgba"] = a[kept]
        elif action == "missing-file": a.pop(kept)
        elif action == "raw-map-drift": a[kept] = dict(bytes=N, sha256="0"*64)
        else: p["gpuOriginalProviderConclusion"] = "success"
        try:
            rejected = not compare(old, p, x, a)["verified"]
        except (AssertionError, KeyError):
            rejected = True
        need(rejected, "negative mutation accepted: " + action); negatives += 1
    print(f"R66_RANGE_PARITY_SYNTHETIC_PASS 1 positive {negatives} negatives; not native evidence")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    for n in ("baseline", "provenance", "corrected", "cpu-raw", "gpu-raw", "receipt"):
        p.add_argument("--"+n, type=Path)
    a = p.parse_args()
    old = read_pinned(a.baseline, OLD); prov = read_pinned(a.provenance, PROVENANCE)
    if a.self_test:
        self_test(old, prov); return 0
    try:
        result = compare(old, prov, json.loads(a.corrected.read_bytes()),
                         {**inventory(a.cpu_raw, ("cpu",)), **inventory(a.gpu_raw, MODES)})
        result["correctedGuardSha256"] = h(a.corrected.read_bytes())
    except Exception as e:
        result = dict(verified=False, error=str(e))
    a.receipt.write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    print("R66_RANGE_EXACT_OLD_NEW", result.get("verified"), result.get("changedCount"), result.get("retainedCount"))
    return 0 if result["verified"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
