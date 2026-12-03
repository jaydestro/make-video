"""Reproduce the v3 recipe edit from archived, credited media; see README."""
import hashlib
import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
URL = "https://www.seriouseats.com/new-york-style-pizza"
# Photograph IDs are Commons page IDs. Stage notes cite what each shot illustrates,
# not the photographer's ingredients or process.
SHOTS = [
    ("Make New York-style pizza", "45332697.jpg", "Three pies, one batch", .52, .48, [
        "Here's how to make three New York-style cheese pizzas in a home oven. Start the dough at least a day ahead."]),
    ("Mix", "57946556.jpg", "638 g bread flour   /   415 g water", .48, .52, [
        "For the dough, weigh out six hundred thirty-eight grams of bread flour, fifteen grams of sugar, and ten grams each of kosher salt and instant yeast.",
        "Pulse those dry ingredients together in a food processor. Add four hundred fifteen grams of lukewarm water and three tablespoons of olive oil."]),
    ("Knead", "8234430.jpg", "A smooth, elastic dough", .60, .63, [
        "Once the dough gathers into a ball, give it another fifteen seconds in the machine. Turn it onto a lightly floured counter and knead it briefly until smooth."]),
    ("Cold rise", "24905519.jpg", "3 equal portions   /   1–5 days cold", .48, .60, [
        "Divide the dough into three. Cover each portion separately and refrigerate for one to five days.",
        "At least two hours before baking, round each piece into a ball. Flour it, cover it, and let it rise at room temperature until roughly doubled."]),
    ("Heat and stretch", "8234430.jpg", "500°F / 260°C   ·   stone on middle rack", .60, .65, [
        "Meanwhile, give a pizza stone a full hour to heat on the middle rack at five hundred degrees Fahrenheit.",
        "Press one dough ball into an eight-inch disk. Leave the rim thicker. Stretch the middle over your knuckles until the pizza measures twelve to fourteen inches, then set it on a peel."]),
    ("Sauce and cheese", "116757546.jpg", "⅔ cup sauce per pie", .49, .56, [
        "Spread about two thirds of a cup of pizza sauce over the dough, leaving a narrow bare rim.",
        "For the batch, grate one pound of full-fat, low-moisture mozzarella. Freeze the shreds for at least fifteen minutes, then scatter a third on each pie. The head start helps the crust brown before the cheese overcooks."]),
    ("Bake", "oven.webm", "12–15 minutes   /   check the rim", .55, .52, [
        "Slide the topped pizza onto the hot stone. Bake for twelve to fifteen minutes. Look for a puffed, golden rim and melted cheese with a few brown spots."]),
    ("Serve", "45332697.jpg", "Slice hot   ·   repeat with the remaining dough", .65, .60, [
        "Move it to a board, cut it while it's hot, and bake the other two the same way."]),
]
SOURCE = "Recipe card: Ingredients and Directions 1–5; cheese discussion explains the freezer step."
VOICE = "am_michael"
READ = ("US English, one cook talking another through dinner. Conversational, steady, not promotional. "
        "Group each quantity with its unit; distinguish the cold rise from the warm rise. "
        "Stress 'at least' lightly. Say mozzarella naturally in context; land the oven cues on a falling pitch.")


def save(p, data):
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def speech(a):
    import render as r
    r.SCENES=[(t, "", lines) for t,_,_,_,_,lines in SHOTS]
    r.narrate(a, VOICE)


