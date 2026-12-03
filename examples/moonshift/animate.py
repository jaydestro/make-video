"""Original Moonshift cel artwork. Draw at delivery resolution, using a 960-unit stage."""
import math as m
import random
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

A=Path(__file__).resolve().parent
PI=m.pi
INK='#211c40'; CREAM='#fff0c9'; GOLD='#ffb957'; PINK='#ff667c'; TEAL='#60ebd2'
def clamp(x): return max(0,min(1,x))
def ease(x): x=clamp(x); return x*x*(3-2*x)
def lerp(a,b,p): return a+(b-a)*p
def cos(x):return m.cos(x)
def sin(x):return m.sin(x)
def bez(points):
    p=[points[0]]; a=points[0]
    for i in range(1,len(points),3):
        b,c,d=points[i:i+3]
        for j in range(1,13):
            u=j/12;v=1-u
            p.append(tuple(v**3*a[k]+3*v*v*u*b[k]+3*v*u*u*c[k]+u**3*d[k] for k in (0,1)))
        a=d
    return p
class Pen:
    def __init__(self,img,x=0,y=0,s=1,angle=0):
        self.d=ImageDraw.Draw(img);self.x=x;self.y=y;self.s=s;self.c=cos(angle);self.q=sin(angle)
    def xy(self,p):
        x,y=p
        return (round((self.x+self.s*(x*self.c-y*self.q))*K),round((self.y+self.s*(x*self.q+y*self.c))*K))
    def poly(self,pts,col,stroke=None,width=3):
        pp=[self.xy(p) for p in pts];self.d.polygon(pp,fill=col)
        if stroke:self.d.line(pp+[pp[0]],fill=stroke,width=max(1,round(width*self.s*K)),joint='curve')
    def line(self,pts,col,width):
        self.d.line([self.xy(p) for p in pts],fill=col,width=max(1,round(width*self.s*K)),joint='curve')
    def oval(self,x,y,rx,ry,col,stroke=None,width=3):
        self.poly([(x+rx*cos(i*PI/24),y+ry*sin(i*PI/24)) for i in range(48)],col,stroke,width)
    def shape(self,pts,col,stroke=INK,w=3):self.poly(bez(pts),col,stroke,w)
    def arc(self,pts,col,w):self.line(bez(pts),col,w)
def sparkle(p,x,y,r,col):
    p.poly([(x,y-r),(x+r*.23,y-r*.21),(x+r,y),(x+r*.23,y+r*.21),(x,y+r),(x-r*.23,y+r*.21),(x-r,y),(x-r*.23,y-r*.21)],col)
@lru_cache(None)
def font(size,bold):
    for fam in (('segoeuib.ttf','DejaVuSans-Bold.ttf') if bold else ('segoeui.ttf','DejaVuSans.ttf')):
        try:return ImageFont.truetype(fam,round(size*K))
        except OSError:pass
    raise RuntimeError('Install Segoe UI or DejaVu Sans')
def label(img,x,y,text,size,color,bold=False):
    ImageDraw.Draw(img).text((int(x*K),int(y*K)),text,font=font(size,bold),fill=color,anchor='lm')
