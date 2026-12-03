"""V4: a cue-driven recipe edit with word-timed captions. See README for rebuild."""
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

from recipe import HERE, ROOT, SHOTS, SOURCE, URL, VOICE, READ, save, sha

# Bars mark breath-sized displays, not splices in the performance.
PHRASES = [
    "Here's how to make|three New York-style|cheese pizzas|in a home oven.|Start the dough|at least|a day ahead.",
    "For the dough,|weigh out|six hundred thirty-eight grams|of bread flour,|fifteen grams of sugar,|and ten grams each|of kosher salt|and instant yeast.",
    "Pulse those dry ingredients|together in a|food processor.|Add four hundred fifteen grams|of lukewarm water|and three tablespoons|of olive oil.",
    "Once the dough gathers|into a ball,|give it another|fifteen seconds|in the machine.|Turn it onto|a lightly floured counter|and knead it briefly|until smooth.",
    "Divide the dough|into three.|Cover each portion separately|and refrigerate for|one to five days.",
    "At least two hours|before baking,|round each piece|into a ball.|Flour it, cover it,|and let it rise|at room temperature|until roughly doubled.",
    "Meanwhile, give a pizza stone|a full hour|to heat on|the middle rack|at five hundred|degrees Fahrenheit.",
    "Press one dough ball|into an eight-inch disk.|Leave the rim thicker.|Stretch the middle|over your knuckles|until the pizza measures|twelve to fourteen inches,|then set it|on a peel.",
    "Spread about|two thirds of a cup|of pizza sauce|over the dough,|leaving a narrow|bare rim.",
    "For the batch,|grate one pound|of full-fat, low-moisture mozzarella.|Freeze the shreds|for at least|fifteen minutes,|then scatter a third|on each pie.|The head start|helps the crust brown|before the cheese overcooks.",
    "Slide the topped pizza|onto the hot stone.|Bake for|twelve to fifteen minutes.|Look for a puffed,|golden rim|and melted cheese|with a few brown spots.",
    "Move it to a board,|cut it while it's hot,|and bake the other two|the same way.",
]


