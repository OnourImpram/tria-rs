#!/usr/bin/env python3
"""Immutable-source Rustfmt observation and separate normalization-review gate."""
import argparse
import bisect
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile

VERSION = "1.101.0"
TOOLS = (
    b"rustc 1.101.0 (4fe83d837 2026-12-22)\nbinary: rustc\ncommit-hash: 4fe83d837d4fb63f0c49e9bf5c74ea07cb8ced25\ncommit-date: 2026-12-22\nhost: x86_64-unknown-linux-gnu\nrelease: 1.101.0\nLLVM version: 23.1.8\n",
    b"rustfmt 1.12.0-stable (4fe83d837d 2026-12-22)\n",
    b"cargo 1.101.0 (6b5fa4792 2026-12-16)\n",
)
MANIFESTS = ("Cargo.toml", "crates/tria-wgpu/Cargo.toml", "crates/tria-wasm/Cargo.toml",
             "apps/studio/Cargo.toml", "apps/showcase-game/Cargo.toml")
OVERLAY = [("M", ".github/workflows/ci.yml"), ("A", "scripts/r100-format-input.json"),
           ("A", "scripts/r100-format-proof.py")]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()

def unique(pairs):
    result = {}
    for k,v in pairs:
        assert k not in result,k
        result[k]=v
    return result

def load(data):
    return json.loads(data,object_pairs_hook=unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def safe_path(name):
    assert type(name) is str and "\\" not in name and "\0" not in name
    parts=name.split("/")
    assert name and all(p not in ("",".","..") for p in parts) and not PurePosixPath(name).is_absolute()
    return name

def regular(path):
    assert stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink(),path
    return path.read_bytes()

def put(root,name,data):
    p=root/safe_path(name)
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as handle:
        handle.write(data)
    assert regular(p)==data

def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})

def oid(value):
    assert re.fullmatch("[0-9a-f]{40}",value),value
    return value

def identity(repo,commit,expected_tree=None,parents=None):
    oid(commit)
    b=git(repo,"cat-file","commit",commit)
    assert hashlib.sha1(b"commit "+str(len(b)).encode()+b"\0"+b).hexdigest()==commit
    lines=b.split(b"\n\n",1)[0].splitlines()
    tree=lines[0].decode().removeprefix("tree ");oid(tree)
    actual_parents=[v.decode().removeprefix("parent ") for v in lines if v.startswith(b"parent ")]
    if expected_tree is not None:assert tree==oid(expected_tree)
    if parents is not None:assert actual_parents==parents
    return {"commit":commit,"tree":tree,"parents":actual_parents}

def changes(repo,base,source,*patterns):
    b=git(repo,"diff","--name-status","-z","--no-renames",base,source,"--",*patterns)
    fields=b.split(b"\0")
    assert fields[-1]==b"" and (len(fields)-1)%2==0
    result=[(fields[i].decode(),safe_path(fields[i+1].decode())) for i in range(0,len(fields)-1,2)]
    assert len({n for _,n in result})==len(result)
    return sorted(result,key=lambda x:x[1])

def git_blob(repo,commit,name):
    row=git(repo,"ls-tree","-z",commit,"--",name).split(b"\0")
    assert len(row)==2 and row[1]==b""
    h,n=row[0].split(b"\t",1);mode,kind,blob=h.decode().split()
    assert mode=="100644" and kind=="blob" and n.decode()==name
    b=git(repo,"show",commit+":"+name)
    assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==blob
    return b,blob

def default_frozen(path):
    return ("/tests/" in path or path.endswith(("_tests.rs","_controls.rs","_test.rs")) or
            "/r100_" in path and ("test" in path or "control" in path))