def dog(img,x,y,s,t):
    p=Pen(img,x,y,s,-.08+.085*sin(t*3))
    fl=sin(t*12); fw=cos(t*11)
    # Swept rear leg, backlit belly, then the foreground paws.
    p.shape([(-78,15),(-117,17),(-148,37+8*fl),(-130,42+8*fl),(-110,45),(-87,43),(-58,38)],'#cc663f')
    p.shape([(-84,-10),(-126,-43-9*fl),(-146,-26-8*fl),(-119,-4),(-104,10),(-99,15),(-82,13)],CREAM)
    p.shape([(-91,-19),(-56,-46),(2,-39),(30,-28),(66,-15),(67,32),(25,42),(-34,66),(-106,41),(-91,-19)],'#dc8245')
    p.shape([(-81,18),(-43,44),(3,39),(31,20),(26,60),(-70,62),(-81,18)],CREAM,None)
    p.shape([(-45,34),(-61,48),(-90,54+5*fw),(-87,64+5*fw),(-81,78+5*fw),(-25,58),(-12,39)],'#eaa25c')
    p.shape([(20,14),(56,7),(79,-2),(98,-7+4*fw),(118,-10),(117,7),(101,12),(69,26),(39,40),(20,38)],CREAM)
    p.shape([(10,-37),(-4,-70),(-17,-98),(-8,-114),(-3,-119),(19,-104),(38,-76)],'#de8444')
    p.poly([(-5,-103),(9,-92),(27,-69),(11,-68)],'#f9ad93')
    p.shape([(44,-66),(48,-88),(69,-116),(78,-109),(85,-104),(81,-78),(73,-56)],'#e99250')
    p.poly([(57,-72),(74,-99),(70,-68)],'#f9ad93')
    p.shape([(3,-56),(16,-88),(60,-86),(75,-62),(85,-49),(85,-40),(100,-36),(118,-28),(112,-9),(96,0),(65,24),(26,17),(10,-1),(-4,-13),(-9,-42),(3,-56)],'#efa353')
    p.shape([(44,-79),(62,-78),(56,-45),(69,-39),(80,-31),(106,-41),(109,-24),(113,-1),(70,13),(54,8),(30,2),(27,-22),(35,-41),(46,-58),(43,-66),(44,-79)],CREAM,None)
    p.oval(73,-49,5,7,INK);p.oval(74,-52,1.8,2,'white');p.oval(104,-35,10,6,INK)
    p.arc([(76,-14),(82,-8),(90,-9),(94,-16)],INK,2.4)
    # Aviator goggles resting across the brow.
    p.line([(0,-51),(32,-64),(68,-68)],INK,8)
    for xx,yy in ((28,-65),(55,-70)):
        p.oval(xx,yy,14,9,'#744a48',INK,2);p.oval(xx,yy,10,6,'#7bd9e4');p.line([(xx-6,yy+1),(xx,yy-3)],'white',1.8)
    p.shape([(14,-10),(-18,-29),(-52,-24+6*fl),(-75,-41+4*fl),(-68,-25),(-83,-23),(-88,-27),(-53,7+5*fl),(-23,-13),(16,6)],PINK)
    p.line([(5,-11),(17,0),(37,6)],'#bd385c',9)
def cat(img,x,y,s,t):
    beat=t*2*PI*2; lean=sin(beat/2); lift=sin(beat)
    p=Pen(img,x,y-5*abs(lift)*s,s,.08*lean)
    p.arc([(34,9),(83,27),(104,-9),(100,-44),(100,-63),(120,-66),(128,-53)],INK,14)
    p.arc([(101,-45),(99,-65),(118,-70),(128,-53)],CREAM,8)
    for side in (-1,1):
        k=max(0,side*lift); h=14*k; dx=side*(20+17*k)
        leg=[(side*18,37),(side*27,60-h),(dx+side*7,74-h)]
        p.line(leg,INK,16);p.oval(dx+side*12,75-h,16,7,CREAM,INK,2)
    p.oval(0,7,37,44,INK);p.oval(0,11,18,26,CREAM)
    for side in (-1,1):
        k=sin(beat+side*PI/2); xx=side*(65+8*k); yy=-10-24*k
        p.line([(side*24,-12),(side*43,-1-12*k),(xx,yy)],INK,13);p.oval(xx,yy,9,8,CREAM,INK,2)
    p.poly([(-46,-50),(-49,-99),(-17,-80),(12,-79),(45,-99),(42,-48)],INK)
    p.poly([(-43,-91),(-39,-69),(-25,-77)],'#e79db5');p.poly([(37,-89),(20,-76),(36,-69)],'#e79db5')
    p.oval(0,-52,47,37,INK);p.oval(-10,-39,14,10,CREAM);p.oval(12,-39,14,10,CREAM)
    for xx in (-20,20):
        p.oval(xx,-59,15,12,'#60385d',GOLD,3);p.line([(xx-8,-58),(xx-2,-63)],'#fcdfaf',2)
    p.line([(-5,-60),(5,-60)],GOLD,3);p.poly([(-5,-47),(5,-47),(0,-41)],PINK)
    for side in (-1,1):
        for j in (0,1):p.line([(side*22,-40+4*j),(side*(54+2*j),-44+12*j)],CREAM,2)
    p.poly([(-14,-18),(0,-13),(14,-19),(14,-6),(0,-11),(-14,-5)],TEAL)
