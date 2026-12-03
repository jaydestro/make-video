"""Rebuild from the repository root with the local Kokoro environment; see README."""
import hashlib
import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import onnxruntime as ort
from kokoro_onnx import Kokoro

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
URL = "https://www.seriouseats.com/new-york-style-pizza"
SCENES = [
    ("The fold test", "A slice with backbone", [
        "Pick up a New York slice by the rim and give it a little fold.",
        "The tip should lift with it, not drop the cheese on your shoes.",
        "But if the base snaps in half, you've gone too far in the other direction.",
        "What you're looking for is a crisp underside with some give above it."]),
    ("Inside the crust", "A closer look", [
        "Imagine looking at the cut edge instead of the top.",
        "At the bottom is a thin, browned layer. That's where the first crunch comes from.",
        "Just above it sits a softer layer of bread. That's the part you chew.",
        "You want both textures in the same bite."]),
    ("Build the dough", "Strength without stiffness", [
        "Bread flour gives the dough the structure it needs to carry the toppings.",
        "A little sugar helps the surface brown at home oven temperatures.",
        "Olive oil helps the inside stay tender while the outside takes on color.",
        "So a darker crust doesn't have to mean a drier slice."]),
    ("Leave some red", "The view from above", [
        "Now look down at the sauce. Don't bury it under a blanket of cheese.",
        "Grate a block of whole milk, low moisture mozzarella and scatter it lightly.",
        "When it melts, you should still see patches of tomato between the cheese."]),
    ("Two clocks", "Give the base time", [
        "What if the cheese goes brown before the bottom is ready?",
        "Try chilling the grated cheese in the freezer for fifteen minutes before topping the pie.",
        "You're giving the crust a head start, not trying to bake the whole pizza colder."]),
    ("Back to the fold", "The slice is the test", [
        "Now pick up that slice again. Look underneath for browning.",
        "Give the rim a gentle fold. Look for a steady tip, then take a bite.",
        "A little crunch followed by a little chew. That's the point of all this."]),
]
INK, PAPER, RED, GOLD, CHEESE, TOAST, GREEN = (
    "17372F", "FFF2D4", "BC4432", "EEB85F", "FFE2A3", "98522B", "427D6D")


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def call(*args, cwd=None):
    subprocess.run([str(x) for x in args], cwd=cwd, check=True)


def ff(*args, cwd=None):
    call("ffmpeg", "-nostdin", "-loglevel", "error", "-n", *args, cwd=cwd)


def stamp(seconds, srt=False):
    unit = 1000 if srt else 100
    sec, frac = divmod(round(seconds * unit), unit)
    if srt:
        return f"{sec//3600:02}:{sec//60%60:02}:{sec%60:02},{frac:03}"
    return f"{sec//3600}:{sec//60%60:02}:{sec%60:02}.{frac:02}"