def make_map(repo,base,source,base_tree,source_tree,frozen):
    bi=identity(repo,base,base_tree);si=identity(repo,source,source_tree)
    subprocess.run(["git","-C",str(repo),"merge-base","--is-ancestor",base,source],check=True)
    delta=changes(repo,base,source,"*.rs")
    assert delta and all(status in ("A","M") and path.endswith(".rs") for status,path in delta),delta
    assert set(frozen)<={n for _,n in delta}
    rows=[]
    for status,path in delta:
        b,blob=git_blob(repo,source,path)
        row=dict(path=path,status=status,sourceBlob=blob,beforeSha256=sha(b),beforeBytes=len(b),
                 frozen=path in frozen or default_frozen(path))
        if status=="M":
            old,old_blob=git_blob(repo,base,path)
            row.update(baseBlob=old_blob,baseSha256=sha(old),baseBytes=len(old))
        rows.append(row)
    return {"schema":"tria-r100-format-input-v1","base":bi,"source":si,"rust":rows,
            "policy":"all token changes require explicit review, frozen status adds no exception"}

@dataclass(slots=True)
class Token:
    kind:str
    text:str
    index:int
    joint:bool=False
    def key(self):return (self.kind,self.text,self.joint)

RAW=re.compile(r"(?:br|cr|r)(#{0,255})\"")
OPS=tuple(sorted(("<<=",">>=","..=","...","::","->","=>","<=",">=","==","!=",
                  "&&","||","+=","-=","*=","/=","%=","&=","|=","^=","<<",">>",".."),
                 key=len,reverse=True))
def ident_start(c):
    return bool(c) and (c=="_" or c.isidentifier())
def ident_more(c):
    return bool(c) and ("a"+c).isidentifier()

def char_end(s,i):
    # i indexes the opening single quote, not a byte-string b prefix.
    j=i+1;n=len(s)
    if j>=n:return None
    if s[j]=="\\":
        j+=1
        if j>=n:return None
        if s[j]=="u" and s[j+1:j+2]=="{":
            end=s.find("}",j+2)
            if end<0:return None
            j=end+1
        elif s[j]=="x":
            j+=3
        else:j+=1
    elif s[j] not in ("\n","\r","'"):
        j+=1
    else:return None
    return j+1 if s[j:j+1]=="'" else None

def number_end(s,i):
    n=len(s);j=i
    if s[j:j+2] in ("0x","0o","0b"):
        prefix=s[j+1];j+=2
        allowed={"x":"0123456789abcdefABCDEF_","o":"01234567_","b":"01_"}[prefix]
        while j<n and s[j] in allowed:j+=1
    else:
        while j<n and s[j] in "0123456789_":j+=1
        if s[j:j+1]=="." and s[j+1:j+2] not in (".",) and not ident_start(s[j+1:j+2]):
            j+=1
            while j<n and s[j] in "0123456789_":j+=1
        if s[j:j+1] in ("e","E"):
            k=j+1
            if s[k:k+1] in ("+","-"):k+=1
            if s[k:k+1] and s[k:k+1] in "0123456789_":
                j=k+1
                while j<n and s[j] in "0123456789_":j+=1
    while j<n and ident_more(s[j]):j+=1
    return j

