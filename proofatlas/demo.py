"""Procedural original detail strips and separately imported printed proof cards."""
from datetime import datetime, timedelta, timezone

import numpy as np
from PIL import Image, ImageDraw

from .frame import Frame, Scene


WIDTH, HEIGHT = 466, 288
TRAINING_SOURCE = "proofatlas-sample-f15-v1"
TRAINING_LABEL = "F-15 · Two-pass print sampling and native proof"


def proof_photo(index):
    y,x=np.indices((HEIGHT,WIDTH))
    chart=np.full((HEIGHT,WIDTH,3),[55,63,60],dtype=float)
    stock=(x>=42)&(x<=427)&(y>=39)&(y<=248)
    grain=2.1*np.sin(x/12)+3.3*np.cos((x+y)/17)+2*np.cos(y/15)
    chart[stock]=[208,204,194]
    chart[stock]+=grain[stock,None]
    if index==0:
        for j,code in enumerate((64,96,128,145,80,96,112)):
            chart[(x==184+j)&(y==138)]=[code,code,code]
    else:
        for px in (208,258):
            chart[(abs(x-px)<=7)&(abs(y-169)<=4)]=[132,126,119]
            chart[(x==px)&(y==169)]=[96,96,96]
    dark=(x-79)**2+(y-188)**2<70
    chart[dark]=[64,65,58]
    for col,color in ((76,[53,101,152]),(387,[163,91,61]),(409,[101,140,114])):
        chart[(abs(x-col)<8)&(y>=52)&(y<=61)]=color
    image=Image.fromarray(np.rint(chart.clip(0,255)).astype(np.uint8))
    pen=ImageDraw.Draw(image)
    pen.text((85,49),"F-15 / PRINT SAMPLING CARD",fill=(69,73,60))
    pen.text((105,232),"NATIVE SOURCE MARKS   /   PRINT RECEIPT",fill=(69,73,60))
    return np.asarray(image)


def survey_frames():
    when=datetime(2026,11,28,9,0,tzinfo=timezone.utc)
    labels=("F-15 · Original marker strip","F-15 · True print support","F-15 · Shifted print support",
            "F-15 · Proof stock reference")
    frames=[]
    for index,name in enumerate(labels):
        native=np.ones((HEIGHT,WIDTH),dtype=bool)
        absent={0:(186,138),1:(208,169),2:(258,169)}.get(index)
        if absent:
            native[absent[1],absent[0]]=False
        scene=Scene.read({
            "name":name,"captured_at":(when+timedelta(minutes=index*5)).isoformat(),
            "orientation":"upright","light_mode":"reflected","instrument":"F-15 registered proof photograph",
            "specimen_kind":"proof-register" if index==0 else "printed-receipt" if index<3 else "proof-stock",
            "specimen_part":"proof-field","mm_per_pixel":.1,
            "notes":"Procedural native source and proof numbers with separate original detector support.",
        },synthetic=True)
        frames.append(Frame(proof_photo(index),native,scene))
    return frames
