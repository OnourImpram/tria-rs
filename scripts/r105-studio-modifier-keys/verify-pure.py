#!/usr/bin/env python3
"""Exact controlled listener dispatch oracle; no browser or OS claim."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
 if not v:raise ValueError(m)
def read(p):
 p=Path(p);need(p.is_file()and not p.is_symlink()and p.resolve()==p,'regular literal '+str(p));return p.read_bytes()
def pairs(items):
 d={}
 for k,v in items:need(k not in d,'duplicate JSON '+k);d[k]=v
 return d
J=lambda b:json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def main():
 p=argparse.ArgumentParser()
 for n in ('host','source','tap','stderr','exit'):p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--mode',choices=('old','green'),required=True);a=p.parse_args()
 t,r,tap,stderr,exit=map(lambda x:x.resolve(),(a.host,a.source,a.tap,a.stderr,a.exit));s=Path(__file__).resolve().parent
 c,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 host,ht=git(t,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 need(not git(r,'status','--porcelain','--untracked-files=no')and not git(t,'status','--porcelain','--untracked-files=no'),'literal clean source/host')
 h=read(r/'apps/studio/index.html');need(h==git(r,'show','HEAD:apps/studio/index.html'),'literal actual source HTML')
 begin=b'// Keyboard shortcuts (1-9, 0 switch scenes;';end=b'new ResizeObserver('
 need(h.count(begin)==h.count(end)==1 and h.index(begin)<h.index(end),'literal listener block')
 block=h[h.index(begin):h.index(end)];matrix=read(s/'matrix.json');fixture=read(s/'modifier-routing.test.cjs')
 for path,b in ((s/'matrix.json',matrix),(s/'modifier-routing.test.cjs',fixture)):
  need(git(t,'show','HEAD:'+path.relative_to(t).as_posix())==b,'literal current fixture '+path.name)
 need(H(matrix)=='53069626551f028961d16c0373b0b8512c0178b376a983c3e4ea166406e673f4'and H(fixture)=='bc4d86aa1e5303f835d071765a5374423497168dc507dbc8a1054fec73858f47','frozen matrix and fixture')
 old=a.mode=='old'
 if old:
  need((c,tree)==('e962137a1b61ae4a4b923966d8e082dcef0f54ac','5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0')and H(h)=='6ccfa2942f7ca6fb7d642448c4f1f5cac4552dbe28e85d4fd863729bcd516954'and H(block)=='40bf0914361ed0cf0bdd7cd1f5da52f7443792fbf1d55c09aeeded4dac0dc319','exact accepted old source')
 else:need(H(block)!='40bf0914361ed0cf0bdd7cd1f5da52f7443792fbf1d55c09aeeded4dac0dc319','changed current handler')
 raw=read(tap);need(read(stderr)==b''and read(exit)==(b'1\n'if old else b'0\n'),'actual controlled test exit')
 lines=raw.decode('utf8').splitlines();m=J(matrix)
 source_rows=[J(x.removeprefix('# R105_MODIFIER_SOURCE '))for x in lines if x.startswith('# R105_MODIFIER_SOURCE ')]
 need(source_rows==[dict(htmlSha256=H(h),blockSha256=H(block),matrixSha256=H(matrix))],'literal actual source extraction')
 rows=[J(x.removeprefix('# R105_MODIFIER '))for x in lines if x.startswith('# R105_MODIFIER ')]
 need(rows==[{'id':q['id'],**q['old'if old else'desired']}for q in m],'exact complete raw action and preventDefault oracle')
 titles=[f'{"not ok"if old and q["required"]else"ok"} {i+1} - R105_{"REQUIRED"if q["required"]else"POSITIVE"} {q["id"]}'for i,q in enumerate(m)]
 need([x for x in lines if re.fullmatch(r'(?:not )?ok \d+ - .*',x)]==titles,'all exact named expected outcomes')
 need(all(x in lines for x in ('1..35','# tests 35','# suites 0','# pass '+('21'if old else'35'),'# fail '+('14'if old else'0'),'# cancelled 0','# skipped 0','# todo 0')),'exact TAP totals')
 need(lines.count("  code: 'ERR_ASSERTION'")== (14 if old else 0),'only named assertion failures')
 print(json.dumps({'schema':'tria-r105-modifier-pure-independent-v1','mode':a.mode,'host':{'commit':host,'tree':ht},'source':{'commit':c,'tree':tree,**source_rows[0]},'fixtureSha256':H(fixture),'matrixSha256':H(matrix),'tapSha256':H(raw),'requiredRed':14 if old else 0,'requiredPassed':0 if old else 14,'healthy':21,'rows':rows,'scope':'actual literal listener extracted into controlled Node dispatch; not DOM/native browser or OS shortcut evidence'},sort_keys=True,indent=2))
if __name__=='__main__':main()