def narrate(a, voice="af_heart"):
    bank = ROOT / ".local/kokoro/model-files-v1.1"
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    engine = Kokoro.from_session(ort.InferenceSession(str(bank/"kokoro-v1.0.onnx"), options,
                                providers=["CPUExecutionProvider"]), str(bank/"voices-v1.0.bin"))
    rate = 24000
    track = [np.zeros(rate//2)]
    offset = len(track[0])
    cues = []
    for i, (_, _, lines) in enumerate(SCENES):
        for line in lines:
            samples, hz = engine.create(line, voice=voice, speed=1.0, lang="en-us")
            assert hz == rate
            active = np.flatnonzero(abs(samples) > .005)
            samples = samples[max(0, active[0]-240):active[-1]+481]
            start = offset/rate
            track.append(samples)
            offset += len(samples)
            cues.append(dict(scene=i, text=line, start=start, end=offset/rate))
            gap = round(rate * (.55 if line == lines[-1] else .18))
            track.append(np.zeros(gap)); offset += gap
    seconds = math.ceil(cues[-1]["end"] + 3)
    track.append(np.zeros(seconds*rate-offset))
    audio = np.concatenate(track)
    with wave.open(str(a/"voice.wav"), "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", ""))
        stream.writeframes((audio * (28500/max(abs(audio))) ).astype("<i2").tobytes())
    save(a/"timings.json", cues)
    return cues, seconds


def color(hexcode):
    return "&H"+hexcode[4:6]+hexcode[2:4]+hexcode[:2]+"&"


def art(i):
    # Local drawing coordinates; layers enter independently, then settle.
    shapes = []
    def poly(pts, fill, dx=0, dy=0, delay=0):
        shapes.append((pts, fill, dx, dy, delay))
    def oval(x,y,rx,ry,fill,**kw):
        poly([(x+rx*math.cos(j*math.pi/16), y+ry*math.sin(j*math.pi/16)) for j in range(32)],fill,**kw)
    def slice_(x,y,k):
        def part(points,fill):
            poly([(x+k*u,y+k*v) for u,v in points],fill,-90,26)
        part([(-184,-91),(157,-80),(187,-58),(-33,139)],TOAST)
        part([(-180,-99),(164,-88),(180,-70),(-33,129)],GOLD)
        part([(-162,-81),(157,-70),(-30,109)],RED)
        part([(-137,-69),(-80,-70),(-60,-43),(-97,-19)],CHEESE)
        part([(-42,-63),(46,-62),(73,-47),(15,-12),(-24,-23)],CHEESE)
        part([(-64,-1),(-23,-19),(6,2),(-27,44),(-48,44)],CHEESE)
        part([(-41,64),(-12,46),(-30,86)],CHEESE)
    if i in (0,5):
        slice_(0,-8,1)
    elif i == 1:
        for j,(y,h,f) in enumerate([(62,18,TOAST),(5,57,GOLD),(-10,16,RED),(-22,12,CHEESE)]):
            poly([(-181,y),(147,y-20),(179,y-9),(179,y+h),(-181,y+h+7)],f,-35,16*j,j*.23)
        for x,y,r in [(-141,38,7),(-97,29,10),(-61,42,6),(-16,22,12),(37,27,6),(90,13,9),(133,20,7)]:
            oval(x,y,r,r*.48,TOAST,delay=1)
    elif i == 2:
        for x,r,f in [(-112,49,PAPER),(0,39,CHEESE),(118,36,GOLD)]:
            oval(x,15,r,r,f,dy=-65,delay=(x+112)/160)
        for x in [-129,-109,-89]:
            poly([(x,19),(x+3,14),(x+7,20)],TOAST,dy=-65)
        poly([(118,-45),(91,4),(146,4)],GOLD,dy=-65,delay=230/160)
    elif i == 3:
        oval(0,5,152,106,TOAST); oval(0,0,151,105,GOLD); oval(0,0,132,90,RED)
        for j,(x,y) in enumerate([(-70,-39),(-8,-49),(61,-39),(-95,3),(-38,6),(22,-3),
                                    (85,5),(-57,46),(1,49),(48,35)]):
            oval(x,y,20+(j%3)*3,9+(j%2)*4,CHEESE,dy=-75,delay=.16*j)
    else:
        oval(0,0,109,109,TOAST); oval(0,-3,103,103,PAPER)
        for j in range(12):
            ang=j*math.pi/6
            oval(83*math.sin(ang),-3-83*math.cos(ang),3,3,INK)
        poly([(-3,4),(-4,-68),(4,-68),(5,4)],INK)
        poly([(-3,-8),(69,-8),(69,1),(-3,1)],RED,dx=-26,delay=.4)
        oval(0,-3,9,9,RED)
    return shapes


def compose(path, vertical, cues, seconds, burn):
    W,H=(1080,1920) if vertical else (1920,1080)
    x,y,k=(540,955,2.25) if vertical else (1330,510,2.65)
    events=[]
    def event(start,end,layer,tags,text):
        events.append(f"Dialogue: {layer},{stamp(start)},{stamp(end)},Base,,0,0,0,,{{{tags}}}{text}")
    def label(start,end,xx,yy,size,text,fill=PAPER,anchor=7,bold=False):
        event(start,end,4,rf"\an{anchor}\pos({xx},{yy})\fs{size}\b{int(bold)}\1c{color(fill)}",text)
    for i,(title,tag,_) in enumerate(SCENES):
        t=0 if i==0 else next(c["start"] for c in cues if c["scene"]==i)-.25
        end=seconds if i==len(SCENES)-1 else next(c["start"] for c in cues if c["scene"]==i+1)-.25
        tx,ty=(76,300) if vertical else (88,340)
        label(t,end,tx,ty-74,33,tag.upper(),GOLD)
        label(t,end,tx,ty,77 if vertical else 78,title,bold=True)
        label(t,end,tx,82,32,"SLICE SHOP   /   KITCHEN NOTES",CHEESE)
        label(t,end,tx,1384 if vertical else 788,30,
              ["CRISP  +  FLEXIBLE","BROWN BASE  /  SOFT CENTER","FLOUR   /   SUGAR   /   OIL",
               "TOMATO  +  MOZZARELLA","15 MINUTES  /  FREEZER","NEW YORK-STYLE PIZZA"][i],GOLD)
        for pts,fill,dx,dy,delay in art(i):
            # Keep each path's origin stable in libass even when its geometry changes.
            left=min(u for u,v in pts); top=min(v for u,v in pts)
            xx=round(x+k*left); yy=round(y+k*top)
            draw="m "+" l ".join(f"{round(k*(u-left))} {round(k*(v-top))}" for u,v in pts)
            event(t+delay,end,2,rf"\an7\move({xx+dx},{yy+dy},{xx},{yy},0,780)\fad(150,0)\p1\1c{color(fill)}",draw)
    if burn:
        for c in cues:
            event(c["start"],c["end"],8,rf"\an2\pos({W//2},{int(H*.917)})\fs{48 if vertical else 46}\q0\bord3\3c{color(INK)}",c["text"])
    path.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,Segoe UI,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,70,70,60,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""+"\n".join(events)+"\n",encoding="utf-8")