def build(v):
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    import re
    if not re.fullmatch(r"v[1-9]\d*",v): raise ValueError("Choose a version like v4")
    p=ROOT/".local/slice-shop"
    a,w,d=(p/section/v for section in ("assets","work","completed"))
    sample=HERE/v
    if sample.exists() or d.exists() or (a/"voice.wav").exists(): raise FileExistsError("Use a fresh version")
    for folder in (a,w,d): folder.mkdir(parents=True,exist_ok=True)
    if any((p/"drop-assets").glob("*")): raise RuntimeError("Review supplied media before rendering this fixed recipe edit")
    media=HERE/"recipe-media"
    def ff(*args): subprocess.run(["ffmpeg","-v","error","-nostdin","-n",*map(str,args)],cwd=a,check=True)
    shutil.copy2(__file__,a/"recipe.py"); shutil.copy2(HERE/"render.py",a/"render.py")
    shutil.copytree(media,a/"licensed-media")
    source=a/"licensed-media"
    (a/"script.txt").write_text("\n".join(l for *_,ls in SHOTS for l in ls),encoding="utf-8")
    subpy=ROOT/".local/kokoro/env/Scripts/python.exe"
    subprocess.run([str(subpy),str(HERE/"recipe.py"),"speech",str(a)],check=True)
    cues=json.loads((a/"timings.json").read_text(encoding="utf-8"))
    with wave.open(str(a/"voice.wav")) as audio: seconds=audio.getnframes()/audio.getframerate()
    assert seconds>=cues[-1]["end"]+3
    def stamp(t):
        ms=round(t*1000);return f"00:{ms//60000:02}:{ms//1000%60:02},{ms%1000:03}"
    def srt(end):return "\n\n".join(f"{i}\n{stamp(c['start'])} --> {stamp(min(end,c['end']))}\n{c['text']}" for i,c in enumerate(cues,1) if c['start']<end)+"\n"
    (a/"captions.srt").write_text(srt(seconds),encoding="utf-8")
    frames=round(seconds*24)
    starts=[0]+[round((next(c["start"] for c in cues if c["scene"]==j)-.16)*24) for j in range(1,len(SHOTS))]+[frames]
    plan=dict(source=URL,promise="Make three New York-style pizzas at home.",source_evidence=SOURCE,
        treatments=["Selected: practical kitchen walkthrough with real photographic examples and an oven insert.",
                    "Ingredient science comparisons omitted: useful support, not the recipe itself."],
        shots=[dict(stage=s[0],source=s[1],cue=s[2],frame=starts[i]) for i,s in enumerate(SHOTS)],
        mode="YOLO",language="English",seconds=seconds,hold=3,voice=VOICE,direction=READ,
        music="None: leave the measurements and timing instructions clear.",cost=0,cta=None,
        rights="See licensed-media/CREDITS.md. Source footage audio omitted.",
        variants=4,files={str(f.relative_to(a)):sha(f) for f in [a/"voice.wav",a/"timings.json",a/"captions.srt",a/"script.txt",a/"recipe.py",a/"render.py",*source.iterdir()]})
    save(a/"plan.json",plan)
    assert all(sha(a/f)==h for f,h in plan["files"].items())
    clips={};links=[]
    for shape,(width,height) in {"landscape":(960,540),"portrait":(540,960)}.items():
        plate=w/f"{shape}.mp4"
        cmd=["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","bgr24","-s",f"{width}x{height}","-r","24","-i","pipe:0","-c:v","libx264","-threads","3","-preset","veryfast","-crf","16",str(plate)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for idx,(title,file,note,cx,cy,_) in enumerate(SHOTS):
                video=file.endswith(".webm")
                if video:
                    cap=cv2.VideoCapture(str(source/file));raw=[]
                    while True:
                        ok,img=cap.read()
                        if not ok:break
                        raw.append(img)
                    cap.release();assert raw
                else:raw=[cv2.imread(str(source/file))]; assert raw[0] is not None
                n=starts[idx+1]-starts[idx]
                # Full-bleed photograph with a small kitchen measurement, not a simulated demonstration.
                font=ImageFont.truetype("segoeui.ttf",19 if shape=="landscape" else 17)
                ink=Image.new("RGBA",(width,70));draw=ImageDraw.Draw(ink)
                box=draw.textbbox((0,0),note,font=font);x=round(width*.05)
                draw.rounded_rectangle((x,16,x+box[2]+26,56),radius=6,fill=(32,26,22,224))
                draw.text((x+13,22),note,font=font,fill=(255,241,207))
                overlay=np.asarray(ink); alpha=overlay[:,:,3:4]/255.; bgr=overlay[:,:,:3][:,:,::-1]
                for j in range(n):
                    progress=j/max(1,n-1)
                    # The oven insert plays once at natural speed. Its last image holds for the doneness cue.
                    k=min(len(raw)-1,int(j*source_fps/24)) if video else 0
                    img=raw[k];h0,w0=img.shape[:2]
                    zoom=1 if video else 1+.08*min(1,progress*1.35)
                    ratio=max(width/w0,height/h0)*zoom
                    cw=min(w0,round(width/ratio));ch=min(h0,round(height/ratio))
                    x0=max(0,min(w0-cw,round(cx*w0-cw/2)));y0=max(0,min(h0-ch,round(cy*h0-ch/2)))
                    frame=cv2.resize(img[y0:y0+ch,x0:x0+cw],(width,height),interpolation=cv2.INTER_LINEAR)
                    if progress<.88:
                        frame[:70]=(frame[:70]*(1-alpha)+bgr*alpha).astype(np.uint8)
                    proc.stdin.write(frame.tobytes())
            proc.stdin.close()
            if proc.wait():raise RuntimeError("Plate encode failed")
        if shape=="landscape":
            ff("-i",plate,"-i","voice.wav","-t",6,"-c:v","copy","-ar",48000,"-c:a","aac",w/"preview.mp4")
            ff("-ss",2,"-i",w/"preview.mp4","-frames:v",1,w/"preview.jpg");(w/"preview.srt").write_text(srt(6),encoding="utf-8")
        for kind in ("burned","clean"):
            out=d/shape/kind;out.mkdir(parents=True);f=out/"video.mp4"
            vf="scale=iw*2:ih*2:flags=lanczos"
            if kind=="burned":vf+=",subtitles=captions.srt:force_style='FontName=Segoe UI,FontSize=14,Outline=1,Shadow=0,BorderStyle=3,MarginV=18,MarginL=15,MarginR=15'"
            ff("-i",plate,"-i","voice.wav","-vf",vf,"-pix_fmt","yuv420p","-c:v","libx264","-crf",20,"-preset","veryfast","-threads",4,"-ar",48000,"-c:a","aac","-b:a","96k","-metadata","comment="+(source/"CREDITS.md").read_text(encoding="utf-8"),"-movflags","+faststart",f)
            shutil.copy2(a/"captions.srt",out/"captions.srt");ff("-ss",2,"-i",f,"-frames:v",1,"-q:v",2,out/"thumbnail.jpg")
            ff("-i",f,"-f","null","-");ff("-i",out/"thumbnail.jpg","-f","null","-")
            streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(f)]))["streams"];vs,au=streams
            assert (vs["width"],vs["height"],vs["r_frame_rate"],int(vs["nb_frames"]),vs["codec_name"],au["codec_name"])==(width*2,height*2,"24/1",frames,"h264","aac")
            clips[f"{shape}/{kind}"]=sha(f)
            links.append(f"- {shape} {kind}: "+", ".join(f"[{n}]({shape}/{kind}/{n})" for n in ("video.mp4","captions.srt","thumbnail.jpg")))
        print(shape,"encoded",flush=True)
    handoff="Edit this file, save it, then tell your agent: I updated the handoff.\n\n# Changes for the next cut\n\nAdd notes here.\n\n"
    handoff+=f"# This cut\n\nSlice Shop {v}: make three New York-style pizzas at home. {seconds:.0f} seconds including final hold, English Michael narration, no music or CTA. No supplied assets. Wide and tall cuts, each clean and captioned. Review pronunciation by ear before publication.\n\n# Recipe and narration\n\n"
    for i,(name,_,note,_,_,lines) in enumerate(SHOTS):handoff+=f"**{starts[i]/24:.1f}s — {name}.** {note}.\n\n"+" ".join(lines)+"\n\n"
    handoff+="# Files\n\n"+"\n".join(links)+"\n"
    (d/"HANDOFF.md").write_text(handoff+f"\n[Credits](../../assets/{v}/licensed-media/CREDITS.md) · [Plan](../../assets/{v}/plan.json) · [Drop assets](../../drop-assets/)\n",encoding="utf-8")
    (a/"as-delivered").mkdir();shutil.copy2(d/"HANDOFF.md",a/"as-delivered/HANDOFF.md")
    shutil.copytree(d,sample);(sample/"HANDOFF.md").write_text(handoff+"\n[Credits](../recipe-media/CREDITS.md) · [Generator](../recipe.py). Optional user media: `.local/slice-shop/drop-assets` under the repository root.\n",encoding="utf-8")
    save(w/"verification.json",dict(status="Needs listening review",streams=clips,source=SOURCE))
    save(p/"brief.json",dict(mode="YOLO",source=URL,active=v,promise=plan["promise"],handoff=f"completed/{v}/HANDOFF.md",baseline=f"assets/{v}/as-delivered/HANDOFF.md",language="English",seconds=seconds,voice=VOICE,music=None,cta=None))
    print(f"{seconds:.0f} seconds; {sample}",flush=True)


if __name__=="__main__":
    if sys.argv[1]=="speech":speech(Path(sys.argv[2]))
    else:
        import cv2
        probe=cv2.VideoCapture(str(HERE/"recipe-media/oven.webm"));source_fps=probe.get(cv2.CAP_PROP_FPS);probe.release()
        build(sys.argv[1])