def lex(data):
    """Conservative lexical witness: do not drop whitespace inside literals/comments."""
    s=data.decode("utf-8");n=len(s);i=0;out=[]
    while i<n:
        c=s[i]
        if c in "\t\n\v\f\r \x85\u200e\u200f\u2028\u2029":
            i+=1;continue
        j=i;kind="punct"
        if s.startswith("//",i):
            j=s.find("\n",i)
            if j<0:j=n
            kind="comment"
        elif s.startswith("/*",i):
            j=i+2;level=1
            while level:
                assert j<n,"unterminated Rust block comment"
                if s.startswith("/*",j):level+=1;j+=2
                elif s.startswith("*/",j):level-=1;j+=2
                else:j+=1
            kind="comment"
        elif (m:=RAW.match(s,i)) is not None:
            fence='"'+m[1]
            end=s.find(fence,m.end())
            assert end>=0,"unterminated Rust raw string"
            j=end+len(fence);kind="literal"
        elif c=='"' or s[i:i+2] in ('b"','c"'):
            j=i+(2 if c!='"' else 1)
            while j<n:
                if s[j]=="\\":j+=2
                elif s[j]=='"':j+=1;break
                else:j+=1
            else:raise AssertionError("unterminated Rust string")
            kind="literal"
        elif c=="'" or s[i:i+2]=="b'":
            opening=i+(1 if c=="b" else 0)
            end=char_end(s,opening)
            if end is not None:j=end;kind="literal"
            elif c=="'" and ident_start(s[i+1:i+2]):
                j=i+2
                while j<n and ident_more(s[j]):j+=1
                kind="lifetime"
            else:j=i+1
        elif s.startswith("r#",i) and ident_start(s[i+2:i+3]):
            j=i+3
            while j<n and ident_more(s[j]):j+=1
            kind="ident"
        elif ident_start(c):
            j=i+1
            while j<n and ident_more(s[j]):j+=1
            kind="ident"
        elif c in "0123456789":
            j=number_end(s,i);kind="literal"
        else:
            op=next((op for op in OPS if s.startswith(op,i)),None)
            j=i+len(op) if op is not None else i+1
        assert j>i
        # Preserve punctuation jointness conservatively, including custom
        # macro punctuation sequences not in the ordinary operator list.
        punct="=<>!~+-*/%&|^.,;:#$?\'@"
        joint=(kind=="punct" and s[j-1] in punct and j<n and s[j] in punct
               and not s.startswith(("//","/*"),j))
        out.append(Token(kind,s[i:j],i,joint));i=j
    return s,out

def token_keys(tokens):
    return [t.key() for t in tokens]

def token_digest(tokens):
    return sha(json.dumps(token_keys(tokens),ensure_ascii=False,separators=(",",":")).encode())

def positional(s,tokens,i):
    t=tokens[i]
    line=s.count("\n",0,t.index)+1
    col=t.index-s.rfind("\n",0,t.index)
    return {"line":line,"column":col,"kind":t.kind,"text":t.text,"joint":t.joint,
            "context":[x.text for x in tokens[max(0,i-4):i+5]]}

def stripped(s,tokens):
    # Strip only a possible trailing comma or semicolon, with comments
    # retained in the comparison. This is *classification*, not approval:
    # macro punctuation and a block-result semicolon can change semantics.
    kept=[];punct=[]
    for i,t in enumerate(tokens):
        if t.kind=="punct" and t.text in (",",";"):
            j=i+1
            while j<len(tokens) and tokens[j].kind=="comment":j+=1
            if j<len(tokens) and tokens[j].kind=="punct" and tokens[j].text in (")","]","}"):
                punct.append((len(kept),t.text,positional(s,tokens,i)))
                continue
        kept.append(t)
    return kept,punct

def classify(before,after):
    sb,b=lex(before);sa,a=lex(after)
    bk=token_keys(b);ak=token_keys(a)
    report={"beforeTokens":len(b),"afterTokens":len(a),"beforeTokenSha256":token_digest(b),
            "afterTokenSha256":token_digest(a)}
    if bk==ak:
        return {**report,"classification":"token-exact","requiresReview":False,"punctuationChanges":[]}
    bc,bp=stripped(sb,b);ac,ap=stripped(sa,a)
    if token_keys(bc)==token_keys(ac):
        old=Counter((at,mark) for at,mark,_ in bp)
        new=Counter((at,mark) for at,mark,_ in ap)
        deleted=old-new;added=new-old;events=[]
        for tag,entries,c in (("removed",bp,deleted),("inserted",ap,added)):
            for at,mark,where in entries:
                if c[at,mark]:
                    c[at,mark]-=1
                    events.append({"change":tag,"anchorToken":at,**where})
        assert events
        kind="trailing-semicolon-review" if any(e["text"]==";" for e in events) else "trailing-comma-review"
        return {**report,"classification":kind,"requiresReview":True,"punctuationChanges":events}
    first=0
    while first<min(len(bk),len(ak)) and bk[first]==ak[first]:first+=1
    last=0
    while last<min(len(bk),len(ak))-first and bk[-1-last]==ak[-1-last]:last+=1
    return {**report,"classification":"other-token-review","requiresReview":True,"punctuationChanges":[],
            "firstDifferentOrdinal":first,"commonSuffixTokens":last,
            "beforeContext":[positional(sb,b,i) for i in range(max(0,first-3),min(len(b),first+4))],
            "afterContext":[positional(sa,a,i) for i in range(max(0,first-3),min(len(a),first+4))]}

