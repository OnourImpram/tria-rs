#!/usr/bin/env python3
"""Verify a native ignored readback harness log, not only Cargo's exit status."""
import argparse
import json
from pathlib import Path
import re
import sys

ANSI=re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


def readback_evidence(output,expected_backend):
    clean='\n'.join(ANSI.sub('',output).splitlines())
    selected=re.findall(r'^running (\d+) tests?\s*$',clean,re.M)
    summaries=re.findall(r'^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; '
                         r'\d+ measured; (\d+) filtered out;',clean,re.M)
    backends=re.findall(r'GPU test adapter AdapterInfo \{[^\n]*?\bbackend:\s*(\w+)\s*\}',clean)
    result={'status':'failed','backend':expected_backend,'observed_backends':sorted(set(backends)),
            'selected':int(selected[0]) if len(selected)==1 else None}
    if 'NOT RUN:' in clean:
        result['reason']='a required readback capability was not run'
    elif len(selected)!=1 or len(summaries)!=1:
        result['reason']='missing or ambiguous readback harness summary'
    else:
        passed,failed,ignored,filtered=map(int,summaries[0])
        result.update(passed=passed,failed=failed,ignored=ignored,filtered=filtered)
        if not passed or passed!=result['selected'] or failed or ignored or filtered:
            result['reason']='not all selected readback tests completed'
        elif not backends or set(backends)!={expected_backend}:
            result['reason']='missing or wrong actual readback adapter backend'
        else:
            result['status']='passed'
    return result


def read_log(path):
    data=path.read_bytes()
    if data.startswith((b'\xff\xfe',b'\xfe\xff')):
        return data.decode('utf-16')
    return data.decode('utf-8-sig',errors='replace')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path)
    parser.add_argument('--backend',choices=('Dx12','Metal','Vulkan'),required=True)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    result=readback_evidence(read_log(args.log),args.backend)
    rendered=json.dumps(result,indent=2)+'\n'
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(rendered,encoding='utf8')
    print(rendered,end='')
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    sys.exit(main())
