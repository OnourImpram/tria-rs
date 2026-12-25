"""Accept the observed alternate libtest completion line, preserving the original R39 guard.

The unmodified owner classifier still sees its originally documented named-test
inventory and standalone success marker. Never rewrite raw hosted diagnostics.
"""
import re

def adapt_r39_named_success(log,rc, test):
    if rc != 0:
        # A red or unexpected exit must follow the exact original guard.
        return log
    lines=log.splitlines(keepends=True)
    contents=[line.rstrip("\r\n") for line in lines]
    named_prefix=f"test {test} ... "
    named_alt=named_prefix+"ok"
    named=[i for i,s in enumerate(contents) if re.match(r"^test \w+ \.\.\.",s)]
    summary=[i for i,s in enumerate(contents) if s=="R39_PLANE_SUMMARY rows=216 controls=184 candidates=32 faults=0"]
    results=[i for i,s in enumerate(contents) if re.fullmatch(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s",s)]
    alternatives=[i for i,s in enumerate(contents) if s==named_alt]
    standalone=[i for i,s in enumerate(contents) if s=="ok"]
    if len(named)!=1 or len(summary)!=1 or len(results)!=1:
        raise ValueError("exact unique named-success/summary/result inventory")
    if not contents[named[0]].startswith(named_prefix):
        raise ValueError("unexpected named-success test")
    if len(alternatives)==1 and not standalone:
        i=alternatives[0]
        if not (named==[i] and summary[0]<i<results[0]):
            raise ValueError("alternate named success must follow summary and precede exact Rust result")
        # Preserve original row bytes, all preceding logs and exact named
        # inventory; only split this observed exact completion line in memory.
        ending="\r\n" if lines[i].endswith("\r\n") else "\n"
        if not lines[i].endswith(ending):
            raise ValueError("unterminated named-success line")
        return "".join(lines[:i]+[named_prefix+ending,"ok"+ending]+lines[i+1:])
    if not alternatives and len(standalone)==1:
        if not (named[0]<summary[0]<standalone[0]<results[0]):
            raise ValueError("standalone success sequence")
        return log
    raise ValueError("missing, duplicate or conflicting success markers")