def ship(img,x,y,s,t):
    p=Pen(img,x,y,s,-.14); burner=14*sin(t*42)
    p.shape([(-82,-9),(-145,-15),(-153,4),(-211+burner,7),(-157,21),(-120,11),(-79,13)],'#ff776a',None)
    p.shape([(-83,-5),(-110,-4),(-130,7),(-163+burner,8),(-140,13),(-110,10),(-81,9)],'#ffec9c',None)
    p.poly([(-62,-8),(-102,-57),(-85,-57),(-28,-20)],'#df567e',INK)
    p.shape([(-85,-13),(-57,-35),(48,-33),(106,-7),(130,3),(127,6),(108,11),(45,32),(-41,34),(-86,13)],'#f4daba')
    p.shape([(-64,14),(0,23),(59,12),(108,1),(83,22),(11,34),(-64,24)],'#e67d73',None)
    p.shape([(-5,-25),(1,-69),(48,-64),(64,-17),(41,-11),(15,-15),(-5,-25)],'#78d8e6')
    p.arc([(8,-31),(17,-49),(27,-52),(36,-48)],'#dcffee',3)
    p.poly([(-24,4),(-85,48),(-50,47),(28,13)],'#c45e85',INK)
    for xx in (-51,-37,-23):p.oval(xx,-11,2,2,INK)
def rgb(h):return tuple(bytes.fromhex(h.lstrip('#')))
def gradient(colors):
    strip=Image.new('RGB',(1,HH)); pix=strip.load()
    for y in range(HH):
        q=y/(HH-1)*(len(colors)-1);i=min(len(colors)-2,int(q))
        pix[0,y]=tuple(round(lerp(x,z,q-i)) for x,z in zip(rgb(colors[i]),rgb(colors[i+1])))
    return strip.resize((WW,HH))
def sky(t):
    img=SUN.copy();p=Pen(img); ground=H*.80
    mx=W*.77;my=H*.29;p.oval(mx,my,W*.074,W*.074,'#ffecb8')
    for j in range(3):
        period=125+j*17; offset=(t*(8+j*10))%period
        pts=[(-period, H)]+[(x,ground-(2-j)*H*.07+sin((x+offset)*.012+j)*H*.025) for x in range(-150,int(W+151),18)]+[(W+150,H)]
        p.poly(pts,['#ba7697','#905779','#4d3d69'][j])
    for i in range(15):
        x=(i*127-t*28)%(W+160)-70; y=H*.77+sin(i*7.2)*24
        p.poly([(x,y),(x+50,y),(x+50,H),(x,H)],'#514365')
        for j in range(2):p.line([(x+11+j*18,y+12),(x+11+j*18,y+20)],'#f6bd9a',3)
    # Near roof anchors the dance floor as camera tracks the flyer.
    rise=ease((t-3.6)/1.4); y=lerp(H*1.12,H*.775,rise)
    p.poly([(-5,y+13),(W*.84,y-10),(W+5,y+14),(W+5,H+4),(-5,H+4)],'#352d50')
    p.line([(0,y+13),(W*.84,y-10),(W,y+14)],'#f9b88c',5)
    if t<6:
        u=clamp(t/5.6); x=lerp(-W*.10,W*1.3,u); yy=H*(.48-.11*sin(u*PI*2)) 
        for j in range(3):
            bx=x-W*.12-j*8;by=yy+15+j*8
            p.arc([(bx-78,by+10),(bx-45,by-1),(bx-21,by+3),(bx,by)],['#ffdbb1','#ffc3a0','#fee6c2'][j],2)
        dog(img,x,yy,min(W/620,H/420),t)
    if t>3.7:
        cs=min(W/330,H/360)*lerp(.72,1,ease((t-4)/1.2)); cx=W*(.49+.043*sin((t-5)*PI)); cy=y-74*cs-5
        for i in range(5):
            phase=(t*1.0+i*.23)%1
            sparkle(p,cx+(i-2)*cs*43,cy-cs*(100+phase*37),max(0,4*sin(phase*PI)*rise),GOLD)
        cat(img,cx,cy,cs,t)
    if t<3.6:
        label(img,W*.06,H*.085,'MOONSHIFT',min(W*.071,52),CREAM,True)
        label(img,W*.064,H*.15,'A   R O O F T O P   R E V U E',min(W*.022,14),CREAM)
    return img
