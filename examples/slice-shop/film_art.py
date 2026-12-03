"""Original miniature kitchen: textured surfaces, projected food and articulated slice."""
import math
import cv2
import numpy as np


def s(x):
    p=max(0.,min(1.,x))
    return p*p*(3-2*p)


def tint(a,b,f):
    return np.array(a)+(np.array(b)-np.array(a))*np.clip(f,0,1)[...,None]


def rgb(a):
    return np.uint8(np.clip(a,0,255))


def field(rng,h,w,g):
    return cv2.resize(rng.random((g,g),dtype=np.float32),(w,h),interpolation=cv2.INTER_CUBIC)


def pizza():
    rng=np.random.default_rng(42)
    n=680
    yy,xx=np.mgrid[:n,:n].astype(np.float32)
    x=(xx-340)/315; y=(yy-340)/315
    r=np.hypot(x,y); ang=np.arctan2(y,x)
    r+=.009*np.sin(7*ang)+.006*np.cos(11*ang)
    low=field(rng,n,n,15); med=field(rng,n,n,48); fine=field(rng,n,n,196)
    grain=rng.normal(0,2,(n,n))
    oven=.45*low+.35*med+.2*fine
    dome=np.exp(-((r-.932)/.052)**2)
    crust=tint((165,86,37),(255,212,124),dome*.87+oven*.28)
    toast=np.clip((.7*med+.3*fine-.58)*4.5,0,1)*(.3+.7*dome)
    crust=tint(crust,(107,46,22),toast*.85)
    raw=tint((219,171,105),(255,234,184),.3+.38*low+.3*dome)
    sauce=tint((163,29,19),(245,83,34),.6*med+.4*low)
    melt=tint((230,148,48),(255,229,152),.38+.57*med)
    # Pools of cheese with islands of exposed tomato, oil highlights and toasted blisters.
    pool=np.clip((.70*low+.30*med-.36)*10,0,1)
    cheese=tint(sauce,melt,pool)
    blister=np.clip((.52*med+.30*low+.18*fine-.68)*8,0,1)*pool
    cheese=tint(cheese,(145,60,24),blister)
    edge=.855+.017*(med-.5)+.011*np.sin(18*ang)
    baked=tint(cheese,crust,np.clip((r-edge)*160,0,1))
    red=tint(sauce,raw,np.clip((r-edge)*160,0,1))
    light=(1-.085*y-.035*x)[...,None]
    imgs=[rgb(z*light+grain[...,None]) for z in [raw,red,baked]]
    for _ in range(320):
        i,j=rng.integers(10,n-10,2)
        if r[j,i]<.995:
            c=(137,57,23) if r[j,i]>.86 else (154,58,27)
            cv2.ellipse(imgs[2],(i,j),(int(rng.integers(1,5)),int(rng.integers(1,3))),float(rng.integers(180)),0,360,c,-1,cv2.LINE_AA)
    mask=rgb(np.clip((1-r)*200,0,1)*255)
    wedge=(y>=0)&(abs(x)<y*.59)
    def rgba(im,m=mask): return np.dstack((im,m))
    layers=[rgba(z) for z in imgs]
    body=rgba(imgs[2],mask*~wedge)
    sl=rgba(imgs[2],mask*wedge)[333:670,167:514].copy()
    return *layers,body,sl