def selftest():
    def c(a,b):return classify(a.encode(),b.encode())["classification"]
    assert c("fn f<'a>(a: &'a str){ let x = r##\"a b\"##; /* x /*y*/ */ }",
             "fn f<'a>(a: &'a str) {\n let x=r##\"a b\"##; /* x /*y*/ */\n}")=="token-exact"
    assert c("let a = \"a b\";","let a=\"ab\";")=="other-token-review"
    assert c("let a = br#\"a b\"#;","let a=br#\"ab\"#;")=="other-token-review"
    assert c("/* a b */ fn f() {}","/* ab */ fn f() {}")=="other-token-review"
    assert c("let a=1.0_f32;","let a=1.0 _f32;")=="other-token-review"
    assert c("a >> b","a > > b")=="other-token-review"
    assert c("a b","ab")=="other-token-review"
    assert c("m!{!?}","m!{! ?}")=="other-token-review"
    assert c("let a = [1,2];","let a=[1,2,];")=="trailing-comma-review"
    assert c("let a={f()};","let a={f();};")=="trailing-semicolon-review"
    assert c("fn f() { let a='x';let b=b'\\x41'; }","fn f(){let a='x'; let b=b'\\x41';}")=="token-exact"
    assert c("f(1 /*x*/);","f(1, /*x*/);")=="trailing-comma-review"
    print("TOKEN_CHECKER_SELFTEST_PASS 12",flush=True)

def tracked_status(repo):
    b=git(repo,"diff","--name-status","-z","--no-renames","HEAD")
    fields=b.split(b"\0")
    assert fields[-1]==b"" and (len(fields)-1)%2==0
    return sorted([(fields[i].decode(),safe_path(fields[i+1].decode())) for i in range(0,len(fields)-1,2)],key=lambda x:x[1])

def artifact_manifest(out):
    files=sorted(p for p in out.rglob("*") if p.is_file())
    assert all(not p.is_symlink() for p in files)
    put(out,"SHA256SUMS","".join(f"{sha(regular(p))}  {p.relative_to(out).as_posix()}\n" for p in files).encode())

