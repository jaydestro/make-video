import hashlib,json,re,shutil,subprocess
from pathlib import Path

a=Path(__file__).resolve().parent
project=a.parents[1]; version=a.name
w=project/'work'/version; out=project/'completed'/version
def put(p,t):p.write_text(t,encoding='utf-8')
def js(p,d):put(p,json.dumps(d,indent=2))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ff(*x):subprocess.run(['ffmpeg','-nostdin','-hide_banner','-v','error','-n',*map(str,x)],cwd=a,check=True)
def decode(p):ff('-i',p,'-f','null','-')
def probe(p):return json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',p]))
cues=json.loads((a/'timings.json').read_text('utf-8'))['cues']
assert [c['text'] for c in cues]==(a/'script.txt').read_text('utf-8').strip().splitlines()
def ass_time(t):return f'0:00:{t:05.2f}'
def sub_time(t):
    s,ms=divmod(round(t*1000),1000);return f'00:00:{s:02},{ms:03}'
def srt(t):return '\n\n'.join(f"{i+1}\n{sub_time(c['start_s'])} --> {sub_time(min(c['end_s'],t))}\n{c['text']}" for i,c in enumerate(cues) if c['start_s']<t)+'\n'
def layer(o):
    width,height=(1920,1080) if o=='landscape' else (1080,1920)
    content=f'''[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Segoe UI,46,&H00FFFFFF,&H00FFFFFF,&H002D1C27,&H002D1C27,0,0,0,0,100,100,0,0,3,6,0,2,70,70,{int(height*.105)},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    put(a/f'{o}.ass',content+''.join(f"Dialogue: 1,{ass_time(c['start_s'])},{ass_time(c['end_s'])},Caption,,0,0,0,,{c['text']}\n" for c in cues))
def export(folder,o,burn,seconds):
    folder.mkdir(parents=True,exist_ok=False);video=folder/'video.mp4'
    vf=['-vf',f'ass={o}.ass','-c:v','libx264','-preset','veryfast','-crf','16','-threads','4'] if burn else ['-c:v','copy']
    ff('-i',w/f'{o}.mp4','-i','mix.wav','-map','0:v','-map','1:a',*vf,'-t',seconds,'-c:a','aac','-b:a','192k','-movflags','+faststart',video)
    put(folder/'captions.srt',srt(seconds))
    ff('-ss',2.45,'-i',video,'-frames:v','1','-q:v','2',folder/'thumbnail.jpg')
    decode(video);decode(folder/'thumbnail.jpg')
    vs,au=probe(video)['streams'];wh=(1920,1080) if o=='landscape' else (1080,1920)
    assert (vs['width'],vs['height'],vs['codec_name'],vs['r_frame_rate'],int(vs['nb_read_frames']),au['codec_name'])==(*wh,'h264','24/1',seconds*24,'aac')
    return dict(frames=int(vs['nb_read_frames']),seconds=seconds,mp4SHA256=sha(video))
for o in ('landscape','portrait'):layer(o)
preview=export(w/'preview','landscape',True,4)
beats=['0–5.6 s: Biscuit flies left to right with bobbing paws, scarf and goggles above parallax rooftops.',
       '3.7–10.8 s: the roof rises and Miso takes over, shifting weight, lifting paws and alternating steps on the beat.',
       '9.5–11 s: the moon opens as a circular iris, revealing a ringed planet and moving star field.',
       '10.65–16 s: the ship approaches small, grows as it sweeps across camera, exits, then picture and score fade to black.']
js(a/'storyboard.json',dict(beats=beats,landscape='Wide horizon and long lateral travel.',portrait='Tall sky, lower rooftop, path scaled to frame width and stage height.',captionVariants=['burned','clean']))
plan=dict(files={p.name:sha(p) for p in a.iterdir() if p.is_file() and p.name!='plan.json'},plates={o:sha(w/f'{o}.mp4') for o in ('landscape','portrait')},variants=4,seconds=16,fps=24,price=0,rights='Original procedural illustrations, instrumental composition and arrangement. Local synthetic English narration; no stock footage or samples.',approval='Direct user creative brief; not a user-approved preview.')
js(a/'plan.json',plan)
assert all(sha(a/p)==h for p,h in plan['files'].items())
results={};files=[]
for o in ('landscape','portrait'):
    assert sha(w/f'{o}.mp4')==plan['plates'][o]
    for k in ('burned','clean'):
        folder=out/o/k
        results[f'{o}/{k}']=export(folder,o,k=='burned',16)
        files.append(f'{o} {k}: '+ ' · '.join(f'[{f}]({o}/{k}/{f})' for f in ('video.mp4','captions.srt','thumbnail.jpg')))
        assert sha(folder/'captions.srt')==sha(out/'landscape'/'burned'/'captions.srt')
handoff='Edit this file, save it, then tell your agent: I updated the handoff.\n\n# Changes for the next cut\n\nAdd a note, or edit the narration or scene below.\n\n# This cut\n\nMoonshift / '+version+'. A 16-second showcase for first-time make-video viewers. Local English neural narration; original 120 BPM score; 1080p landscape and portrait, each burned and clean. No CTA. All variants share the audio and finish on black.\n\n# Narration\n\n'+(a/'script.txt').read_text('utf-8')+'\n# Scenes\n\n'+'\n'.join(f'{i+1}. {b}' for i,b in enumerate(beats))+'\n\n# Files\n\n'+'\n\n'.join(files)+'\n\n'+ ' · '.join(f'[{label}](../../assets/{version}/{name})' for label,name in [('Artwork and motion','animate.py'),('Soundtrack sources','moonshift_audio.py'),('Narration','voice.wav'),('Score','score.wav'),('Timings','timings.json'),('Plan and rights','plan.json')])+'\n'
assert all((out/p).exists() for p in re.findall(r'\]\(([^)]+)\)',handoff))
put(out/'HANDOFF.md',handoff);(a/'as-delivered').mkdir();shutil.copy2(out/'HANDOFF.md',a/'as-delivered'/'HANDOFF.md')
js(project/'brief.json',dict(mode='direct creative brief',audience='Prospective make-video users',title='Moonshift',script=(a/'script.txt').read_text('utf-8'),duration=16,variants=4,music='Original 120 BPM synth groove',handoff=f'completed/{version}/HANDOFF.md',baseline=f'assets/{version}/as-delivered/HANDOFF.md',cta=None))
js(w/'verification.json',dict(final=results,preview=preview,planHash=sha(a/'plan.json')))
