"""Rebuild in an empty folder: .local\\kokoro\\env\\Scripts\\python.exe -B <helper> --out <folder>
Run from repo root; requires the installed Kokoro ONNX model and ffmpeg on PATH.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import wave
from pathlib import Path
from importlib.metadata import version

import numpy as np

HELPER = Path(__file__).resolve().parents[2] / ".github" / "skills" / "make-video" / "scripts" / "kokoro_assets.py"
spec = importlib.util.spec_from_file_location("make_video_kokoro_assets", HELPER)
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)

R = 48000
N = 16 * R
TAU = 2 * np.pi
LINES = [(0.8, "Gravity? Not on Biscuit’s shift."),
         (5.4, "Miso has the rooftop tonight."),
         (10.8, "Next stop? The stars.")]


def notes():
    rng = np.random.default_rng(8642)
    bus = np.zeros((N, 2))
    def put(start, x, pan=0):
        i = round(start * R)
        if i >= N:
            return
        x = x[:N-i]
        bus[i:i+len(x)] += x[:, None] * np.sqrt([(1-pan)/2, (1+pan)/2])

    def clock(d):
        return np.arange(round(d*R)) / R

    def env(t, a, r):
        return np.clip(t/a, 0, 1) * np.clip((t[-1]-t)/r, 0, 1)

    def tone(at, midi, dur, kind, amp, pan=0):
        t = clock(dur)
        p = TAU*440*2**((midi-69)/12)*t
        if kind == "bass":
            x = np.tanh(1.3*(np.sin(p)+.42*np.sin(2*p)*np.exp(-9*t)+.18*np.sin(3*p)*np.exp(-16*t)))
            x *= env(t,.004,.046)*np.exp(-2.2*t)
        elif kind == "keys":
            x = .8*np.sin(p+.9*np.sin(2*p)*np.exp(-12*t))+.22*np.sin(p*1.003)
            x *= env(t,.009,.08)*np.exp(-3.6*t)
        elif kind == "pad":
            x = (.60*np.sin(p)+.23*np.sin(p*1.002)+.14*np.sin(2*p)) * env(t,.38,.55)
        else:
            x = (np.sin(p+.9*np.exp(-10*t)*np.sin(2*p))+.19*np.sin(2.005*p))*np.exp(-3*t)*env(t,.012,.09)
        put(at, amp*x, pan)

    def drum(at, kind, amp, pan=0):
        t = clock({"kick":.28, "clap":.20, "hat":.09, "open":.21}[kind])
        noise = rng.normal(0,.52,len(t))
        hp = np.diff(noise, prepend=0)
        if kind == "kick":
            x = np.sin(TAU*(44*t+4.0*(1-np.exp(-34*t))))*np.exp(-15*t) + .13*hp*np.exp(-210*t)
        elif kind == "clap":
            bursts = sum(np.where(t>=s,np.exp(-np.maximum(t-s,0)*90),0) for s in [0,.013,.028])
            x = (np.convolve(noise,np.ones(4)/4,"same")*1.5+.24*hp)*(bursts+.55*np.exp(-20*t))
        else:
            x = (.75*hp+.13*np.sin(TAU*7334*t)*np.sign(np.sin(TAU*5313*t)))*np.exp(-(58 if kind=="hat" else 23)*t)
        put(at,x*amp*env(t,.001,.012),pan)

    # Eight 4/4 bars in D. Bass anticipations and sixteenth-note clav chops answer the hook.
    roots = [38,35,40,33,38,43,33,38]
    chords = [[54,57,61,64],[50,54,57,61],[55,59,62,66],[55,59,61,66],
              [54,57,61,64],[54,59,62,69],[55,59,61,66],[54,57,59,64]]
    for bar, (root,chord) in enumerate(zip(roots,chords)):
        base = 2*bar
        for j,k in enumerate(chord):
            tone(base,k,2.1 if bar!=7 else 2,"pad",.045,(-1)**j*.48)
        if bar == 5:
            # Hollow out the downbeat for the portal, then pick up the groove on flyby.
            for j,k in enumerate([74,78,81,83,86,90]):
                tone(base+j*.225,k,.95,"bell",.078,-.65+j*.25)
            drum(11.5,"kick",.55)
            drum(11.75,"open",.16,.45)
            tone(11.5,43,.34,"bass",.4)
            continue
        if bar == 7:
            drum(base,"kick",.69)
            tone(base,38,1.55,"bass",.49)
            for j,k in enumerate(chord+[74]):
                tone(base+j*.032,k,1.72,"keys",.24, j*.25-.50)
            continue
        for beat in range(4):
            at=base+beat*.5
            drum(at,"kick",.70 if beat%2==0 else .60)
            if beat%2:
                drum(at+.008,"clap",.39,-.12)
            drum(at+.253,"open" if beat==3 else "hat",.21,.38)
            drum(at+.383,"hat",.085,-.33)
        for off,interval,dur,vel in [(0,0,.29,1),(.375,12,.116,.68),(.625,7,.18,.81),(1,0,.24,.93),(1.375,10 if bar in (1,2,3,6) else 7,.11,.68),(1.625,12,.20,.89),(1.875,7,.11,.67)]:
            tone(base+off,root+interval,dur,"bass",.55*vel)
        for off in [.25,.76,1.135,1.755]:
            for j,k in enumerate(chord):
                tone(base+off+j*.003,k,.155 if off<1 else .185,"keys",.15,(-1)**j*.44)
    hook=[(.04,69,.20),(.29,74,.32),(3.25,78,.28),(3.625,76,.18),(3.875,73,.21),
          (4.25,71,.34),(4.75,74,.23),(7.875,73,.15),(8.125,74,.30),(8.625,78,.17),
          (8.875,81,.40),(9.50,78,.29),(12.75,76,.23),(13.125,73,.28),(13.625,69,.30),(14,74,1.38)]
    for at,k,d in hook:
        tone(at,k,d,"bell",.25,-.13)
        tone(at+.188,k,d,"bell",.065,.60)
    t=clock(2.25)
    whoosh=np.convolve(rng.normal(0,1,len(t)),np.ones(12)/12,"same")*np.sin(np.pi*t/2.25)**2
    put(9.47,whoosh*.14,-.38)
    t=clock(1.42)
    glide=np.sin(TAU*(220*t+78*t*t-31*t**3)+.36*np.sin(29*t))*np.sin(np.pi*t/1.42)**2
    put(11.5,.052*glide,-.68)
    put(11.67,.04*glide,.73)
    bus *= np.clip((16-1/R-np.arange(N)/R)/1.62,0,1)[:,None]**1.25
    return bus * (.76/np.max(np.abs(bus)))


def wav(path, audio):
    with wave.open(str(path),"wb") as w:
        w.setparams((1 if audio.ndim==1 else 2,2,R,0,"NONE","not compressed"))
        w.writeframes(np.rint(audio*32767).astype("<i2").tobytes())


def stamp(seconds):
    ms=round(seconds*1000)
    return f"00:00:{ms//1000:02},{ms%1000:03}"


def render(out, models):
    out.mkdir(parents=True,exist_ok=True)
    files=["score.wav","mix.wav","voice.wav","captions.srt","script.txt","timings.json","audio-credits.json"]
    if any((out/f).exists() for f in files):
        raise FileExistsError("Use a fresh output directory")
    model=models/"kokoro-v1.0.onnx"
    bank=models/"voices-v1.0.bin"
    engine=assets.load_kokoro(model,bank,threads=4)
    score=notes()
    voice=np.zeros(N)
    gain=np.ones(N)
    cues=[]
    alltime=np.arange(N)/R
    for when,line in LINES:
        name, _, tail = line.partition(" ")
        phonetic = name == "Miso"
        # Kokoro's default reading stresses the last syllable. Keep the written name for captions.
        spoken = "mˈiːsoʊ " + engine.tokenizer.phonemize(tail, "en-us") if phonetic else line
        a,hz=engine.create(spoken,voice="af_heart",lang="en-us",speed=1.0,is_phonemes=phonetic)
        raw=subprocess.run(["ffmpeg","-v","error","-f","f32le","-ar",str(hz),"-ac","1","-i","pipe:0","-ar",str(R),"-f","f32le","pipe:1"],input=a.astype("<f4").tobytes(),capture_output=True,check=True)
        a=np.frombuffer(raw.stdout,"<f4").copy()
        a*=min(.74/abs(a).max(),.15/np.sqrt(np.mean(a*a)))
        # Measure 5-ms RMS windows of the generated take; preserve breaths beyond the threshold.
        n=R//200
        blocks=np.reshape(np.pad(a,(0,(-len(a))%n)),(-1,n))
        live=np.flatnonzero(np.mean(blocks**2,axis=1)>10**(-49/10))
        first=live[0]*n
        last=min((live[-1]+1)*n,len(a))
        at=round(when*R)-first
        assert at>=0 and at+len(a)<N
        voice[at:at+len(a)]+=a
        end=(at+last)/R
        ramp=np.minimum(np.clip((alltime-when+.13)/.13,0,1),np.clip((end+.27-alltime)/.27,0,1))
        gain=np.minimum(gain,10**(-12*ramp/20))
        cues.append(dict(text=line,start_s=float(when),end_s=float(end)))
    bed=score*.68*gain[:,None]
    mix=bed+voice[:,None]
    for f,a in [("score.wav",score),("voice.wav",voice),("mix.wav",mix)]:
        assert np.isfinite(a).all() and .01<abs(a).max()<.94
        wav(out/f,a)
    (out/"script.txt").write_text("\n".join(x[1] for x in LINES)+"\n",encoding="utf-8")
    (out/"captions.srt").write_text("\n\n".join(f"{i}\n{stamp(c['start_s'])} --> {stamp(c['end_s'])}\n{c['text']}" for i,c in enumerate(cues,1))+"\n",encoding="utf-8")
    (out/"timings.json").write_text(json.dumps(dict(sample_rate=R,duration_s=16,method="5 ms RMS above -49 dBFS on isolated rendered lines, mapped to placed samples; end exclusive",cues=cues),indent=2,ensure_ascii=False),encoding="utf-8")
    credits=dict(title="Moonshift",score="Original procedural synth-funk composition; no loops, samples, or stock music.",key="D major",bpm=120,meter="4/4",voice="Synthetic stock Kokoro-82M af_heart, en-us, speed 1.0, local ONNX CPU; no gallery recordings.",engine=version("kokoro-onnx"),numpy=version("numpy"),onnxruntime=version("onnxruntime"),models={f.name:hashlib.file_digest(f.open("rb"),"sha256").hexdigest() for f in (model,bank)},duck_db=-12)
    (out/"audio-credits.json").write_text(json.dumps(credits,indent=2),encoding="utf-8")
    print(json.dumps(cues,ensure_ascii=True))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path(__file__).resolve().parent)
    p.add_argument("--models",type=Path,default=Path(".local/kokoro/model-files-v1.1"))
    args=p.parse_args()
    render(args.out,args.models)