def space(t):
    img=NIGHT.copy();p=Pen(img)
    for i,(u,vv,r) in enumerate(STARS):
        xx=(W*u-t*(r+1)*1.5)%W; yy=vv*H
        if i%13==0:sparkle(p,xx,yy,r*2.7,'#ebd3d6')
        else:p.oval(xx,yy,r,r,'#bdb3da')
    px=W*.74;py=H*.32;rr=min(W,H)*.118
    p.oval(px,py,rr,rr,'#ef988d')
    for cut in (-.43,-.1,.38):
        cy=py+cut*rr;dx=rr*m.sqrt(1-cut**2)
        p.arc([(px-dx,cy),(px-dx*.4,cy+rr*.19),(px+dx*.5,cy+rr*.18),(px+dx,cy)],'#e7848a',rr*.085)
    p.arc([(px-rr*1.65,py+rr*.30),(px-rr*2.05,py+rr*.95),(px+rr*1.9,py-rr*.19),(px+rr*1.65,py-rr*.50)],'#ffd699',rr*.09)
    u=clamp((t-10.65)/3.85);x=lerp(-W*.06,W*1.54,u**1.8); y=H*(.68-.28*u)+sin(u*PI)*H*.055
    if 0<u<1:ship(img,x,y,min(W,H)/390*(.20+1.9*u*u),t)
    return img
def frame(t):
    if t<9.5: img=sky(t)
    elif t<11:
        img=sky(t); q=ease((t-9.5)/1.5); mx=W*.77; my=H*.29
        r=lerp(.074*W,m.hypot(W,H)*1.1,q); bb=[round((mx-r)*K),round((my-r)*K),round((mx+r)*K),round((my+r)*K)]
        mask=Image.new('L',(WW,HH));ImageDraw.Draw(mask).ellipse(bb,fill=255)
        img.paste(space(t),mask=mask);ImageDraw.Draw(img).ellipse(bb,outline='#fff3c9',width=round(4*K))
    else:img=space(t)
    if t>14.1:
        img=Image.blend(img,BLACK,ease((t-14.1)/1.55))
    return img
def render(orientation,target,limit=16):
    global W,H,WW,HH,K,SUN,NIGHT,BLACK,STARS
    WW,HH=(1920,1080) if orientation=='landscape' else (1080,1920)
    K=2; W=WW/K;H=HH/K; font.cache_clear()
    rng=random.Random(741);STARS=[(rng.random(),rng.random(),rng.uniform(.45,1.55)) for _ in range(95)]
    SUN=gradient(['#5f508d','#db8992','#ffce99']); NIGHT=gradient(['#0b1331','#29274f','#51365c']);BLACK=Image.new('RGB',(WW,HH))
    args=['ffmpeg','-hide_banner','-v','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s',f'{WW}x{HH}','-r','24','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','16','-threads','4','-pix_fmt','yuv420p',str(target)]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        for i in range(round(limit*24)):proc.stdin.write(frame(i/24).tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('encode failed')
if __name__=='__main__':render(sys.argv[1],sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else 16)
