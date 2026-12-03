"""Original cue-driven pastry-bench diagrams. The caption band stays below the working surface."""
import math
import random
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


def ease(t):
    p=max(0,min(1,t));return p*p*(3-2*p)


@lru_cache(maxsize=32)
def face(n,bold=False):
    return ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf",n)


class Bench:
    def __init__(self,a,w,h,phrases,sec):
        self.w,self.h=w,h;self.x=w*.5;self.y=h*(.46 if h>w else .48)
        self.r=min(w*.38,h*.325);self.ps=phrases;self.sec=sec
        self.starts=[0]+[next(p["start"] for p in phrases if p["scene"]==i)-.14 for i in range(1,8)]
        self.pie=Image.open(a/"45332697.jpg").convert("RGB")
        clip=cv2.VideoCapture(str(a/"oven.webm"));self.rate=clip.get(cv2.CAP_PROP_FPS);self.oven=[]
        while True:
            ok,b=clip.read()
            if not ok:break
            self.oven.append(ImageOps.fit(Image.fromarray(cv2.cvtColor(b,cv2.COLOR_BGR2RGB)),(w,h),centering=(.5,.57)))
        clip.release();assert self.oven
        rng=np.random.default_rng(116); yy,xx=np.mgrid[:h,:w]
        grain=rng.normal(0,1.8,(h,w))+.9*np.sin(yy*.47)+.4*np.sin(xx*.6)
        base=np.stack([169+grain+xx/w*12,113+grain+xx/w*12,78+grain+xx/w*10],axis=2)
        self.bg=Image.fromarray(base.astype("uint8")); d=ImageDraw.Draw(self.bg)
        for i in range(1,4):d.line((0,i*h/4,w,i*h/4-2),fill=(145,94,67),width=2)
        self.rng=random.Random(44);self.particles=[(self.rng.random(),self.rng.random(),self.rng.random()) for _ in range(140)]
        # A lightly grained enamel work surface behind the model, with no text in the focal area.
        d.rounded_rectangle((w*.035,h*.14,w*.965,h*.77),radius=round(w*.035),fill="#294740",outline="#d4b28b",width=3)
        for i in range(1,19):
            x=w*.07+i*w*.045
            d.line((x,h*.72,x,h*.72+(5 if i%2 else 9)),fill="#88a59a",width=1)
        self.crumb=self.texture()

    def texture(self):
        n=440;y,x=np.mgrid[:n,:n]; rr=np.hypot((x-n/2)/(n*.48),(y-n/2)/(n*.48))
        rng=np.random.default_rng(64);v=cv2.resize(rng.random((14,14)),(n,n),interpolation=cv2.INTER_CUBIC)
        edge=np.exp(-((rr-.87)/.09)**2);shadow=rr**2
        col=np.stack([246+7*v-21*shadow+10*edge,212+13*v-26*shadow+12*edge,155+19*v-34*shadow+16*edge],axis=2)
        alpha=np.uint8(np.clip((1-rr)*200,0,1)*255)
        return Image.fromarray(np.dstack((np.uint8(np.clip(col,0,255)),alpha)))

    def phase(self,t,needle,span):
        p=next(p for p in self.ps if p["text"]==needle);return ease((t-p["start"])/span)

    def frame(self,t):
        w,h,r=self.w,self.h,self.r;x,y=self.x,self.y
        i=sum(t>=z for z in self.starts)-1;u=t-self.starts[i]
        if i in (0,7):
            im=ImageOps.fit(self.pie,(w,h),centering=(.56,.54))
        elif i==6:
            im=self.oven[min(len(self.oven)-1,int(u*self.rate))].copy()
        else:im=self.bg.copy()
        d=ImageDraw.Draw(im)
        def oval(cx,cy,rx,ry,c,outline=None,weight=1):
            d.ellipse((cx-rx,cy-ry,cx+rx,cy+ry),fill=c,outline=outline,width=weight)
        def dough(cx,cy,rx,ry):
            oval(cx+3,cy+5,rx,ry,"#213a33")
            ww=max(2,round(rx*2.08));hh=max(2,round(ry*2.08))
            tx=self.crumb.resize((ww,hh),Image.Resampling.BILINEAR);im.paste(tx,(round(cx-ww/2),round(cy-hh/2)),tx)
        def label(cx,cy,txt,size=21):
            d.text((cx,cy),txt,anchor="mm",font=face(size,True),fill="#fff2d6",stroke_width=1,stroke_fill="#33433d")
        if i in (1,2):
            for mult,col in [(1.025,"#102d2c"),(1,"#d4d8c8"),(.975,"#80978e"),(.93,"#d8dcc7"),(.89,"#637b72")]:
                oval(x,y,r*mult,r*.76*mult,col)
            mix=self.phase(t,"Pulse those dry ingredients",2.5)
            wet=self.phase(t,"of lukewarm water",2.1)
            ball=self.phase(t,"Once the dough gathers",2.3)
            for j,(aa,bb,cc) in enumerate(self.particles):
                angle=aa*math.tau+mix*2.8+wet*3.1+ball*3
                dist=(.12+.66*bb**.5)*r*(1-.55*ball)
                xx=x+math.cos(angle)*dist; yy=y+math.sin(angle)*dist*.69
                if aa>min(1,.08+u*.25) and i==1:continue
                oval(xx,yy,r*(.022+cc*.045),r*(.014+cc*.032),"#eed7ad" if j%4 else "#fff2cc")
            if wet:
                dough(x,y,r*(.26+.38*ball),r*(.18+.31*ball))
            if i==1 and 0<wet<1:
                d.line((x+r*.7,y-r*.80,x+r*.15,y-r*.05),fill="#abd8db",width=7)
            if i==2:
                spin=self.phase(t,"fifteen seconds",2.3)
                d.arc((x-r*.83,y-r*.61,x+r*.83,y+r*.61),190,191+int(310*spin),fill="#f8b86b",width=4)
        elif i==3:
            split=self.phase(t,"into three.",1.4);rise=self.phase(t,"at room temperature",2.4)
            for n in (-1,0,1):
                cx=x+n*r*.71*split;size=r*(.59-.31*split)*(1+.25*rise)
                if split>.85:
                    d.rounded_rectangle((cx-r*.34,y-r*.29,cx+r*.34,y+r*.33),radius=13,outline="#8fb5a7",width=3)
                dough(cx,y,size,size*.71)
            if self.phase(t,"one to five days.",.5) and not rise:label(x,y+r*.54,"1–5 days  ·  refrigerated")
            if rise:label(x,y+r*.60,"Warm until doubled")
        elif i==4:
            stretch=self.phase(t,"Press one dough ball",1.3)
            if stretch==0:
                ww=r*1.17;hh=r*.72
                d.rounded_rectangle((x-ww,y-hh,x+ww,y+hh),radius=12,fill="#283332",outline="#c4bcb0",width=5)
                for j in (-1,0,1):d.line((x-ww*.9,y+j*hh*.48,x+ww*.9,y+j*hh*.48),fill="#7d9188",width=3)
                d.line((x-ww*.77,y-3,x+ww*.77,y-3),fill="#cd9b72",width=11)
                glow=self.phase(t,"a full hour",2.5)
                d.line((x-ww*.77,y-3,x-ww*.77+ww*1.54*glow,y-3),fill="#ffb05e",width=8)
                label(x,y-hh*.48,"500°F  /  260°C")
            else:
                wide=self.phase(t,"over your knuckles",2.3);rx=r*(.54+.34*wide)
                dough(x,y,rx,rx*.74)
                d.ellipse((x-r*.88,y-r*.65,x+r*.88,y+r*.65),outline="#d1ac7d",width=2)
                label(x,y+r*.86,"12–14 in" if wide>.4 else "8 in")
        elif i==5:
            dough(x,y,r*.92,r*.67)
            sauce=self.phase(t,"two thirds of a cup",2.0)
            if sauce:
                oval(x,y,r*.79*sauce,r*.55*sauce,"#ba452b")
                pts=[(x+r*.74*k/119*math.cos(k*.15),y+r*.50*k/119*math.sin(k*.15)) for k in range(1,max(3,int(sauce*120)))]
                d.line(pts,fill="#eb7742",width=4)
            scatter=self.phase(t,"then scatter a third",1.8)
            for aa,bb,cc in self.particles[:90]:
                if scatter<aa*.76 or scatter==0:continue
                q=ease((scatter-aa*.76)/.24);ang=bb*math.tau
                xx=x+r*.75*cc**.5*math.cos(ang); yy=y+r*.49*cc**.5*math.sin(ang)-(1-q)*r*.95
                d.line((xx,yy,xx+(bb-.5)*r*.18,yy+r*.038),fill="#ffdfa1",width=4)
            if self.phase(t,"fifteen minutes,",.3) and not scatter:label(x,y,"15 min  ·  freeze grated cheese")
        # Production labels live above the working area; captions get the lower band.
        title=["New York-style pizza","Mix the dough","Bring it together","Portion and proof","Heat and stretch","Top the pie","Bake on the stone","Three pies, one batch"][i]
        font=face(22 if w>h else 20,True);left=int(w*.05);top=int(h*.054)
        box=d.textbbox((left,top),title,font=font);d.rounded_rectangle((left-9,top-5,box[2]+10,box[3]+7),6,fill="#263b32")
        d.text((left,top),title,font=font,fill="#fff2d6")
        return im