def observe(args):
    selftest()
    repo=args.repo.resolve();out=args.out.resolve()
    assert repo not in out.parents,"put evidence outside helper checkout"
    out.mkdir(parents=True,exist_ok=False)
    input_bytes=regular(args.input.resolve());mapping=load(input_bytes)
    put(out,"input-map.json",input_bytes)
    assert mapping["schema"]=="tria-r100-format-input-v1"
    base=mapping["base"];source=mapping["source"]
    assert base["commit"]==args.base and base["tree"]==args.base_tree
    assert make_map(repo,base["commit"],source["commit"],base["tree"],source["tree"],[r["path"] for r in mapping["rust"] if r["frozen"]])==mapping
    host=git(repo,"rev-parse","HEAD").decode().strip()
    assert host==args.host==os.environ.get("GITHUB_SHA",args.host)
    if args.ref:assert os.environ.get("GITHUB_REF",args.ref)==args.ref
    hi=identity(repo,host,parents=[source["commit"]])
    assert changes(repo,source["commit"],host)==OVERLAY
    assert not git(repo,"status","--porcelain")
    assert git(repo,"show",host+":scripts/r100-format-input.json")==input_bytes
    assert git(repo,"show",host+":scripts/r100-format-proof.py")==regular(Path(__file__).resolve())
    put(out,"host-identity.json",canonical(hi))
    put(out,"source-commit.raw",git(repo,"cat-file","commit",source["commit"]))
    put(out,"base-commit.raw",git(repo,"cat-file","commit",base["commit"]))
    put(out,"host-commit.raw",git(repo,"cat-file","commit",host))
    tool_commands=(["rustc","+"+VERSION,"-Vv"],["rustfmt","+"+VERSION,"-V"],["cargo","+"+VERSION,"-V"])
    tool_rows=[]
    for i,(argv,expected) in enumerate(zip(tool_commands,TOOLS)):
        result=subprocess.run(argv,cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        put(out,f"tools/{i}.stdout",result.stdout);put(out,f"tools/{i}.stderr",result.stderr)
        tool_rows.append(dict(argv=argv,exit=result.returncode,stdoutSha256=sha(result.stdout),stderrSha256=sha(result.stderr)))
        assert result.returncode==0 and result.stdout==expected and not result.stderr
    put(out,"toolchain.txt",b"".join(TOOLS))
    allowed={r["path"]:r for r in mapping["rust"]}
    commands=[];rows=[];failure=None
    with tempfile.TemporaryDirectory(prefix="tria-r100-format-") as folder:
        work=Path(folder)/"source"
        result=subprocess.run(["git","-C",str(repo),"worktree","add","--detach",str(work),source["commit"]],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        put(out,"worktree-add.log",result.stdout);assert result.returncode==0
        try:
            assert git(work,"rev-parse","HEAD").decode().strip()==source["commit"]
            assert not git(work,"status","--porcelain")
            assert not (work/"target").exists()
            before={}
            for path,meta in allowed.items():
                b,blob=git_blob(work,source["commit"],path)
                assert regular(work/path)==b and sha(b)==meta["beforeSha256"] and len(b)==meta["beforeBytes"] and blob==meta["sourceBlob"]
                before[path]=b;put(out,"before/"+path,b)
            first=None
            try:
                for phase in ("format","format-again","check"):
                    for manifest in MANIFESTS:
                        argv=["cargo","+"+VERSION,"fmt","--manifest-path",manifest,"--all"]+(["--","--check"] if phase=="check" else [])
                        result=subprocess.run(argv,cwd=work,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                        i=len(commands)
                        put(out,f"logs/{i:02}.stdout",result.stdout);put(out,f"logs/{i:02}.stderr",result.stderr)
                        commands.append(dict(phase=phase,argv=argv,exit=result.returncode,stdoutSha256=sha(result.stdout),stderrSha256=sha(result.stderr)))
                        print("FORMAT",phase,manifest,result.returncode,flush=True)
                        assert result.returncode==0 and not result.stdout and not result.stderr
                        assert all(t=="M" and n in allowed for t,n in tracked_status(work)),tracked_status(work)
                        assert not git(work,"ls-files","--others","--exclude-standard")
                        assert not (work/"target").exists()
                    current={p:regular(work/p) for p in allowed}
                    if phase=="format":first=current
                    else:assert first==current,"non-idempotent formatter"
            except Exception as exc:
                failure=repr(exc)
            actual=tracked_status(work)
            for path,meta in allowed.items():
                a=regular(work/path);b=before[path];put(out,"after/"+path,a)
                tokens=classify(b,a)
                rows.append({**meta,"afterSha256":sha(a),"afterBytes":len(a),"changed":a!=b,**tokens})
            patch=git(work,"diff","--binary","HEAD","--")
            put(out,"formatter.patch",patch)
            if sorted(actual)!=sorted(("M",r["path"]) for r in rows if r["changed"]):
                failure=f"unexpected formatter paths: {actual!r}"
            if len(commands)!=15:failure=f"formatter did not complete all 15 commands: {failure!r}"
        finally:
            removed=subprocess.run(["git","-C",str(repo),"worktree","remove","--force",str(work)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            put(out,"worktree-remove.log",removed.stdout)
            if removed.returncode: failure=f"isolated worktree removal failed: {removed.returncode}"
    assert not git(repo,"status","--porcelain")
    reviews=[r["path"] for r in rows if r["requiresReview"]]
    receipt={"schema":"tria-r100-format-receipt-v1","base":base,"source":source,"host":hi,"inputMapSha256":sha(input_bytes),
             "scriptSha256":sha(regular(Path(__file__).resolve())),"toolchain":tool_rows,"commands":commands,"rows":rows,
             "changed":sum(r["changed"] for r in rows),"formatterPatchSha256":sha(patch),
             "reviewRequired":reviews,"normalizationAdmitted":not reviews and failure is None,
             "scope":"formatter-only observation; no compile, no WASM generation, no source promotion","failure":failure}
    put(out,"receipt.json",canonical(receipt));artifact_manifest(out)
    if failure is not None:raise RuntimeError(failure)
    print("FORMAT_OBSERVATION_PASS",len(rows),receipt["changed"],len(commands),sha(regular(out/"receipt.json")),flush=True)
    if reviews:print("FORMAT_TOKEN_REVIEW_REQUIRED",json.dumps(reviews),flush=True)
    else:print("FORMAT_TOKEN_EXACT",len(rows),flush=True)

def audit(args):
    out=args.artifact.resolve()
    sums={}
    for line in regular(out/"SHA256SUMS").decode().splitlines():
        digest,name=line.split("  ",1);safe_path(name)
        assert re.fullmatch("[0-9a-f]{64}",digest) and name not in sums and name!="SHA256SUMS"
        sums[name]=digest
    actual={p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    assert actual==set(sums)|{"SHA256SUMS"}
    assert all(sha(regular(out/name))==h for name,h in sums.items())
    r=load(regular(out/"receipt.json"));m=load(regular(out/"input-map.json"))
    assert r["schema"]=="tria-r100-format-receipt-v1" and r["failure"] is None
    assert r["base"]==m["base"] and r["source"]==m["source"] and r["inputMapSha256"]==sums["input-map.json"]
    assert len(r["commands"])==15
    expected_commands=[(phase,["cargo","+"+VERSION,"fmt","--manifest-path",manifest,"--all"]+
            (["--","--check"] if phase=="check" else []))
            for phase in ("format","format-again","check") for manifest in MANIFESTS]
    for i,(row,(phase,argv)) in enumerate(zip(r["commands"],expected_commands)):
        assert row["phase"]==phase and row["argv"]==argv and row["exit"]==0
        assert regular(out/f"logs/{i:02}.stdout")==regular(out/f"logs/{i:02}.stderr")==b""
        assert row["stdoutSha256"]==row["stderrSha256"]==sha(b"")
    assert regular(out/"toolchain.txt")==b"".join(TOOLS)
    tool_argv=(["rustc","+"+VERSION,"-Vv"],["rustfmt","+"+VERSION,"-V"],["cargo","+"+VERSION,"-V"])
    assert len(r["toolchain"])==len(TOOLS)==3
    for i,(row,argv,expected) in enumerate(zip(r["toolchain"],tool_argv,TOOLS)):
        assert row["argv"]==argv and row["exit"]==0 and regular(out/f"tools/{i}.stdout")==expected
        assert not regular(out/f"tools/{i}.stderr") and row["stdoutSha256"]==sha(expected) and row["stderrSha256"]==sha(b"")
    for role in ("base","source","host"):
        raw=regular(out/(role+"-commit.raw"));ident=r[role]
        assert hashlib.sha1(b"commit "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==ident["commit"]
        headers=raw.split(b"\n\n",1)[0].splitlines()
        assert headers[0]==b"tree "+ident["tree"].encode()
        assert [h[7:].decode() for h in headers if h.startswith(b"parent ")]==ident["parents"]
    assert r["host"]["parents"]==[r["source"]["commit"]]
    assert r["formatterPatchSha256"]==sums["formatter.patch"]
    assert len(r["rows"])==len(m["rust"])
    reviews=[]
    for row,original in zip(r["rows"],m["rust"]):
        assert all(row[k]==v for k,v in original.items())
        p=safe_path(row["path"]);b=regular(out/"before"/p);a=regular(out/"after"/p)
        assert sha(b)==row["beforeSha256"] and len(b)==row["beforeBytes"]
        assert sha(a)==row["afterSha256"] and len(a)==row["afterBytes"] and row["changed"]==(a!=b)
        check=classify(b,a);assert all(row[k]==v for k,v in check.items())
        if check["requiresReview"]:reviews.append(row)
    # Reproduce the exact Git diff against only the immutable before files.
    # This writes an ephemeral copy, never the caller's product checkout.
    with tempfile.TemporaryDirectory(prefix="r100-format-patch-audit-") as folder:
        work=Path(folder)
        for row in r["rows"]:
            p=row["path"];put(work,p,regular(out/"before"/p))
        patch=regular(out/"formatter.patch")
        if patch:
            names=re.findall(rb"^diff --git a/(\S+) b/(\S+)$",patch,re.M)
            expected={v["path"] for v in r["rows"] if v["changed"]}
            assert len(names)==len(expected) and {a.decode() for a,b in names if a==b}==expected, names
            subprocess.run(["git","apply","--check",str(out/"formatter.patch")],cwd=work,check=True)
            subprocess.run(["git","apply",str(out/"formatter.patch")],cwd=work,check=True)
        else:assert not any(v["changed"] for v in r["rows"])
        assert {f.relative_to(work).as_posix() for f in work.rglob("*") if f.is_file()}=={v["path"] for v in r["rows"]}
        for row in r["rows"]:assert regular(work/row["path"])==regular(out/"after"/row["path"])
    assert [v["path"] for v in reviews]==r["reviewRequired"]
    assert r["normalizationAdmitted"] == (not reviews)
    if reviews:
        if args.review is None:
            print("FORMAT_TOKEN_REVIEW_REQUIRED",json.dumps([v["path"] for v in reviews]))
            return 2
        approval=load(regular(args.review.resolve()))
        assert approval["schema"]=="tria-r100-format-review-v1" and approval["sourceCommit"]==r["source"]["commit"]
        assert approval["sourceTree"]==r["source"]["tree"] and approval["formatterPatchSha256"]==r["formatterPatchSha256"]
        approved={v["path"]:v for v in approval["files"]};assert len(approved)==len(approval["files"])
        assert set(approved)=={v["path"] for v in reviews}
        for row in reviews:
            a=approved[row["path"]]
            assert all(a[k]==row[k] for k in ("beforeSha256","afterSha256","classification","frozen"))
            assert a["decision"]=="approved-format-only" and a["reviewedTokenChanges"] is True
            assert isinstance(a["reviewer"],str) and a["reviewer"].strip()
            assert isinstance(a["rationale"],str) and a["rationale"].strip()
    print("FORMAT_ARTIFACT_VERIFIED",len(r["rows"]),r["changed"],"normalization-admitted")
    return 0

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    a=sub.add_parser("map");a.add_argument("--repo",type=Path,required=True);a.add_argument("--base",required=True);a.add_argument("--base-tree",required=True);a.add_argument("--source",required=True);a.add_argument("--source-tree",required=True);a.add_argument("--frozen",action="append",default=[])
    a=sub.add_parser("observe");a.add_argument("--repo",type=Path,required=True);a.add_argument("--input",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--base",required=True);a.add_argument("--base-tree",required=True);a.add_argument("--host",required=True);a.add_argument("--ref")
    a=sub.add_parser("audit");a.add_argument("--artifact",type=Path,required=True);a.add_argument("--review",type=Path)
    sub.add_parser("selftest")
    args=p.parse_args()
    if args.mode=="map":
        print(canonical(make_map(args.repo.resolve(),args.base,args.source,args.base_tree,args.source_tree,args.frozen)).decode(),end="")
    elif args.mode=="observe":observe(args)
    elif args.mode=="audit":return audit(args)
    else:selftest()
    return 0

if __name__=="__main__":
    raise SystemExit(main())

