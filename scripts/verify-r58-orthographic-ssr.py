#!/usr/bin/env python3
"""Fail-closed independent replay of the real native R58 orthographic SSR witness.

Only raw readbacks are used for output classification; logs bind the actual
adapter, requested controls, draw stats and terminal assertion to those bytes.
This proves a bounded same-backend geometry/color oracle, not physical GPU or
cross-backend parity, general reflection correctness or a speed claim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

W = H = 256
ROI = [(x, y) for y in range(126, 130) for x in range(126, 130)]
MODES = [('WebGpuFull', 1), ('WebGpuFull', 4), ('WebGl2Downlevel', 1)]
COLORS = {'red': (0, (255, 0, 0, 255)), 'blue': (2, (0, 0, 255, 255))}
STAGES = [('off','false','1','0.5'), ('off-short','false','1','0.05'),
          ('zero','true','0','0.5'), ('short','true','1','0.05'),
          ('long','true','1','0.5'), ('repeat','true','1','0.5')]
PREFIX = 'test actual_orthographic_ssr_parallel_camera_invariance ... '
ADAPTER = re.compile(r'R58_SSR_ADAPTER mode=(\d+) tier=(\w+) samples=(\d+) AdapterInfo \{ (.+) \}')
ROW = re.compile(r'R58_SSR_ROW mode=(\d+) color=(red|blue) camera=(center|shift|perspective|legacy) stage=([\w-]+) enabled=(true|false) intensity=(\S+) distance=(\S+) channel=(\d+) center=(\[[\d, ]+\]) target=(\[[\d, ]+\]) bytes=(\d+) instances=2 triangles=4 draws=2 fence=true')
CASE = re.compile(r'R58_SSR_CASE mode=(\d+) color=(red|blue) classification=(\w+)(?: center_pixels=(\d+) center_total=(\d+) center_wrong=(\d+) shift_pixels=(\d+) shift_total=(\d+) shift_wrong=(\d+) exact_long=(true|false))?')
CONTROL = re.compile(r'R58_SSR_CONTROL mode=(\d+) camera=(perspective|legacy) complete=true')
DONE = re.compile(r'R58_SSR_DONE rows=(\d+) red=(\d+) full_actual=true')
FINAL_RED = 'R58 canonical orthographic SSR parallel camera direction'


def require(condition, what):
    if not condition:
        raise ValueError(what)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pixel(data, x, y):
    i = (y * W + x) * 4
    return tuple(data[i:i+4])


def roi(data):
    return tuple(pixel(data, x, y) for x, y in ROI)


def sensitivity(before, after, channel):
    d = [tuple(b-a for a, b in zip(p, q)) for p,q in zip(roi(before),roi(after))]
    positive = [p[channel] for p in d if p[channel] >= 8]
    wrong = max([0] + [p[c] for p in d for c in range(3) if c != channel])
    return (len(positive), sum(positive), wrong)


def geometry():
    result=[]
    from math import sqrt
    for x,y in ROI:
        xx=(x+.5)/128.-1.; yy=1.-(y+.5)/128.; z=-1.-4.*xx/3.
        ox,oz=xx+.024,z+.018
        t=(-1.0625-oz)/-.28; hit=ox+t*.96
        length=sqrt((xx-1)**2+yy**2+z**2)
        dot=(.8*(xx-1)+.6*z)/length
        wz=z/length-2*dot*.6
        require(.23<t<.35 and .25<hit<.35 and abs(yy)<.012 and ox+.05*.96<.125 and .46<wz<.50 and oz>-1.0625,'independent analytic ROI geometry invalid')
        result.append(dict(x=x,y=y,t=t,hitX=hit,wrongReflectedZ=wz))
    return result


def verify(raw, log, exitcode, expected, prior=None):
    text=log.read_text(); lines=text.splitlines(); markers=[]; prefix=0
    for line in lines:
        if line.startswith(PREFIX+'R58_SSR_ADAPTER '):
            line=line[len(PREFIX):]; prefix+=1
        if line.startswith('R58_SSR_'):
            markers.append(line)
        else:
            require('R58_SSR_' not in line,'unrecognized marker framing')
    require(prefix in (0,1),'duplicate test framing')
    if prefix: require(markers[0].startswith('R58_SSR_ADAPTER mode=0 '),'first adapter framing required')
    adapters={}; rows={}; cases={}; controls=set(); done=[]; order=[]
    for line in markers:
        if m:=ADAPTER.fullmatch(line):
            mode=int(m[1]); require(mode not in adapters and mode in range(3),'adapter inventory')
            tier,samples=MODES[mode]; desc=m[4]
            require((m[2],int(m[3]))==(tier,samples),'tier/sample mismatch')
            require('device_type: Cpu' in desc and 'backend: Vulkan' in desc and re.search(r'name: "[^"]*llvmpipe[^"]*"',desc,re.I),'expected actual software Vulkan adapter')
            adapters[mode]=desc; order.append(('adapter',mode)); continue
        if m:=ROW.fullmatch(line):
            key=(int(m[1]),m[2],m[3],m[4]); require(key not in rows,'duplicate row')
            rows[key]=dict(enabled=m[5],intensity=m[6],distance=m[7],channel=int(m[8]),center=json.loads(m[9]),target=json.loads(m[10]),bytes=int(m[11])); order.append(('row',key)); continue
        if m:=CASE.fullmatch(line):
            key=(int(m[1]),m[2]); require(key not in cases,'duplicate case'); cases[key]=m.groups()[2:];order.append(('case',key));continue
        if m:=CONTROL.fullmatch(line):
            key=(int(m[1]),m[2]);require(key not in controls,'duplicate control');controls.add(key);order.append(('control',key));continue
        if m:=DONE.fullmatch(line):
            done.append((int(m[1]),int(m[2])));order.append(('done',));continue
        raise ValueError('unknown marker '+line)
    require(set(adapters)==set(range(3)) and len(set(adapters.values()))==1,'adapter identity across modes')
    images={}; inventory={}; expected_order=[]; raw_names=set(); joins=[]; actual_red=0
    def load(mode,color,camera):
        channel,target=COLORS[color]; data=[]
        for stage,enabled,intensity,distance in STAGES:
            key=(mode,color,camera,stage); expected_order.append(('row',key))
            name='mode%d-%s-%s-%s.rgba'%key; raw_names.add(name); b=(raw/name).read_bytes()
            require(len(b)==W*H*4 and b[3::4]==bytes([255])*(W*H),'opaque full buffer '+name)
            require(pixel(b,24,128)==(0,0,0,255) and pixel(b,168,128)==target,'independent clear/target '+name)
            if enabled=='false' or intensity=='0':
                require(all(40<=p[0]<=200 and p[0]==p[1]==p[2] for p in roi(b)),'neutral ROI '+name)
            require(rows.get(key)==dict(enabled=enabled,intensity=intensity,distance=distance,channel=channel,center=list(pixel(b,128,128)),target=list(target),bytes=len(b)),'raw row marker '+name)
            data.append(b);images[key]=b;inventory[name]=dict(bytes=len(b),sha256=sha(b))
        require(data[0]==data[1] and data[4]==data[5] and roi(data[0])==roi(data[2]),'off/repeat/zero control');return data
    for mode in range(3):
        expected_order.append(('adapter',mode))
        for color in COLORS:
            channel,_=COLORS[color];a=load(mode,color,'center');b=load(mode,color,'shift');key=(mode,color)
            require(all(a[i]==b[i] for i in range(3)) and roi(a[3])==roi(a[2]) and roi(b[3])==roi(b[2]),'compensated VP and short negative controls')
            expected_order.append(('case',key))
            if mode==2:
                require(all(x==a[0] for x in a+b),'downlevel must remain disabled');expected_case=('healthy_control',None,None,None,None,None,None,None)
                joins.append(dict(mode=mode,color=color,classification='healthy_control'))
            else:
                c=sensitivity(a[2],a[4],channel);s=sensitivity(b[2],b[4],channel)
                require(c[0]==16 and c[2]<=2,'centered positive reflected color')
                old=roi(b[4])==roi(b[2]) and a[4]!=b[4];fixed=s[0]==16 and s[2]<=2 and a[4]==b[4]
                require(old!=fixed,'mixed or inconclusive')
                classification='confirmed_guarded_red' if old else 'no_gap_observed'; actual_red+=int(old)
                expected_case=(classification,*map(str,c+s),str(a[4]==b[4]).lower())
                joins.append(dict(mode=mode,color=color,classification=classification,center=c,shift=s,exactLong=a[4]==b[4]))
            require(cases.get(key)==expected_case,'exact case marker')
        for camera in ('perspective','legacy'):
            a=load(mode,'red',camera);key=(mode,camera);expected_order.append(('control',key))
            require(key in controls,'camera control marker')
            if mode==2: require(all(x==a[0] for x in a),'downlevel fallback raw equality')
            elif camera=='perspective':
                require(roi(a[3])==roi(a[2]),'perspective short control')
                s=sensitivity(a[2],a[4],0);require(s[0]==16 and s[2]<=2,'perspective long positive control')
    expected_order.append(('done',))
    require(order==expected_order and len(rows)==len(images)==len(raw_names)==108 and len(cases)==6 and len(controls)==6,'complete ordered actual marker inventory')
    require(all(p.is_file() and not p.is_symlink() for p in raw.iterdir()) and {p.name for p in raw.iterdir()}==raw_names,'exact raw file inventory')
    target_red=4 if expected=='red' else 0
    require(actual_red==target_red and done==[(108,actual_red)],'terminal guarded classification')
    if expected=='red':
        require(exitcode==101 and text.count(FINAL_RED)==1 and 'test result: FAILED. 0 passed; 1 failed;' in text,'only intentional old terminal failure')
    else:
        require(exitcode==0 and FINAL_RED not in text and 'test result: ok. 1 passed; 0 failed;' in text,'corrected actual terminal success')
    if prior is not None:
        require(prior['verified'] and prior['expected']=='red','prior actual baseline')
        names=[n for n in raw_names if 'perspective' in n or 'legacy' in n or n.startswith('mode2-') or re.search(r'-(off|off-short|zero)\.rgba$',n)]
        require(all(inventory[n]==prior['raw'][n] for n in names),'retained fallback and disabled old/new exact full images')
    else: names=[]
    return dict(verified=True,expected=expected,actualRed=actual_red,rows=108,geometry=geometry(),adapters=adapters,cases=joins,raw=inventory,logSha256=sha(log.read_bytes()),exit=exitcode,priorExactCount=len(names))


def main():
    p=argparse.ArgumentParser(); p.add_argument('--raw',required=True,type=Path);p.add_argument('--log',required=True,type=Path);p.add_argument('--exit-file',required=True,type=Path);p.add_argument('--expect',required=True,choices=['red','green']);p.add_argument('--prior',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    try:
        result=verify(a.raw,a.log,int(a.exit_file.read_text().strip()),a.expect,json.loads(a.prior.read_text()) if a.prior else None)
    except Exception as e:
        result=dict(verified=False,expected=a.expect,error=str(e));a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');raise SystemExit(str(e))
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('R58_SSR_INDEPENDENT_PASS',result['rows'],result['actualRed'],result['priorExactCount'])
if __name__=='__main__': main()
