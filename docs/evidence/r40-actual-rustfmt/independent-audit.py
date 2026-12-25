#!/usr/bin/env python3
"""Independent audit of existing actual rustfmt artifact and exact Git source.

No formatting, compilation, source checkout, network, or product runtime.
Python 3 + the existing Pygments Rust lexer (2.21.0) are used only for token
classification; Git's exact content hashes/patch and the hosted rustfmt exit
receipts are independently compared as bytes.
"""
import collections,difflib,hashlib,io,json,re,subprocess,sys,zipfile
from pathlib import Path,PurePosixPath
import pygments
from pygments import lex
from pygments.lexers import RustLexer
from pygments.token import Text,Whitespace
D=lambda b:hashlib.sha256(b).hexdigest()
PARENT="a9084e2a67371c96db82b94ed9f1f677ff85f446"
PARENT_TREE="7ffd547a9ad447f1d387f87c2232d72c5c2e025c"
FORMATTED="42b72ee86f9f196d18907980d4de66056026e03c"
FORMATTED_TREE="f959b0595333e811af9968dfc07052afda35e2da"
EXPECT={
 "crates/tria-physics/src/lib.rs":{},
 "crates/tria-physics/tests/r40_filtered_raycast.rs":{"remove_terminal_comma":2},
 "crates/tria-physics/tests/r40_raycast_legacy_controls.rs":{"remove_terminal_comma":2},
 "crates/tria-render/src/frame.rs":{"insert_terminal_comma":1,"match_tail_open":1,"match_tail_close_for_comma":1},
 "crates/tria-render/src/raster.rs":{},
 "crates/tria-wasm/src/engine_tests.rs":{"insert_terminal_comma":1},
 "crates/tria-wasm/src/geometry.rs":{},
 "crates/tria-wgpu/src/scene.rs":{},
 "crates/tria-wgpu/tests/r40_dual_uv_sampling.rs":{"insert_terminal_comma":1},
 "crates/tria-wgpu/tests/r40_orthographic_transparency_order.rs":{"remove_terminal_comma":1,"insert_terminal_comma":6,"tuple_accessor_lexer_regroup":1},
 "crates/tria/src/export.rs":{},
 "crates/tria/src/import.rs":{"insert_terminal_comma":1},
 "crates/tria/tests/gltf_import.rs":{"remove_terminal_comma":1},
 "crates/tria/tests/r40_gltf_dual_uv_slots.rs":{"insert_terminal_comma":2,"remove_terminal_comma":1,"match_tail_open":1,"match_tail_close_for_comma":1},
}
def need(v,m):
    if not v:raise ValueError(m)
def blob(b):return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def safe(n):
    p=PurePosixPath(n);return bool(p.parts) and str(p)==n and not p.is_absolute() and all(c not in (".","..","") for c in p.parts)
def tokens(b):
    # Only lexer whitespace is disregarded. Literal and comment/doc tokens
    # (including their contents) are retained exactly, not text-stripped.
    return [(str(t),v) for t,v in lex(b.decode("utf-8"),RustLexer()) if t not in Whitespace and not(t in Text and v.isspace())]
def values(t):return [v for _,v in t]
def group_proof(seq,comma):
    # All changes are terminal commas inside an array or parentheses. A
    # trailing comma in a call is optional even with one argument; a tuple
    # requires the earlier separator to keep its cardinality.
    need(seq[comma]==("Token.Punctuation",",") and seq[comma+1][1] in (")","]"),"not terminal comma in supported group")
    punct=lambda t:t[0]=="Token.Punctuation"
    close=seq[comma+1][1];matching={")":"(","]":"[","}":"{"};stack=[close];internal=0
    start=None
    for i in range(comma-1,-1,-1):
        t=seq[i]
        if not punct(t):continue
        v=t[1]
        if v in matching:stack.append(v)
        elif v in matching.values():
            need(bool(stack) and matching[stack[-1]]==v,"unbalanced delimiter in comma proof")
            stack.pop()
            if not stack:start=i;break
        elif v=="," and len(stack)==1:internal+=1
    need(start is not None,"terminal comma group opener absent")
    before=seq[start-1] if start else ("","")
    safe_single=close=="]" or internal>0 or before[0].startswith(("Token.Name","Token.Keyword")) or before[1] in ("!",")","]",">")
    need(safe_single,"possible one-element tuple cardinality alteration")
    return {"closing":close,"earlierTopLevelCommas":internal,"preceding":before}
