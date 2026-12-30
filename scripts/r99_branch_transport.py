"""Strict file-channel guard for one installed R99 static branch fixture."""
import hashlib
import json
from pathlib import Path
import re
import stat

PREFIX = "R99_BRANCH_WEB"
TITLES = [entry + ": R99 " + name
          for entry in ("CPU", "GPU-capable CPU")
          for name in ("existing whole export and manually isolated reference",
                       "selected branch placement and owned result",
                       "selected active denials and strict primitive bounds",
                       "intrinsic result transport and liveness")]
EXPECTED = []
for entry in ("CPU", "GPU-capable CPU"):
    for kind, labels in (
        ("control", ("reference", "whole", "rgba")),
        ("branch", ("reference", "leaf", "moved", "texture", "rgba") +
         (("reload",) if entry == "GPU-capable CPU" else ())),
        ("denials", ("reference", "masked", "raw")),
        ("transport", ("reference",)),
    ):
        EXPECTED.extend((PREFIX + "_BYTES", entry, kind, label) for label in labels)
        EXPECTED.append((PREFIX, entry, kind, None))

def need(condition, message):
    if not condition:
        raise ValueError(message)

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result

def strict_json(data):
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def regular_json(path):
    mode = path.lstat().st_mode
    need(stat.S_ISREG(mode), "nonregular branch record: " + path.name)
    size = path.stat().st_size
    need(0 < size <= 131072, "oversized/empty branch record: " + path.name)
    data = path.read_bytes()
    need(len(data) == size and data.endswith(b"\n") and data.count(b"\n") == 1
         and b"\r" not in data, "incomplete branch record: " + path.name)
    row = strict_json(data.decode("utf-8"))
    need(isinstance(row, dict), "branch record must be an object")
    return row, {"file": path.name, "bytes": size, "sha256": sha(data)}

def records(directory, fixture_sha, preload_sha):
    directory = Path(directory)
    need(not directory.is_symlink() and directory.is_dir(), "missing/private branch record directory")
    names = [f"record-{i:02}.json" for i in range(len(EXPECTED))]
    need(len(EXPECTED) == 33 and {p.name for p in directory.iterdir()} == {"worker.json", *names},
         "missing, duplicate or extra branch record")
    worker, worker_file = regular_json(directory / "worker.json")
    need(set(worker) == {"schema", "pid", "context", "fixtureSha256", "preloadSha256"}
         and worker["schema"] == "tria-r99-branch-transport-v1"
         and type(worker["pid"]) is int and worker["pid"] > 0
         and worker["context"] == "child-v8"
         and worker["fixtureSha256"] == fixture_sha
         and worker["preloadSha256"] == preload_sha
         and re.fullmatch(r"[0-9a-f]{64}", fixture_sha)
         and re.fullmatch(r"[0-9a-f]{64}", preload_sha),
         "wrong branch worker/fixture")
    lines = []
    files = []
    for sequence, (name, expected) in enumerate(zip(names, EXPECTED)):
        row, file = regular_json(directory / name)
        need(set(row) == {"sequence", "pid", "marker", "bytes", "sha256", "payload"}
             and type(row["sequence"]) is int and row["sequence"] == sequence
             and type(row["pid"]) is int and row["pid"] == worker["pid"]
             and type(row["payload"]) is str
             and type(row["bytes"]) is int, "wrong branch record identity")
        payload = row["payload"]
        body = payload.encode("utf-8")
        need(0 < len(body) < 32768 and len(body) == row["bytes"]
             and sha(body) == row["sha256"] and "\r" not in payload and "\n" not in payload,
             "wrong branch record payload/length/hash")
        parsed = strict_json(payload)
        need(isinstance(parsed, dict)
             and (row["marker"], parsed.get("entry"), parsed.get("kind"), parsed.get("label")) == expected,
             "wrong branch marker/route/case/label order")
        need(("label" in parsed) == (expected[3] is not None), "wrong physical/logical branch marker")
        lines.append(row["marker"] + " " + payload)
        files.append({**file, "marker": row["marker"], "payloadBytes": row["bytes"],
                      "payloadSha256": row["sha256"]})
    # The actual untouched payload strings, not reconstructed TAP output.
    raw = "\n".join(lines) + "\n"
    return raw, {"mode": "exclusive-worker-files", "worker": {**worker, **worker_file},
                 "readerSha256": sha(Path(__file__).read_bytes()),
                 "records": files, "rawMarkerStreamSha256": sha(raw.encode("utf-8"))}

def verify_tap(stdout, rc):
    need(rc == 0 and stdout.splitlines().count("TAP version 13") == 1
         and stdout.splitlines().count("1..8") == 1, "actual complete successful TAP required")
    lines = stdout.splitlines()
    need(not any(line.startswith((PREFIX, "# " + PREFIX)) for line in lines),
         "branch marker escaped the explicit file channel")
    results = re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$", stdout)
    need(results == [("ok", str(i), title) for i, title in enumerate(TITLES, 1)],
         "actual eight ordered successful branch TAP titles")
    for key, expected in (("tests", 8), ("suites", 0), ("pass", 8), ("fail", 0),
                          ("cancelled", 0), ("skipped", 0), ("todo", 0)):
        need([line for line in lines if line.startswith("# " + key + " ")] == [f"# {key} {expected}"],
             "wrong branch TAP terminal count: " + key)
