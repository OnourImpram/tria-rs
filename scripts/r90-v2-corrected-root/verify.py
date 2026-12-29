"""Exact doc-only V2 source and untouched V1/compiler scope. No build evidence fabricated."""
import hashlib,json,os,re,sys,subprocess
from pathlib import Path
P=Path('scripts/r90-v2-corrected-root')
BASE='3701e887bccf1c54a2c3b54ec864ef1f61241652'
BT='9ee55b6c62f4e7297ba75f91ece551bf264d0e8d'
CANON='5337bb2ba821b8ea66cd0ee1fd8272f80459ac28'
CT='73d5fac380054c2809fd7327fca0712e61f3ec82'
PRE='3771b95bcc51efad4c6a88eab2d06ba42fd2c7b2'
PT='a7d761950d21e3b604ad7e98f4910a6a811cb217'
N='76c710779c18ab2c6422e6368e3d9e380597da2f'
NT='01f1acd021a6e6d751300c27456b980d553e7eff'
DOC='b921fd80078fe1f8eb82c0196ef716a29b90aa92'
DT='443f71d2e42a141b226c91870d873a9508d6c25c'
V1='8cb423456eae79362e814c782fbbfd5aeda883d3'
V1T='7af8ff428871af5f905c388bb1c5259cc269c326'
README='packages/tria-web/README.md'
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def gid(k,b):return hashlib.sha1(k.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def identity(c,t,parents=None):
    b=g('cat-file','commit',c); h=b.split(b'\n\n',1)[0].splitlines()
    assert gid('commit',b)==c and h[0]==b'tree '+t.encode()
    if parents is not None:assert [x.decode()[7:]for x in h if x.startswith(b'parent ')]==parents
def status(a,b):
    d={}
    for l in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
        k,p=l.split('\t');assert k in ('M','A') and p not in d;d[p]=k
    return d
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==Path.cwd()/p
    return p.read_bytes()
def pins(file,expected,ref):
    b=read(file);d={}
    for l in b.decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',l);assert m and m[2] not in d;d[m[2]]=m[1]
    assert list(d)==sorted(expected) and set(d)==set(expected)
    assert b==''.join(f'{d[n]}  {n}\n' for n in d).encode()
    for n,h in d.items():
        p=Path(n);assert not p.is_absolute() and not set(p.parts)&{'.','..'}
        raw=read(p);assert sha(raw)==h and raw==g('show',ref+':'+n)==g('show',HEAD+':'+n),n
        assert gid('blob',raw)==g('rev-parse',ref+':'+n).decode().strip(),n
HEAD,HT=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert HEAD==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=all')
identity(BASE,BT);identity(CANON,CT,[BASE]);identity(PRE,PT,[CANON]);identity(N,NT,[PRE]);identity(DOC,DT,[N]);identity(V1,V1T,[N]);identity(HEAD,HT,[DOC])
assert status(N,DOC)=={README:'M'} and len(status(N,V1))==76
assert sha(g('show',V1+':scripts/r90-corrected-root/helper-pins.sha256'))=='42c03d66c376c88c6612cc11aa9fea8dda1b6b0ea1eb35b81c6f480f930512c9'
assert sha(g('show',V1+':.github/workflows/ci.yml'))=='6ad851475d3e0911edde70889ebf3f7d0db6d2a2b5ee52321fc9951d82324abc'
old=g('show',N+':'+README);new=g('show',DOC+':'+README)
assert (len(old),sha(old))==(109896,'b2852f66d6bf1c40cbf6ba14ab73bc659f9990a29787faefc6e4c11e08310e43')
assert (len(new),sha(new))==(110035,'88351413ec3faabd79f76a77d783d43c70ddc947ccb71b8a5f6674ab46824cc8')
a=b'const metadata = engine.textures.getMetadata(inspectableTexture);'
b=b'const metadataTexture = engine.textures.create(\n  { width: 1, height: 1, data: new Uint8Array([255, 0, 0, 255]) },\n  { filter: "nearest" }\n);\nconst metadata = engine.textures.getMetadata(metadataTexture);'
assert old.count(a)==1 and old.replace(a,b,1)==new and new.replace(b,a,1)==old
s=status(BASE,DOC);assert len(s)==49 and set(s)==set(status(BASE,N))
h=status(DOC,HEAD)
assert not set(s)&set(h) and h.get('.github/workflows/ci.yml')=='M'
assert all(v=='A' for k,v in h.items()if k!='.github/workflows/ci.yml')
exclude={'.github/workflows/ci.yml',str(P/'helper-pins.sha256')};assert exclude<=set(h)
pins(P/'source-pins.sha256',s,DOC);pins(P/'helper-pins.sha256',set(h)-exclude,HEAD)
sys.path.insert(0,str(Path.cwd()/'scripts'))
from artifact_inputs import input_snapshot
from package import project
names={n for n,_ in project(rebuilding_web=True)}
prior=json.loads(g('show',V1+':scripts/r90-fresh-host/source-pins.json'))
web=input_snapshot(Path.cwd(),names,'web');studio=input_snapshot(Path.cwd(),names,'studio')
assert web==prior['web']['snapshot'] and studio==prior['studio']
assert (len(web['files']),web['sha256'],len(studio['files']),studio['sha256'])==(368,'2717c4883a0f2614ee2c801c9575eb0de5a4f7423809a60200ae6fcbb1c3e51b',282,'a8394d2cb3482f717e98c56975e8914c1e4ec7be46995f0d8e8396c965dae8d7')
assert all(sha(g('show',N+':'+n))==v==sha(g('show',DOC+':'+n))==sha(g('show',HEAD+':'+n)) for n,v in {**web['files'],**studio['files']}.items())
print('R90_V2_ROOT_EXACT',HEAD,DOC,len(s),len(h),len(web['files']),len(studio['files']),flush=True)
