#!/usr/bin/env python3
"""Independent pure planar rectangle projection for the R45 hierarchy fixture.

This intentionally uses projected rectangle bounds, not the JS inverse-coordinate
classifier. It does not import any renderer and produces only analytic receipts.
"""
import hashlib
import json
import math
import struct

WIDTH, HEIGHT = 800, 600
PALETTE = [(97,173,246,255),(246,158,97,255),(97,218,184,255),(229,215,249,255)]
f32 = lambda value: struct.unpack("<f",struct.pack("<f",value))[0]


def rotate(q,x,y):
    return ((x,y),(-y,x),(-x,-y),(y,-x))[q]


def calculate(side, phase):
    assert side in (16,32) and phase in range(4)
    pixels_per_unit = HEIGHT/(6*math.tan(f32(math.pi/3)/2))
    cut=f32(-.1); cell=2/side; scale=f32(.8*cell); axis=side//4
    out=bytearray(bytes([0,0,0,255])*(WIDTH*HEIGHT))
    mask=bytearray(WIDTH*HEIGHT); counts=[0]*4
    for gy in range(axis):
        for gx in range(axis):
            q=(phase+gx+2*gy)%4
            cx=f32(f32(-1+(gx+.5)*4*cell)+(-1 if phase%2==0 else 1)*cell/16)
            cy=f32(1-(gy+.5)*4*cell)
            for ly in range(4):
                for lx in range(4):
                    tx,ty=rotate(q,f32((lx-1.5)*cell),f32((1.5-ly)*cell))
                    tx+=cx; ty+=cy
                    color=(gx+2*gy+ly+2*lx)%4; rgba=bytes(PALETTE[color])
                    for x0,y0,x1,y1 in ((-.5,-.5,cut,.5),(cut,-.5,.5,cut)):
                        # Project all four corners, then enumerate only pixel
                        # centers inside screen-space rectangle extents.
                        points=[rotate(q,x*scale,y*scale) for x in (x0,x1) for y in (y0,y1)]
                        xx=[WIDTH/2+(tx+x)*pixels_per_unit for x,y in points]
                        yy=[HEIGHT/2-(ty+y)*pixels_per_unit for x,y in points]
                        for y in range(max(0,math.ceil(min(yy)-.5)),min(HEIGHT,math.ceil(max(yy)-.5))):
                            for x in range(max(0,math.ceil(min(xx)-.5)),min(WIDTH,math.ceil(max(xx)-.5))):
                                i=y*WIDTH+x
                                assert not mask[i], "unexpected analytic rectangle overlap"
                                mask[i]=1;out[4*i:4*i+4]=rgba;counts[color]+=1
    return {"side":side,"phase":phase,"foreground":sum(mask),"paletteCounts":counts,
            "idealRgbaSha256":hashlib.sha256(out).hexdigest(),"idealMaskSha256":hashlib.sha256(mask).hexdigest()}


if __name__=="__main__":
    rows=[calculate(side,phase) for side in (16,32) for phase in range(4)]
    assert len({row["idealMaskSha256"] for row in rows})==8
    print(json.dumps({"scope":"Pure independent projected-rectangle oracle; no renderer or timing", "rows":rows},indent=2))
