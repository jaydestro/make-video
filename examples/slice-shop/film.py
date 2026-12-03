"""Slice Shop's second treatment. Run from the checkout with the two interpreters in README."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCENES = [
    ("One hand", "A wedge lifts clear of a pie; threads stretch and break.", [
        "Here's a test you can eat. Pull one hot slice away from the rest of the pie.",
        "Watch the tip as the last thread of cheese lets go.",
        "A New York slice ought to travel from the counter to your mouth in one hand.",
        "The trick is getting the bottom crisp without turning the whole thing into a cracker."]),
    ("At the counter", "Overhead: dough stretches; a ladle spirals sauce across the disk.", [
        "Let's wind back to the counter. That thin center starts out as a ball of dough.",
        "Bread flour gives it enough strength to stretch. Leave a little more dough around the rim.",
        "A bit of sugar helps the surface brown in a home oven. Oil helps the bread stay tender.",
        "Now spread tomato sauce across the middle. Leave that rim bare."]),
    ("Cold cheese", "Match cut to grated cheese on metal; a freezer drawer closes and reopens.", [
        "The topping has its own timing problem. The cheese can brown before the base is done.",
        "Here's the small detour Kenji recommends: grate a block of whole milk, low moisture mozzarella.",
        "Put those shreds in the freezer for fifteen minutes before they go on the pie.",
        "Starting the cheese cold buys the dough a little more time."]),
    ("Inside the oven", "Cold shreds fall; cut to oven level as shreds melt, sauce shows and rim browns.", [
        "Scatter the cold cheese loosely. See those red patches? Leave them.",
        "In the heat, the shreds soften and join up. You still want tomato peeking through.",
        "While the top melts, the underside takes on color. The two clocks are catching up."]),
    ("The fold", "The last slice fills the frame; a crease lifts its sides and the tip steadies.", [
        "Back at the counter, take a look along the edge.",
        "Beneath the cheese there's soft bread, and beneath the bread, a thin browned base.",
        "Bring the two sides of the rim together just a little. Watch the tip steady itself.",
        "That's the fold: crisp underneath, chewy in the middle, and no second hand needed."]),
]
TREATMENTS = {
    "Follow one slice (selected)": "Open on the cheese pull, rewind to the dough, then return to the same wedge for the fold. One physical object connects the freezer trick to the payoff.",
    "Race two bakes": "Show chilled versus unchilled cheese. Strong for the freezer tip, but a simulated side-by-side could imply a measured outcome the article does not report.",
    "Journey through the crust": "Travel from browned base to soft crumb. A good macro insert but a weaker way to explain the timing of the cheese.",
}


def ease(v):
    p=max(0,min(1,v))
    return p*p*(3-2*p)


def speech(a):
    import render as base
    base.SCENES=SCENES
    base.narrate(a)


def run(v):
    import cv2, numpy as np
    import hashlib, wave
    from film_art import Kitchen
    if not v.startswith("v") or not v[1:].isdigit():
        raise ValueError("Use a version such as v3")
    p=ROOT/".local/slice-shop"
    a,w,out=(p/f/v for f in ("assets","work","completed"))
    sample=HERE/v
    if any(f.exists() for f in (a,w,out,sample)): raise FileExistsError("Use a fresh version.")
    for f in (a,w,out): f.mkdir(parents=True)
    if any((p/"drop-assets").iterdir()): raise RuntimeError("Review supplied media before rendering this fixed sample.")
    for name in ("film.py","film_art.py","render.py"): shutil.copy2(HERE/name,a/name)
    (a/"script.txt").write_text("\n".join(line for _,_,lines in SCENES for line in lines),encoding="utf-8")
    subprocess.run([str(ROOT/".local/kokoro/env/Scripts/python.exe"),str(HERE/"film.py"),"speech",str(a)],check=True)
    cues=json.loads((a/"timings.json").read_text(encoding="utf-8"))
    with wave.open(str(a/"voice.wav")) as audio: sec=round(audio.getnframes()/audio.getframerate())
    assert sec>=cues[-1]["end"]+3
    def ff(*args): subprocess.run(["ffmpeg","-v","error","-nostdin","-n",*map(str,args)],cwd=a,check=True)
    def save(f,data): f.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf-8")
    def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
    def stamp(t):
        ms=round(t*1000)
        return f"00:{ms//60000:02}:{ms//1000%60:02},{ms%1000:03}"
    def subs(end):
        return "\n\n".join(f"{j}\n{stamp(c['start'])} --> {stamp(min(end,c['end']))}\n{c['text']}" for j,c in enumerate(cues,1) if c['start']<end)+"\n"
    (a/"captions.srt").write_text(subs(sec),encoding="utf-8")
    url="https://www.seriouseats.com/new-york-style-pizza"
    save(a/"storyboard.json",dict(source=url,treatments=TREATMENTS,shots=SCENES,
         evidence=["A Perfect New York-Style Pizza Crust: folded slice, browned base, softer interior.",
         "Dough comparison: bread flour, sugar and oil.","Cheese section: full-fat grated dry mozzarella, freezer for 15 minutes, exposed tomato."]))
    files={f.name:sha(f) for f in a.iterdir()}
    save(a/"plan.json",dict(mode="YOLO",files=files,seconds=sec,hold=3,formats=["1920x1080","1080x1920"],
        fps=24,totalVariants=4,voice="Kokoro-82M af_heart en-us at 1.0",source=url,rights="Original procedural artwork and script; no article photos.",cost=0,cta=None))
    assert all(sha(a/f)==h for f,h in files.items())
    cv2.setNumThreads(2)
    checks={}
    links=[]
    for shape,(width,height) in {"landscape":(960,540),"portrait":(540,960)}.items():
        studio=Kitchen(width,height,cues,sec)
        plate=w/f"{shape}.mp4"
        def animate(path,duration):
            cmd=["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}","-r","24","-i","pipe:0","-an","-c:v","libx264","-preset","veryfast","-crf","15","-threads","3","-pix_fmt","yuv420p",str(path)]
            with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
                for n in range(duration*24): proc.stdin.write(np.ascontiguousarray(studio.frame(n/24)).tobytes())
                proc.stdin.close()
                if proc.wait(): raise RuntimeError("Animation encode failed")
        if shape=="landscape":
            animate(w/"preview-plate.mp4",6)
            ff("-i",w/"preview-plate.mp4","-i","voice.wav","-t",6,"-c:v","copy","-ar",48000,"-c:a","aac",w/"preview.mp4")
            ff("-ss",3,"-i",w/"preview.mp4","-frames:v",1,w/"preview.jpg")
            (w/"preview.srt").write_text(subs(6),encoding="utf-8")
        animate(plate,sec)
        for kind in ("clean","burned"):
            d=out/shape/kind; d.mkdir(parents=True)
            vf="scale=iw*2:ih*2:flags=lanczos"
            if kind=="burned":
                vf+=",subtitles=captions.srt:force_style='FontName=Segoe UI,FontSize=14,Outline=1,Shadow=0,MarginV=18,MarginL=20,MarginR=20,BorderStyle=3,BackColour=&H301B1824'"
            mp4=d/"video.mp4"
            ff("-i",plate,"-i","voice.wav","-vf",vf,"-c:v","libx264","-preset","veryfast","-threads",4,"-crf",20,"-ar",48000,"-c:a","aac","-b:a","96k","-movflags","+faststart",mp4)
            ff("-ss",4.2,"-i",mp4,"-frames:v",1,"-q:v",2,d/"thumbnail.jpg")
            shutil.copyfile(a/"captions.srt",d/"captions.srt")
            for f in (mp4,d/"thumbnail.jpg"): ff("-i",f,"-f","null","-")
            vs,au=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(mp4)]))["streams"]
            assert (vs["width"],vs["height"],vs["r_frame_rate"],int(vs["nb_frames"]),au["codec_name"])==(width*2,height*2,"24/1",sec*24,"aac")
            checks[f"{shape}/{kind}"]=sha(mp4)
            links.append(f"- {shape} {kind}: "+", ".join(f"[{n}]({shape}/{kind}/{n})" for n in ("video.mp4","captions.srt","thumbnail.jpg")))
        print(shape, "done",flush=True)
    save(w/"verification.json",checks)
    text="Edit this file, save it, then tell your agent: I updated the handoff.\n\n# Changes for the next cut\n\nAdd notes here.\n\n"
    text+=f"# This cut\n\nSlice Shop / {v}. A {sec}-second illustrated kitchen short for home cooks, including a three-second end hold. English local Heart narration, no music or CTA. Wide and tall compositions; both burned and clean captions. No user media supplied.\n\n# Narration and scenes\n\n"
    for i,(name,shot,lines) in enumerate(SCENES):
        t=next(c["start"] for c in cues if c["scene"]==i)
        text+=f"**{t:.1f}s: {name}.** {shot}\n\n"+" ".join(lines)+"\n\n"
    text+="# Files\n\n"+"\n".join(links)+"\n"
    private=text+f"\n[Drop assets](../../drop-assets/) · [Plan and hashes](../../assets/{v}/plan.json) · [Timings](../../assets/{v}/timings.json)\n"
    (out/"HANDOFF.md").write_text(private,encoding="utf-8")
    (a/"as-delivered").mkdir(); shutil.copy2(out/"HANDOFF.md",a/"as-delivered/HANDOFF.md")
    shutil.copytree(out,sample)
    (sample/"HANDOFF.md").write_text(text+"\n[Source notes](../README.md) · [Production script](../film.py) · [Artwork](../film_art.py)\n\nFor revisions drop optional files in `.local/slice-shop/drop-assets` under the repository root.\n",encoding="utf-8")
    save(p/"brief.json",dict(source=url,active=v,mode="YOLO",seconds=sec,variants=4,language="English",cta=None,
        handoff=f"completed/{v}/HANDOFF.md",baseline=f"assets/{v}/as-delivered/HANDOFF.md",treatment=list(TREATMENTS)[0]))
    print(sec,"seconds:",sample,flush=True)


if __name__=="__main__":
    if sys.argv[1]=="speech": speech(Path(sys.argv[2]))
    else: run(sys.argv[1])