class Kitchen:
    def __init__(self,w,h,cues,sec):
        self.w,self.h,self.sec=w,h,sec
        self.r=min(w*.40,h*.65)
        self.portrait=h>w
        self.cx=w*(.5 if self.portrait else .52)
        self.cy=h*(.51 if self.portrait else .52)
        self.cues=[[c for c in cues if c["scene"]==i] for i in range(5)]
        self.starts=[0]+[z[0]["start"]-.18 for z in self.cues[1:]]
        self.raw,self.red,self.baked,self.body,self.sl=pizza()
        self.saucefront=self.radial(self.raw.shape[0])
        self.table=self.surface(False); self.cold=self.surface(True)
        self.bits=np.random.default_rng(71).random((123,6))
        y,x=np.indices(self.sl.shape[:2]).astype(np.float32)
        self.sx=x;self.sy=y

    @staticmethod
    def radial(n):
        y,x=np.mgrid[:n,:n];return np.hypot(y-n/2,x-n/2)

    def surface(self,cold):
        w,h=self.w,self.h;rng=np.random.default_rng(91)
        yy,xx=np.mgrid[:h,:w].astype(np.float32)
        grain=rng.normal(0,2,(h,w))
        if cold:
            base=tint((34,62,69),(163,197,196),(.35+.4*yy/h+.15*np.sin(xx/89)))
            for y in range(0,h,41): base[y:y+2]*=.84
        else:
            grain+=3*np.sin(yy*.72+np.sin(xx/73))+5*np.sin(yy*.075+np.sin(xx/181))
            base=tint((121,61,37),(217,151,92),.45+.3*xx/w+.27*field(rng,h,w,8))
            for y in range(35,h,119):base[y:y+2]*=.63
            # A folded check cloth crosses the table at a diagonal, outside the working area.
            u=xx*.94+yy*.34;v=yy*.94-xx*.34
            linen=(v>h*.64)|(u<w*.12)
            stripe=((u//22)%2)*.34+((v//22)%2)*.34
            cloth=tint((245,218,170),(155,47,38),stripe)
            base=np.where(linen[...,None],cloth,base)
            for _ in range(1150):
                x=int(rng.uniform(0,w));y=int(rng.uniform(0,h))
                if not linen[y,x]: base[y:y+2,x:x+3]=[224,188,140]
        light=np.clip(1.09-.32*((xx/w-.3)**2+(yy/h-.32)**2),.73,1.09)
        return rgb(base*light[...,None]+grain[...,None])

    def ellipse(self,im,x,y,rx,ry,col):
        cv2.ellipse(im,(round(x),round(y)),(max(1,round(rx)),max(1,round(ry))),0,0,360,col,-1,cv2.LINE_AA)

    def place(self,im,tex,x,y,ww,hh):
        ww=max(2,int(ww));hh=max(2,int(hh)); left=round(x-ww/2);top=round(y-hh/2)
        x0=max(0,left);y0=max(0,top);x1=min(self.w,left+ww);y1=min(self.h,top+hh)
        if x1<=x0 or y1<=y0:return
        obj=cv2.resize(tex,(ww,hh),interpolation=cv2.INTER_LINEAR)[y0-top:y1-top,x0-left:x1-left]
        # Most food pixels are opaque; use the alpha channel as the cutout mask.
        cv2.copyTo(obj[:,:,:3],obj[:,:,3],im[y0:y1,x0:x1])

    def pan(self,im,x,y,r,flat):
        for dx,dy,m,c in [(4,12,1.09,(92,60,45)),(0,3,1.09,(82,88,84)),(0,0,1.085,(226,214,178)),(0,0,1.061,(128,139,128)),(0,0,1.015,(202,192,158))]:
            self.ellipse(im,x+dx,y+dy,r*m,r*flat*m,c)

    def dish(self,im,tex,x,y,r,flat):
        self.place(im,tex,x,y,r*2.159,r*2.159*flat)

    def strings(self,im,a,b,k):
        for j in range(6):
            u=j/5; xx=a[0]+(u-.5)*self.r*.38; bx=b[0]+(u-.5)*self.r*.3
            aa=a[1]+abs(u-.5)*13;bb=b[1]+abs(u-.5)*10
            pts=[(round(xx+(bx-xx)*z),round(aa+(bb-aa)*z+math.sin(z*math.pi)*k*(8+9*u))) for z in np.linspace(0,1,16)]
            cv2.polylines(im,[np.int32(pts)],False,(255,223,153),max(1,round(3-k)),cv2.LINE_AA)

    def wedge(self,im,x,y,r,flat,fold):
        h,w=self.sl.shape[:2]
        # Curve each side toward the center while raising the outer lips and the tip.
        u=(self.sx-w*.5)/(w*.5)
        mx=(self.sx-w*.5)/(1-.32*fold)+w*.5
        my=self.sy+fold*(30*abs(u)**1.4+19*(1-self.sy/h)**2-14)
        sl=cv2.remap(self.sl,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
        shade=np.clip(1+fold*(.19*u-.12*np.exp(-abs(u)*6)),.75,1.15)
        sl[:,:,:3]=rgb(sl[:,:,:3]*shade[:,:,None])
        ww=r*1.105;hh=r*1.07*flat
        edge=sl.copy(); edge[:,:,:3]=rgb(sl[:,:,:3]*.55)
        depth=max(4,r*.045)
        self.place(im,edge,x,y+depth,ww,hh)
        crumb=sl.copy();crumb[:,:,:3]=rgb(sl[:,:,:3]*.43+np.array([120,85,47]))
        self.place(im,crumb,x,y+depth*.68,ww,hh)
        self.place(im,sl,x,y,ww,hh)

    def foldshot(self,im,t,p,final):
        r=self.r*(1.15 if self.portrait else 1.06)
        flat=.68 if not final else .53
        lift=s((p-.025)/.42) if not final else s(p/.36)
        cam=s((p-.5)/.43)
        cx=self.cx-r*(.13 if self.portrait else .38)-cam*r*.11
        cy=self.cy-r*.31-cam*r*.13-lift*r*(.30 if final else .19)
        self.pan(im,cx,cy,r,flat);self.dish(im,self.body,cx,cy,r,flat)
        # The wedge starts in its actual cutout and comes toward the viewer on a steel server.
        sx=cx+r*lift*(.28 if self.portrait else .72)
        sy=cy+r*.50*flat+r*lift*.34
        big=r*(1+lift*(.75 if final else .45)+.18*cam)
        fold=s((p-.40)/.38) if final else .22*lift
        tip=(sx,sy-big*.49*flat)
        if lift>.03:
            ex=sx+big*.64;ey=sy+big*.51*flat
            cv2.line(im,(round(sx),round(sy)),(round(ex+big*.55),round(ey+big*.29)),(88,53,35),max(7,round(big*.065)),cv2.LINE_AA)
            cv2.fillConvexPoly(im,np.int32([(tip[0],tip[1]+10),(sx+big*.32,sy+big*.38*flat),(ex,ey),(sx,sy+big*.48*flat)]),(179,181,164),cv2.LINE_AA)
        if .025<lift<.97:self.strings(im,(cx,cy),tip,lift)
        self.wedge(im,sx,sy,big,flat,fold)
        if final and p>.42:
            # Finger pads move with the rim rather than sliding a folded icon into frame.
            for side in (-1,1):
                px=sx+side*big*(.40-.10*fold); py=sy+big*.36*flat
                q=s((p-.42)/.14)
                self.ellipse(im,px+side*(1-q)*big*.7,py+18,big*.085,big*.052,(179,109,75))
                self.ellipse(im,px+side*(1-q)*big*.7-2,py+14,big*.078,big*.040,(233,167,122))

    def prep(self,im,p):
        r=self.r*(.50+.50*s(p/.39));x=self.cx;y=self.cy
        flat=.83+.10*s(p/.30)
        self.dish(im,self.raw,x,y,r,flat)
        q=s((p-.68)/.31)
        if q>0:
            tex=self.red.copy()
            tex[:,:,3]=np.where(self.saucefront<265*q,tex[:,:,3],0)
            self.dish(im,tex,x,y,r,flat)
            ang=q*math.pi*5
            xx=x+r*.79*q*math.cos(ang); yy=y+r*.79*q*math.sin(ang)*flat
            cv2.line(im,(round(xx),round(yy)),(round(xx+r*.95),round(yy-r*.86)),(91,70,50),max(7,int(r*.046)),cv2.LINE_AA)
            self.ellipse(im,xx,yy,r*.132,r*.10,(195,187,154));self.ellipse(im,xx+1,yy+1,r*.103,r*.075,(146,56,33))
        else:
            for sign in (-1,1):
                push=math.sin(min(p/.54,1)*math.pi*3)**2
                px=x+sign*r*(.88+.20*(1-push)+s((p-.46)/.19))
                wrist_y=y+r*.18
                cv2.line(im,(round(px+sign*r*.18),round(wrist_y)),(round(px+sign*r*1.25),round(wrist_y+r*.36)),(202,132,90),max(5,int(r*.30)),cv2.LINE_AA)
                self.ellipse(im,px+sign*r*.18,y+r*.07,r*.23,r*.235,(223,153,108))
                for j in range(3):
                    self.ellipse(im,px+sign*j*4,y+(j-1)*r*.13,r*.18,r*.068,(221-j*6,151-j*5,105-j*4))

    def shreds(self,im,x,y,r,flat,t,fall):
        for j,(a,b,c,d,e,f) in enumerate(self.bits):
            if fall and t<a*.82: continue
            rr=math.sqrt(b)*r*.83; angle=c*math.tau
            xx=x+rr*math.cos(angle); yy=y+rr*math.sin(angle)*flat
            if fall: yy-=r*1.8*(1-s((t-a*.82)/.17))
            dx=(d-.5)*r*.135;dy=(e-.5)*r*.09
            p1=(round(xx-dx),round(yy-dy)); p2=(round(xx+dx),round(yy+dy))
            cv2.line(im,(p1[0]+1,p1[1]+2),(p2[0]+1,p2[1]+2),(167,126,69),max(2,round(r*.022)),cv2.LINE_AA)
            cv2.line(im,p1,p2,(255,round(220+23*f),round(148+42*f)),max(2,round(r*.019)),cv2.LINE_AA)

    def freezer(self,im,p):
        w,h=self.w,self.h;r=self.r;x=self.cx;y=self.cy
        # Sliding tray recedes into a cool, slatted cabinet.
        slide=s((p-.48)/.25)-s((p-.82)/.17)
        z=1-.32*slide; y-=h*.25*slide
        self.ellipse(im,x,y+5,r*z*1.05,r*z*.65,(48,72,76))
        self.ellipse(im,x,y,r*z*1.03,r*z*.62,(211,226,217))
        self.ellipse(im,x,y,r*z*.98,r*z*.57,(150,176,174))
        self.shreds(im,x,y,r*z*.84,.55,min(1,p/.42),True)
        if p<.48:
            gx=x+r*.32;gy=y-r*.39+math.sin(p*34)*r*.065
            cv2.fillConvexPoly(im,np.int32([(gx-r*.24,gy-r*.56),(gx+r*.15,gy-r*.54),(gx+r*.26,gy),(gx-r*.31,gy)]),(187,197,181),cv2.LINE_AA)
            for j in range(4):
                for k in range(5):
                    self.ellipse(im,gx+(j-1.6)*r*.085,gy-(k+.7)*r*.088,r*.024,r*.012,(75,88,82))
        frost=s((p-.62)/.12)*(1-s((p-.8)/.13))
        if frost:
            cover=im.copy();cv2.rectangle(cover,(0,0),(w,h),(104,146,153),-1)
            cv2.addWeighted(im,1-.70*frost,cover,.70*frost,0,im)
            size=min(w/550,h/500)
            cv2.putText(im,"15 MIN",(int(w*.34),int(h*.50)),cv2.FONT_HERSHEY_DUPLEX,size*1.6,(239,247,226),2,cv2.LINE_AA)

    def oven(self,im,p):
        x,y,r=self.cx,self.cy,self.r
        hot=s((p-.33)/.22)
        if hot:
            im[:]=cv2.convertScaleAbs(im,alpha=1-.86*hot,beta=5*hot)
            for j in range(9):
                yp=y+(j-4)*r*.17
                cv2.line(im,(0,round(yp)),(self.w,round(yp-r*.045)),(116,67,39),3,cv2.LINE_AA)
            for yy in (int(self.h*.18),int(self.h*.20)):
                cv2.line(im,(0,yy),(self.w,yy),(218,100,46),max(2,int(self.h*.006)),cv2.LINE_AA)
        flat=.87-.48*hot; y+=r*.14*hot
        self.pan(im,x,y,r,flat)
        melt=s((p-.49)/.43)
        tex=cv2.addWeighted(self.red,1-melt,self.baked,melt,0)
        self.dish(im,tex,x,y,r,flat)
        if melt<1:
            temp=im.copy();self.shreds(temp,x,y,r,flat,min(1,p/.31),True)
            cv2.addWeighted(temp,1-melt,im,melt,0,im)
        if melt>0:
            for j in range(4):
                pts=[]
                for k in range(20):
                    z=k/19; xx=x+(j-1.5)*r*.36+math.sin(z*5+p*16+j)*z*r*.05
                    pts.append((round(xx),round(y-r*(.13+z*.30))))
                v=im.copy();cv2.polylines(v,[np.int32(pts)],False,(251,216,157),2,cv2.LINE_AA)
                cv2.addWeighted(v,.16*melt,im,1-.16*melt,0,im)

    def frame(self,t):
        i=sum(t>=z for z in self.starts)-1
        stop=self.starts[i+1] if i<4 else self.cues[-1][-1]["end"]
        p=min(1,(t-self.starts[i])/(stop-self.starts[i]))
        im=(self.cold if i==2 else self.table).copy()
        if i in (0,4): self.foldshot(im,t,p,i==4)
        elif i==1:self.prep(im,p)
        elif i==2:self.freezer(im,p)
        else:self.oven(im,p)
        return im
