import hashlib,json,re
def need(x,m):
    if not x:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def rows(lines,tag,tap):
    lead="# " if tap else "";prefix=lead+tag+" ";limit=65536+len(lead);res=[];splits=[]
    for i,line in enumerate(lines):
        if not line.startswith(prefix):continue
        x=line[len(prefix):]
        if tag=="R89_PCD_EXPORT_WEB" and len(line.encode())==limit and '"case":"healthy"' in x:
            need(x.count('"frame":"')==1 and ',"glb":"' not in x and i+1<len(lines),"exact scoped PCD boundary")
            a=x.split('"frame":"',1)[1];y=lines[i+1]
            need(re.fullmatch(r"[0-9a-f]+",a) and len(a)<61440 and y.startswith(lead) and len(y.encode())<limit and re.fullmatch(r'[0-9a-f]+","glb":"[0-9a-f]+"}',y[len(lead):]),"exact PCD full hex continuation")
            x+=y[len(lead):];splits.append(L(x)["entry"])
        if tag=="R89_PCD_EXPORT_WEB":
            obj=L(x)
            if obj["case"]=="healthy":need(len(obj["frame"])==61440 and re.fullmatch(r"[0-9a-f]+",obj["frame"])and re.fullmatch(r"[0-9a-f]+",obj["glb"]),"complete healthy PCD logical row")
        res.append(x)
    if tag=="R94_TEXTURE_USES_WEB":
        need(len(res)==8,"exact eight prior R94 texture logical rows")
        b=[];edits=[]
        for line in res:
            if '"case":"control"' not in line:
                need("\\" not in line and len(line.encode())<65536,"no non-control R94 reporter escapes");b.append(line);continue
            begin,end=',"json":"','","oldRemoveCount":'
            need(len(line.encode())<65536 and line.count(begin)==line.count(end)==1,"exact unsplit R94 embedded JSON field")
            lo=line.index(begin)+len(begin);hi=line.index(end,lo);field=line[lo:hi]
            count=480 if tap else 240
            need("\\" not in line[:lo] and "\\" not in line[hi:] and field.count("\\")==count,"exact only prior control field escape")
            if tap:
                need(field.count("\\\\")==240,"exact paired R94 transport")
                restored=field.replace("\\\\","\\")
                need(restored.replace("\\","\\\\")==field and restored.count("\\")==240,"literal field inverse")
            else:restored=field
            x=line[:lo]+restored+line[hi:];r=L(x)
            need(r["case"]=="control" and r["entry"]==("CPU","GPU-capable CPU")[len(edits)] and isinstance(L(r["gold"]["json"]),dict) and json.dumps(r,separators=(",",":"),ensure_ascii=False)==x,"exact complete retained R94 logical row")
            b.append(x);edits.append(r["entry"])
        need(edits==["CPU","GPU-capable CPU"],"exact two prior R94 controls");res=b
    need(not splits or splits==["CPU","GPU-capable CPU"],"only exactly expected two PCD continuations")
    return res

def binary_exports(b):
    need(b[:8]==b"\0asm\1\0\0\0","actual WASM binary header")
    def leb(i,e):
        v=0
        for sh in range(0,35,7):
            need(i<e,"bounded wasm uleb");x=b[i];i+=1;v|=(x&127)<<sh
            if x<128:need(v<=0xffffffff,"bounded u32");return v,i
        raise ValueError("uleb overflow")
    i=8;rows=[];found=False
    while i<len(b):
        k=b[i];n,j=leb(i+1,len(b));end=j+n;need(end<=len(b),"complete WASM section")
        if k==7:
            need(not found,"one exact WASM export section");found=True;c,j=leb(j,end)
            for _ in range(c):
                n,j=leb(j,end);need(j+n<end,"actual export name");name=b[j:j+n].decode();j+=n;k0=b[j];j+=1;_,j=leb(j,end);need(k0<5,"valid export kind")
                if name.startswith("triaengine_"):rows.append([name,("function","table","memory","global","tag")[k0]])
            need(j==end and len(rows)==len({x[0]for x in rows}),"complete exact unique export entries")
        i=end
    need(found,"actual exports section")
    return sorted(rows)