def classify(path,old,new):
    a,b=tokens(old),tokens(new);changes=[];counts=collections.Counter()
    if a!=b:
        # Exact stable token alignment; no general punctuation normalization.
        matcher=difflib.SequenceMatcher(None,a,b,autojunk=False)
        for tag,i,j,k,l in matcher.get_opcodes():
            if tag=="equal":continue
            x,y=a[i:j],b[k:l];vx,vy=values(x),values(y);detail={}
            if vx==[","] and not y:
                kind="remove_terminal_comma";detail=group_proof(a,i)
            elif not x and vy==[","]:
                kind="insert_terminal_comma";detail=group_proof(b,k)
            elif path in ("crates/tria-render/src/frame.rs","crates/tria/tests/r40_gltf_dual_uv_slots.rs") and not x and vy==["{"]:
                need(values(a[i-2:i])==["=",">"],"only single tail match-arm brace open")
                kind="match_tail_open"
                if path.endswith("frame.rs"):
                    need(values(a[i:i+9])==["descending_signed_depth_key","(","parallel_transparency_depth","(","center",",","view_z",")",")"],"exact same depth tail expression")
                else:
                    need(a[i][1]=='r#"{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TEXCOORD_1":3,"TEXCOORD_2":3}"#',"exact same raw string tail expression")
            elif path in ("crates/tria-render/src/frame.rs","crates/tria/tests/r40_gltf_dual_uv_slots.rs") and vx==[","] and vy==["}"]:
                kind="match_tail_close_for_comma"
                need((path.endswith("frame.rs") and values(a[i-3:i])==["view_z",")",")"]) or (path.endswith("r40_gltf_dual_uv_slots.rs") and a[i-1][1]=='r#"{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TEXCOORD_1":3,"TEXCOORD_2":3}"#'),"exact unchanged tail before added brace; no semicolon")
            elif path=="crates/tria-wgpu/tests/r40_orthographic_transparency_order.rs" and x==[("Token.Literal.Number.Float","0.")] and y==[("Token.Literal.Number.Integer","0"),("Token.Punctuation",".")]:
                need(values(a[i-4:i])==[">","(",")","."] and values(a[j:j+3])==["iter","(",")"],"only formatter wrapping .as_chunks::<4>().0.iter()")
                kind="tuple_accessor_lexer_regroup"
            else:raise ValueError(f"unexpected nonwhitespace token change {path}: {x!r} -> {y!r}")
            counts[kind]+=1
            changes.append({"kind":kind,"oldTokenIndex":i,"newTokenIndex":k,"old":x,"new":y,"contextBefore":values(a[max(0,i-4):i]),"contextAfter":values(a[j:j+4]),"detail":detail})
    need(dict(counts)==EXPECT[path],f"exact allowed token-change inventory {path}: {counts}")
    return {"oldTokens":len(a),"newTokens":len(b),"changes":changes,"counts":dict(counts),"literalAndCommentTokensRetained":True}