def main():
    project=ROOT/".local/slice-shop"
    v=sys.argv[1] if len(sys.argv)>1 else "v1"
    assert v.startswith("v") and v[1:].isdigit()
    a,w,out=(project/d/v for d in ("assets","work","completed"))
    sample=HERE/v
    reuse = "--resume-audio" in sys.argv[2:]
    if sample.exists() or (out.exists() and any(out.iterdir())) or (not reuse and any(p.exists() for p in (a,w,out))):
        raise SystemExit("Choose a fresh version number.")
    for p in (a,w,out): p.mkdir(parents=True,exist_ok=reuse)
    (project/"drop-assets").mkdir(exist_ok=True)
    shutil.copy2(__file__,a/"render.py")
    shutil.copy2(HERE/"README.md",a/"source-notes.md")
    (a/"script.txt").write_text("\n".join(line for _,_,lines in SCENES for line in lines),encoding="utf-8")
    if reuse:
        cues=json.loads((a/"timings.json").read_text(encoding="utf-8"))
        assert [c["text"] for c in cues]==[line for _,_,lines in SCENES for line in lines]
        with wave.open(str(a/"voice.wav")) as audio:
            seconds=round(audio.getnframes()/audio.getframerate())
        assert seconds >= cues[-1]["end"]+3
    else:
        cues,seconds=narrate(a)
    srt="\n\n".join(f"{i}\n{stamp(c['start'],True)} --> {stamp(c['end'],True)}\n{c['text']}" for i,c in enumerate(cues,1))+"\n"
    dims={"landscape":"1920x1080","portrait":"1080x1920"}
    for shape in dims:
        for kind in ("burned","clean"):
            compose(a/f"{shape}-{kind}.ass", shape=="portrait", cues, seconds, kind=="burned")
    def encode(p,shape,kind,t):
        ff("-f","lavfi","-i",f"color=c=0x{INK}:s={dims[shape]}:r=24:d={t}","-i","voice.wav",
           "-vf",f"ass={shape}-{kind}.ass","-t",t,"-c:v","libx264","-preset","veryfast",
           "-crf","20","-threads","4","-c:a","aac","-ar","48000","-b:a","96k","-movflags","+faststart",p,cwd=a)
    def still(p,target):
        ff("-ss","1.75","-i",p,"-frames:v","1","-q:v","3",target)
    encode(w/"preview.mp4","landscape","burned",4)
    still(w/"preview.mp4",w/"preview.jpg")
    (w/"preview.srt").write_text(f"1\n{stamp(cues[0]['start'],True)} --> {stamp(min(4,cues[0]['end']),True)}\n{cues[0]['text']}\n",encoding="utf-8")
    plan=dict(source=URL,mode="YOLO",audience="home cooks",seconds=seconds,hold=3,
              voice="local Kokoro-82M af_heart, en-us, speed 1.0",cost=0,formats=dims,
              fps=24,variants=4,rights="Original illustrations and narration; no publisher media.",
              files={p.name:digest(p) for p in a.iterdir()})
    save(a/"plan.json",plan)
    assert all(digest(a/name)==h for name,h in plan["files"].items())
    links=[]; results={}
    for shape,res in dims.items():
        for kind in ("burned","clean"):
            d=out/shape/kind; d.mkdir(parents=True)
            video=d/"video.mp4"; encode(video,shape,kind,seconds)
            (d/"captions.srt").write_text(srt,encoding="utf-8"); still(video,d/"thumbnail.jpg")
            for f in (video,d/"thumbnail.jpg"): ff("-i",f,"-f","null","-")
            vs,au=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(video)]))["streams"]
            assert (f"{vs['width']}x{vs['height']}",vs["r_frame_rate"],int(vs["nb_frames"]),vs["codec_name"],au["codec_name"])==(res,"24/1",seconds*24,"h264","aac")
            results[f"{shape}/{kind}"]=digest(video)
            links.append(f"- {shape}, {kind}: "+", ".join(f"[{n}]({shape}/{kind}/{n})" for n in ("video.mp4","captions.srt","thumbnail.jpg")))
    save(w/"verification.json",results)
    handoff=f"""Edit this file, save it, then tell your agent: I updated the handoff.

# Changes for the next cut

Add your notes here, or edit the narration or scenes below.

# This cut

Slice Shop / {v}. A {seconds}-second English explainer for home cooks, including a three-second end hold. Local Heart narration at natural speed. No music, paid calls or CTA. Original diagrams are arranged separately for landscape and portrait. Both shapes have clean and burned-caption cuts.

# Narration and scenes

"""+ "\n\n".join(f"**{t}** ({next(c['start'] for c in cues if c['scene']==i):.1f}s): "+" ".join(lines) for i,(t,_,lines) in enumerate(SCENES))+"\n\n# Files\n\n"+"\n".join(links)+"\n"
    sample_handoff=handoff+"\n[Source notes and credits](../README.md) · [Animation and speech generator](../render.py)\n\nYour assets: none supplied. For revisions, place optional media in `.local/slice-shop/drop-assets` under the repository root.\n"
    handoff+=f"\n[Source notes](../../assets/{v}/source-notes.md) · [Voice and timings](../../assets/{v}/timings.json) · [Generation plan](../../assets/{v}/plan.json)\n\nYour assets: none supplied. Add optional media in [drop-assets](../../drop-assets/).\n"
    (out/"HANDOFF.md").write_text(handoff,encoding="utf-8")
    (a/"as-delivered").mkdir(); shutil.copy2(out/"HANDOFF.md",a/"as-delivered/HANDOFF.md")
    save(project/"brief.json",dict(mode="YOLO",source=URL,active=v,handoff=f"completed/{v}/HANDOFF.md",baseline=f"assets/{v}/as-delivered/HANDOFF.md",cta=None))
    shutil.copytree(out,sample)
    (sample/"HANDOFF.md").write_text(sample_handoff,encoding="utf-8")
    print(f"Delivered {seconds}s: {sample}",flush=True)


if __name__=="__main__":
    main()