def voice(a):
    import numpy as np
    import onnxruntime as ort
    from kokoro_onnx import Kokoro
    bank=ROOT/".local/kokoro/model-files-v1.1"
    op=ort.SessionOptions(); op.intra_op_num_threads=4
    engine=Kokoro.from_session(ort.InferenceSession(str(bank/"kokoro-v1.0.onnx"),op,providers=["CPUExecutionProvider"]),str(bank/"voices-v1.0.bin"))
    rate=24000; parts=[np.zeros(rate//2)]; offset=len(parts[0]); words=[]; phrases=[]
    lines=[(i,line) for i,shot in enumerate(SHOTS) for line in shot[-1]]
    for (scene,line),marked in zip(lines,PHRASES,strict=True):
        assert marked.replace("|"," ")==line
        # Preserve sentence prosody while retaining an explicit phoneme-to-written-word map.
        phones=[engine.tokenizer.phonemize(w,"en-us") for w in line.split()]
        phone_line=" ".join(phones)
        audio,hz,events=engine.create_timed(phone_line,VOICE,is_phonemes=True,lang="en-us")
        assert hz==rate and events
        event_text="".join(e.phoneme for e in events)
        # Punctuation can be represented as its own boundary or removed at a batch join.
        significant=lambda c: c not in " .,;:!?-"
        spans=[e for e in events if significant(e.phoneme)]
        assert "".join(e.phoneme for e in spans)=="".join(c for c in phone_line if significant(c)),(line,event_text)
        word_batch=[]; k=0
        for w,phonetic in zip(line.split(),phones,strict=True):
            n=sum(significant(c) for c in phonetic)
            assert n>0
            word_batch.append(dict(text=w,start=offset/rate+spans[k].start,end=offset/rate+spans[k+n-1].end,scene=scene))
            k+=n
        inds=0
        for phrase in marked.split("|"):
            n=len(phrase.split()); group=word_batch[inds:inds+n];inds+=n
            phrases.append(dict(text=phrase,start=group[0]["start"],end=group[-1]["end"],scene=scene,words=group))
        words.extend(word_batch);parts.append(audio)
        gap=int(rate*.12);parts.append(np.zeros(gap));offset+=len(audio)+gap
    sec=math.ceil(max(offset/rate,words[-1]["end"])+3)
    parts.append(np.zeros(sec*rate-offset)); signal=np.concatenate(parts)
    with wave.open(str(a/"voice.wav"),"wb") as out:
        out.setparams((1,2,rate,0,"NONE",""));out.writeframes((signal*28500/max(abs(signal))).astype("<i2").tobytes())
    save(a/"words.json",words);save(a/"phrases.json",phrases)


def clock(t,srt=False):
    unit=1000 if srt else 100
    sec,frac=divmod(round(t*unit),unit)
    if srt:return f"00:{sec//60:02}:{sec%60:02},{frac:03}"
    return f"0:{sec//60:02}:{sec%60:02}.{frac:02}"


def caption_file(path,width,height,phrases):
    header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Short,Segoe UI,54,&H00FFFFFF,&H00FFFFFF,&H00221B19,&H70221B19,-1,0,0,0,100,100,0,0,1,3,1,2,60,60,{int(height*.08)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev=[]
    for p in phrases:
        edges=sorted({t for w in p["words"] for t in (w["start"],w["end"])})
        for t,end in zip(edges,edges[1:]):
            if clock(t)==clock(end):continue
            words=[(r"{\1c&H45DEFF&}"+w["text"]+r"{\1c&HFFFFFF&}") if w["start"]<=(t+end)/2<w["end"] else w["text"] for w in p["words"]]
            ev.append(f"Dialogue: 0,{clock(t)},{clock(end)},Short,,0,0,0,,{{\\q2}}"+" ".join(words))
    path.write_text(header+"\n".join(ev)+"\n",encoding="utf-8")


def build(v):
    import cv2, numpy as np
    from bench_art import Bench
    assert re.fullmatch(r"v[1-9]\d*",v)
    p=ROOT/".local/slice-shop";a,w,d=(p/n/v for n in ("assets","work","completed"));sample=HERE/v
    resume="--resume-take" in sys.argv[2:]
    if sample.exists() or (not resume and any(f.exists() for f in (a,w,d))):raise FileExistsError("Choose a fresh version.")
    if resume:
        old=json.loads((a/"plan.json").read_text())
        assert not any(w.iterdir()) and not any(d.iterdir())
        assert all(sha(a/f)==old["files"][f] for f in ("script.txt","voice.wav","words.json","phrases.json"))
        assert (a/"script.txt").read_text(encoding="utf-8").splitlines()==[s.replace("|"," ") for s in PHRASES]
    if any((p/"drop-assets").glob("*")):raise ValueError("Review dropped media before rebuilding this sample.")
    for f in (a,w,d):f.mkdir(parents=True,exist_ok=resume)
    for n in ("bench.py","bench_art.py","recipe.py"):shutil.copy2(HERE/n,a/n)
    for n in ("45332697.jpg","oven.webm"):shutil.copy2(HERE/"recipe-media"/n,a/n)
    credits=("NYPizzaPie — Hungrydudes (https://commons.wikimedia.org/?curid=45332697); "
             "Bubbling baking pizza — Ruth Hartnup (https://commons.wikimedia.org/?curid=152142787). "
             "Both CC BY 2.0 https://creativecommons.org/licenses/by/2.0/; cropped, resized, oven audio muted. Remaining visuals original.")
    (a/"credits.txt").write_text(credits,encoding="utf-8")
    (a/"script.txt").write_text("\n".join(s.replace("|"," ") for s in PHRASES),encoding="utf-8")
    if not resume:subprocess.run([str(ROOT/".local/kokoro/env/Scripts/python.exe"),str(HERE/"bench.py"),"speech",str(a)],check=True)
    words=json.loads((a/"words.json").read_text());phrases=json.loads((a/"phrases.json").read_text())
    with wave.open(str(a/"voice.wav")) as audio:sec=round(audio.getnframes()/audio.getframerate())
    assert all(0<=word["start"]<word["end"]<=sec for word in words) and all(x["end"]<=y["start"] for x,y in zip(words,words[1:]))
    def srt(end):return "\n\n".join(f"{i}\n{clock(c['start'],True)} --> {clock(min(end,c['end']),True)}\n{c['text']}" for i,c in enumerate(phrases,1) if c['start']<end)+"\n"
    (a/"captions.srt").write_text(srt(sec),encoding="utf-8")
    dims={"landscape":(960,540),"portrait":(540,960)}
    for name,(x,y) in dims.items():caption_file(a/f"{name}.ass",x*2,y*2,phrases)
    plan=dict(mode="YOLO revision",base="v3",promise="Make three New York-style pizzas at home.",source=URL,
        evidence=SOURCE,language="English",seconds=sec,hold=3,fps=24,formats=dims,variants=4,voice=VOICE,direction=READ,
        rights=credits,cost=0,cta=None,music=None,alignment="Kokoro ONNX per-phoneme durations from this connected take, grouped to exact script words.",
        changes=["Replace all people stills with cue-driven process diagrams.","Compact anchored captions; highlight the current word only."],
        files={f.name:sha(f) for f in a.iterdir() if f.name!="plan.json"})
    save(a/"plan.json",plan); assert all(sha(a/f)==h for f,h in plan["files"].items())
    def ff(*args):subprocess.run(["ffmpeg","-v","error","-nostdin","-n",*map(str,args)],cwd=a,check=True)
    outputs={};links=[];cv2.setNumThreads(2)
    for name,(width,height) in dims.items():
        studio=Bench(a,width,height,phrases,sec);plate=w/f"{name}.mp4"
        cmd=["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgb24","-s",f"{width}x{height}","-r","24","-i","pipe:0","-c:v","libx264","-pix_fmt","yuv420p","-threads","3","-preset","veryfast","-crf","15",str(plate)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for n in range(sec*24):proc.stdin.write(np.asarray(studio.frame(n/24)).tobytes())
            proc.stdin.close()
            if proc.wait():raise RuntimeError("Plate encode failed")
        if name=="landscape":
            ff("-i",plate,"-i","voice.wav","-t",6,"-vf",f"scale=iw*2:ih*2,ass={name}.ass","-c:v","libx264","-threads",4,"-ar",48000,"-c:a","aac",w/"preview.mp4")
            ff("-ss",2,"-i",w/"preview.mp4","-frames:v",1,w/"preview.jpg");(w/"preview.srt").write_text(srt(6),encoding="utf-8")
        for kind in ("clean","burned"):
            out=d/name/kind;out.mkdir(parents=True);f=out/"video.mp4";vf="scale=iw*2:ih*2:flags=lanczos"
            if kind=="burned":vf+=f",ass={name}.ass"
            ff("-i",plate,"-i","voice.wav","-vf",vf,"-pix_fmt","yuv420p","-c:v","libx264","-threads",4,"-preset","veryfast","-crf",20,"-ar",48000,"-c:a","aac","-b:a","96k","-metadata","comment="+credits,"-movflags","+faststart",f)
            shutil.copy2(a/"captions.srt",out/"captions.srt");ff("-ss",2,"-i",f,"-frames:v",1,"-q:v",2,out/"thumbnail.jpg")
            for file in (f,out/"thumbnail.jpg"):ff("-i",file,"-f","null","-")
            vs,au=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-of","json",str(f)]))["streams"]
            assert (vs["width"],vs["height"],vs["r_frame_rate"],int(vs["nb_read_frames"]),vs["codec_name"],au["codec_name"])==(width*2,height*2,"24/1",sec*24,"h264","aac")
            outputs[f"{name}/{kind}"]=sha(f)
            links.append(f"- {name} {kind}: "+", ".join(f"[{n}]({name}/{kind}/{n})" for n in ("video.mp4","captions.srt","thumbnail.jpg")))
        print(name,"done",flush=True)
    text="Edit this file, save it, then tell your agent: I updated the handoff.\n\n# Changes for the next cut\n\nAdd notes here.\n\n"
    text+=f"# This cut\n\nSlice Shop {v}, based on v3. {sec} seconds including final hold. English, local Michael, no music or CTA. Recipe quantities and procedure preserved. No photographs of people. Burned versions highlight the current word; clean versions carry no caption pixels. Needs listening review.\n\n# Narration and scenes\n\n"
    for i,shot in enumerate(SHOTS):
        t=next(c["start"] for c in phrases if c["scene"]==i); text+=f"**{t:.1f}s: {shot[0]}.** "+" ".join(shot[-1])+"\n\n"
    text+="# Files\n\n"+"\n".join(links)+"\n\n"+credits+"\n"
    (d/"HANDOFF.md").write_text(text+f"\n[Word timing](../../assets/{v}/words.json) · [Plan](../../assets/{v}/plan.json) · [Drop assets](../../drop-assets/). No user media supplied.\n",encoding="utf-8")
    (a/"as-delivered").mkdir();shutil.copy2(d/"HANDOFF.md",a/"as-delivered/HANDOFF.md")
    shutil.copytree(d,sample);(sample/"HANDOFF.md").write_text(text+"\n[Rebuild and source notes](../README.md) · [Animation](../bench_art.py) · [Captions and narration](../bench.py). No user assets; optional media belongs in `.local/slice-shop/drop-assets`.\n",encoding="utf-8")
    save(w/"verification.json",dict(status="Needs listening review",streams=outputs,word_count=len(words),phrase_count=len(phrases)))
    save(p/"brief.json",dict(mode="YOLO",source=URL,active=v,base="v3",handoff=f"completed/{v}/HANDOFF.md",baseline=f"assets/{v}/as-delivered/HANDOFF.md",language="English",seconds=sec,voice=VOICE,cta=None))
    print(sec,"seconds:",sample,flush=True)


if __name__=="__main__":
    if sys.argv[1]=="speech":voice(Path(sys.argv[2]))
    else:build(sys.argv[1])