def main():
    need(len(sys.argv)==4,"usage: exact-original-rustfmt.zip repository-containing-both-immutable-commits output-json")
    artifact,repo,out=map(Path,sys.argv[1:])
    raw=artifact.read_bytes();need(len(raw)==300126 and D(raw)=="305b2f1b9796125b0bbfd30dc01aecf1a1daef4bca33713343263b30c21803b7","actual exact provider outer artifact")
    z=zipfile.ZipFile(io.BytesIO(raw));need(len(z.infolist())==51 and len(set(z.namelist()))==51 and z.testzip() is None and all(safe(n) and not n.endswith("/") for n in z.namelist()),"actual exact51 ZIP paths CRC")
    files={n:z.read(n) for n in z.namelist()};manifest=files["SHA256SUMS"]
    need(D(manifest)=="568487d6bf36ee5e98eb1a6e39e154ff88a70b77f438185db232aee6bd49f0a7","actual exact manifest")
    hashes={}
    for line in manifest.decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  (?:\./)?(.+)",line)
        need(m and safe(m[2]) and m[2] not in hashes,"exact unique manifest row")
        hashes[m[2]]=m[1]
    need(len(hashes)==50 and set(hashes)==set(files)-{"SHA256SUMS"} and all(D(files[n])==h for n,h in hashes.items()),"all actual SHA256SUMS bytes")
    need(files["source.txt"].decode().splitlines()==["5de5187d646cb62b13246436aeddc428d143bb7b","842e3631b6c7d431bce61c7f8b319b3c01e591e0",PARENT,PARENT_TREE,"3e4497620c6d8baa21d9a3b6942c5156c993fb45"],"actual helper/source/tree input")
    need(b"rustfmt 1.12.0-stable (4fe83d837d 2026-12-22)" in files["toolchain.txt"],"actual formatter provenance")
    check={}
    for manifest_name in ("core","showcase-game","studio","tria-wasm","tria-wgpu"):
        for phase,want in (("before",1),("format",0),("after",0)):
            prefix=phase+"-"+manifest_name;rc=files[prefix+".exit"];log=files[prefix+".log"]
            need(rc==f"{want}\n".encode() and bool(log)==(phase=="before"),"actual check/formatter exit and log "+prefix)
            check[prefix]={"exit":want,"exitSha256":D(rc),"logBytes":len(log),"logSha256":D(log)}
    def git(*args):return subprocess.check_output(["git","-C",str(repo),*args])
    need(git("rev-parse",PARENT+"^{tree}").decode().strip()==PARENT_TREE and git("rev-parse",FORMATTED+"^{tree}").decode().strip()==FORMATTED_TREE and git("rev-parse",FORMATTED+"^").decode().strip()==PARENT,"local exact immutable parent/tree")
    m=json.loads(files["format-map.json"]);need(m["source"]==PARENT and m["tree"]==PARENT_TREE and m["allFiveActualFormatChecksPassed"] is True,"host formatter map exact input")
    rows=m["paths"];need(len(rows)==14 and {q["path"] for q in rows}==set(EXPECT) and set(git("diff","--name-only",PARENT,FORMATTED).decode().splitlines())==set(EXPECT),"exact14 formatting path scope")
    patch=files["format.patch"];need(len(patch)==53411 and D(patch)==m["patchSha256"]=="60d0a9e929df9808069111714e138a0a30e19b3110b8cc5818c4039462da617b" and patch==git("diff","--binary","--no-ext-diff",PARENT,FORMATTED),"hosted exact diff equals Git committed patch")
    need({n.removeprefix("formatted/") for n in files if n.startswith("formatted/")}==set(EXPECT),"exact14 archived formatted paths (not evidence duplication)")
    need(pygments.__version__=="2.21.0","exact audit lexer version")
    audited={};totals=collections.Counter()
    for q in rows:
        path=q["path"];old=git("show",PARENT+":"+path);new=git("show",FORMATTED+":"+path)
        for ref,prefix,b in ((PARENT,"old",old),(FORMATTED,"new",new)):
            need(q["mode"]=="100644" and git("ls-tree",ref,"--",path).decode().strip()==f'100644 blob {q[prefix+"Blob"]}\t{path}' and blob(b)==q[prefix+"Blob"] and D(b)==q[prefix+"Sha256"] and len(b)==q[prefix+"Bytes"],"exact immutable mode/source bytes "+path+" "+prefix)
        need(new==files["formatted/"+path],"committed bytes exact hosted rustfmt output "+path)
        semantics=classify(path,old,new);totals.update(semantics["counts"]);audited[path]={"map":q,"lexical":semantics}
    result={"schema":1,"scope":"Actual hosted five-manifest rustfmt result, independently verified archive, Git patch and allowed lexical formatting changes. Not a compiler or product test, no semantic claim beyond this exact patch.","provider":{"run":51713993479,"job":159864554532,"artifact":17819553729,"bytes":len(raw),"sha256":D(raw),"zipEntries":51,"manifestEntries":50,"manifestSha256":D(manifest)},"source":{"parent":PARENT,"parentTree":PARENT_TREE,"formatted":FORMATTED,"formattedTree":FORMATTED_TREE,"exactModifiedPaths":14},"patch":{"bytes":len(patch),"sha256":D(patch),"exactGitAndHosted":True},"toolchain":files["toolchain.txt"].decode(),"checks":check,"lexer":{"name":"Pygments RustLexer","version":pygments.__version__,"changes":dict(totals)},"pathAudit":audited}
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("provider","source","patch","lexer")}))
if __name__=="__main__":main()
