"""Supplemental exact native process status checks; frozen numeric guard unchanged."""
import argparse
import re
from pathlib import Path


def verify(mode, stdout, stderr, exitfile):
    out = stdout.read_text()
    err = stderr.read_text()
    old = mode == "old"
    expected = {f"{order}_{side}": (old and side != "healthy")
                for order in ("xyz", "yxz", "zxy", "zyx", "yzx", "xzy")
                for side in ("negative", "positive", "healthy")}
    assert exitfile.read_text() == ("101\n" if old else "0\n"), "native cargo exit"
    assert re.findall(r"^running \d+ tests?$", out, re.M) == ["running 18 tests"]
    summaries = re.findall(r"^test result:.*$", out, re.M)
    assert len(summaries) == 1 and re.fullmatch(
        r"test result: (?:FAILED\. 6 passed; 12 failed|ok\. 18 passed; 0 failed); "
        r"0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s", summaries[0])
    assert summaries[0].startswith("test result: FAILED." if old else "test result: ok.")
    outcomes = {}
    lines = out.splitlines()
    i = 0
    while i < len(lines):
        m = re.fullmatch(r"test ([a-z]+_(?:negative|positive|healthy)) \.\.\. (.*)", lines[i])
        if not m:
            i += 1
            continue
        name, tail = m.groups()
        assert name in expected and name not in outcomes
        assert tail.startswith("R106_EULER "), (name, tail)
        row_count = 1
        i += 1
        while i < len(lines) and lines[i].startswith("R106_EULER "):
            row_count += 1
            i += 1
        assert row_count == (10 if name.endswith("_healthy") else 2), (name, row_count)
        assert i < len(lines) and lines[i] == ("FAILED" if expected[name] else "ok"), name
        outcomes[name] = expected[name]
        i += 1
    assert outcomes == expected, "exact named native outcomes"
    panics = re.findall(r"^thread '([^']+)'(?: \(\d+\))? panicked at .*r106_euler_near_gimbal\.rs:\d+:\d+:$", err, re.M)
    assert set(panics) == {name for name, red in expected.items() if red}
    assert len(panics) == (12 if old else 0)
    assert err.count("R106 near-gimbal regular rotation lost") == len(panics)
    assert err.count("panicked at ") == len(panics)
    print(f"R106_NATIVE_STATUS mode={mode} tests=18 passed={6 if old else 18} failed={12 if old else 0} panics={len(panics)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["old", "new"])
    p.add_argument("stdout", type=Path)
    p.add_argument("stderr", type=Path)
    p.add_argument("exit", type=Path)
    a = p.parse_args()
    verify(a.mode, a.stdout, a.stderr, a.exit)
