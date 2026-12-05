#!/usr/bin/env python3
"""Prove this host can render one narrated clip, entirely offline.

Run `python scripts/prereqs.py` from a checkout. Or pass --wav with a
permitted local neural recording of exactly "Hello, world!". Nothing is
installed or downloaded. Each attempt reserves fresh generation assets;
only verified deliveries appear in completed/.
"""

import argparse
import array
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
LINE = "Hello, world!"
RATE = 16000
DELAY = 500
KOKORO = LOCAL / "kokoro"
SYNTH = """\
import importlib.util, sys, wave
spec = importlib.util.spec_from_file_location("make_video_kokoro_assets", sys.argv[4])
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)
engine = assets.load_kokoro(sys.argv[1], sys.argv[2])
audio, rate = engine.create("Hello, world!", voice="af_heart", lang="en-us", speed=1.0)
with wave.open(sys.argv[3], "wb") as w:
    w.setparams((1, 2, rate, 0, "NONE", ""))
    w.writeframes((audio.clip(-1, 1) * 32767).astype("<i2").tobytes())
"""


def run(args, cwd=None):
    p = subprocess.run([str(x) for x in args], cwd=cwd, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=300)
    if p.returncode:
        raise ValueError(f"{Path(args[0]).name}: {p.stderr.decode(errors='replace')[-1800:]}")
    return p.stdout


def capabilities():
    host = platform.system()
    media_hint = f"On {host}, put an existing full FFmpeg build (ffmpeg and ffprobe) on PATH."
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise ValueError(f"Missing {tool}. {media_hint}")
        run([tool, "-version"])
    for option, required in [
        ("-encoders", ["libx264", "aac", "mjpeg", "rawvideo", "pcm_s16le"]),
        ("-filters", ["ass", "color", "adelay", "apad", "crop", "scale", "format"]),
        ("-demuxers", ["lavfi", "wav"]),
    ]:
        listing = run(["ffmpeg", "-hide_banner", option]).decode(errors="replace")
        for item in required:
            if not re.search(rf"^[ \t]*\S+[ \t]+(?:d[ \t]+)?{item}[ \t]", listing, re.M):
                raise ValueError(f"FFmpeg lacks {item} ({option}). {media_hint}")
    if host == "Windows":
        fonts = [(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "segoeui.ttf",
                  "Segoe UI")]
    elif host == "Darwin":
        fonts = [(Path("/System/Library/Fonts/Supplemental/Arial.ttf"), "Arial"),
                 (Path("/System/Library/Fonts/Helvetica.ttc"), "Helvetica")]
    else:
        fonts = [(Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), "DejaVu Sans")]
    if shutil.which("fc-match"):
        match = run(["fc-match", "-f", "%{file}\n%{family}", "sans-serif"]).decode().splitlines()
        if len(match) == 2:
            fonts.append((Path(match[0]), match[1].split(",")[0]))
    for file, family in fonts:
        if file.is_file():
            return family, file
    raise ValueError(f"No supported readable font on {host}; enable an existing sans-serif "
                     f"font via fontconfig (fc-match), or restore {fonts[0][0]}.")


def reserve(root):
    assets, completed = root / "assets", root / "completed"
    for path in (assets, completed):
        path.mkdir(parents=True, exist_ok=True)
    n = 1 + max((int(p.name[1:]) for folder in (assets, completed) for p in folder.iterdir()
                 if re.fullmatch(r"v[0-9]+", p.name)), default=0)
    while True:
        work, final = assets / f"v{n}", completed / f"v{n}"
        try:
            work.mkdir()
        except FileExistsError:
            n += 1
            continue
        if not final.exists():
            return work, final
        n += 1


def speech_bounds(pcm):
    """Bounds of first/last active 10 ms window, in milliseconds."""
    data = array.array("h")
    data.frombytes(pcm)
    if sys.byteorder != "little":
        data.byteswap()
    window = RATE // 100
    active = []
    for i in range(0, len(data), window):
        block = data[i:i + window]
        if math.sqrt(sum(x * x for x in block) / len(block)) >= 120:
            active.append(i)
    if len(active) < 15:
        raise ValueError("No substantial speech detected. Supply a clearly audible neural take.")
    bounds = (active[0] * 1000 // RATE, min(len(data), active[-1] + window) * 1000 // RATE)
    peak = max(abs(x) for x in data)
    if peak >= 32767:
        raise ValueError("Full-scale samples detected. Supply a non-clipping take with headroom.")
    return bounds, round(20 * math.log10(peak / 32768), 2)


def scene(font):
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,{font},36,&H00FCF7EE,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def layer(tags, text):
        return "Dialogue: 0,0:00:00.00,0:00:05.00,Base,,0,0,0,,{" + tags + "}" + text + "\n"

    def rect(x, y, w, h, color):
        return layer(fr"\pos({x},{y})\p1\c&H{color}&", f"m 0 0 l {w} 0 {w} {h} 0 {h}")

    result = header + rect(76, 80, 1128, 2, "544534") + rect(76, 624, 1128, 2, "544534")
    result += layer(r"\pos(76,103)\fs22\fsp4\c&HBAE888&", "FIELD NOTES")
    result += layer(r"\an9\pos(1204,103)\fs22\fsp3", "SIGNAL LAB")
    result += layer(r"\move(76,284,76,254,180,780)\fad(350,0)\fs102\b1", LINE)
    result += layer(r"\pos(82,397)\fs28\c&HC8C0AA&", "A greeting in sound and motion.")
    result += layer(r"\pos(76,644)\fs18\fsp3\c&HC8C0AA&", "LOCAL TRANSMISSION")
    # A quiet baseline opens into a pulse as the greeting arrives.
    for i, height in enumerate([20, 42, 76, 124, 188, 240, 164, 100, 54, 28, 12]):
        x = 814 + i * 33
        start = 340 + i * 43
        tags = (fr"\an5\pos({x},354)\p1\c&HBAE888&\fscy7"
                fr"\t({start},{start + 440},\fscy100)"
                fr"\t(1800,2750,\fscy55)")
        result += layer(tags, f"m 0 0 l 16 0 16 {height} 0 {height}")
    return result


def execute(options):
    font, font_file = capabilities()
    root = LOCAL / "hello-world"
    if (ROOT / ".git").exists():
        if not shutil.which("git"):
            raise ValueError("Expose git on PATH so the private output location can be checked.")
        for tree in ("assets", "completed"):
            try:
                run(["git", "check-ignore", "-q", f".local/hello-world/{tree}/v1/video.mp4"], ROOT)
            except ValueError as e:
                raise ValueError("Private output is not ignored. Add /.local/ to .git/info/exclude.") from e
        if run(["git", "ls-files", "--", ".local/hello-world"], ROOT):
            raise ValueError("Output tree contains tracked files; untrack it before rendering.")
    work, final = reserve(root)
    print(f"Generation assets: {work}", flush=True)
    writable = final.parent / f".probe-{uuid4().hex}"
    with writable.open("xb") as file:
        file.write(b"ok")
    writable.unlink()
    if shutil.disk_usage(work).free < 8 * 1024**2:
        raise ValueError(f"Free at least 8 MiB on the volume containing {work}.")
    staged = work / "delivery"
    staged.mkdir()
    source = work / "narration.wav"
    if options.wav:
        wav = options.wav.resolve(strict=True)
        with wav.open("rb") as f:
            header = f.read(12)
            if header[:4] != b"RIFF" or header[8:] != b"WAVE":
                raise ValueError("--wav must be a local WAV recording of 'Hello, world!'.")
        shutil.copyfile(wav, source)
        voice = f"Operator-supplied neural WAV: {wav.name}"
    else:
        model = options.models / "kokoro-v1.0.onnx"
        voices = options.models / "voices-v1.0.bin"
        hint = ("Point --kokoro-python and --models at an existing kokoro-onnx environment "
                "and model/voice files, or pass --wav with a permitted neural 'Hello, world!' take.")
        for file in (options.kokoro_python, model, voices):
            if not file.is_file():
                raise ValueError(f"Missing {file}. {hint}")
        synth = work / "synthesize.py"
        synth.write_text(SYNTH, encoding="utf-8")
        try:
            helper = ROOT / ".github" / "skills" / "make-video" / "scripts" / "kokoro_assets.py"
            run([options.kokoro_python.resolve(), synth, model.resolve(), voices.resolve(), source,
                 helper.resolve()], work)
        except ValueError as e:
            raise ValueError(f"{e}\n{hint}") from e
        voice = "Kokoro ONNX v1.0 / af_heart / en-us / speed 1.0"

    ff = ["ffmpeg", "-nostdin", "-hide_banner", "-v", "error", "-xerror", "-n"]
    def pcm(input_args):
        return run(ff + input_args + ["-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], work)

    samples = pcm(["-protocol_whitelist", "file,pipe", "-f", "wav", "-i", source, "-t", "4.6"])
    if len(samples) > (5000 - DELAY) * RATE * 2 // 1000:
        raise ValueError("The WAV plus the 500 ms lead-in exceeds five seconds. Supply a shorter take.")
    source_bounds, source_peak = speech_bounds(samples)
    start, end = (t + DELAY for t in source_bounds)
    def stamp(ms):
        return f"00:00:{ms // 1000:02},{ms % 1000:03}"

    srt = f"1\n{stamp(start)} --> {stamp(end)}\n{LINE}\n"
    (work / "script.txt").write_text(LINE + "\n", encoding="utf-8")
    (work / "scenes.ass").write_text(scene(font), encoding="utf-8")
    (staged / "captions.srt").write_text(srt, encoding="utf-8")
    vtt = f"WEBVTT\n\n{stamp(start).replace(',', '.')} --> {stamp(end).replace(',', '.')}\n{LINE}\n"
    (staged / "captions.vtt").write_text(vtt, encoding="utf-8")
    mp4, jpg = staged / "video.mp4", staged / "thumbnail.jpg"
    run(ff + ["-f", "lavfi", "-i", "color=c=0x101D2A:s=1280x720:r=30", "-f", "wav", "-i", source,
              "-vf", "ass=scenes.ass", "-af", f"adelay={DELAY}:all=1,apad", "-t", "5",
              "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", mp4], work)
    run(ff + ["-ss", "1.5", "-i", mp4, "-frames:v", "1", "-q:v", "2", jpg], work)
    run(ff + ["-i", jpg, "-f", "null", "-"], work)
    run(ff + ["-i", mp4, "-map", "0:v", "-map", "0:a", "-f", "null", "-"], work)
    probe = json.loads(run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                            "stream=codec_name,codec_type,width,height,r_frame_rate,nb_read_frames,duration:"
                            "format=duration", "-of", "json", mp4], work))
    streams = probe["streams"]
    video, audio = (next(s for s in streams if s["codec_type"] == kind) for kind in ("video", "audio"))
    if ((video["codec_name"], video["width"], video["height"], video["nb_read_frames"], video["r_frame_rate"])
            != ("h264", 1280, 720, "150", "30/1") or audio["codec_name"] != "aac"
            or any(abs(float(s["duration"]) - 5) > 1/30 for s in (video, audio, probe["format"]))):
        raise ValueError(f"Unexpected encoded streams: {streams}")
    bounds, encoded_peak = speech_bounds(pcm(["-i", mp4]))
    if max(abs(x - y) for x, y in zip(bounds, (start, end))) > 60:
        raise ValueError(f"Encoded speech bounds {bounds} do not match measured cue {(start, end)}.")
    frames = [run(ff + ["-ss", t, "-i", mp4, "-frames:v", "1", "-vf",
                        "crop=400:300:800:200,scale=100:75,format=gray", "-f", "rawvideo", "-"], work)
              for t in ("0.10", "0.68", "1.50")]
    motion = [round(sum(abs(x-y) for x, y in zip(a, b)) / 7500, 2) for a, b in zip(frames, frames[1:])]
    if any(len(f) != 7500 for f in frames) or min(motion) < 1:
        raise ValueError(f"Pulse movement not detected: {motion}")
    if (staged / "captions.srt").read_text(encoding="utf-8") != srt:
        raise ValueError("SRT round-trip failed.")
    if (staged / "captions.vtt").read_text(encoding="utf-8") != vtt:
        raise ValueError("WebVTT round-trip failed.")
    report = dict(voice=voice, font=str(font_file), streams=streams, caption_ms=[start, end],
                  encoded_speech_ms=bounds, source_peak_dbfs=source_peak, encoded_peak_dbfs=encoded_peak,
                  container_seconds=float(probe["format"]["duration"]), pulse_mean_pixel_changes=motion,
                  full_decode="MP4 and JPEG passed")
    (work / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    staged.rename(final)
    print(json.dumps(report, indent=2))
    for path in (final / "video.mp4", final / "thumbnail.jpg", final / "captions.srt", final / "captions.vtt", work / "verification.json"):
        print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wav", type=Path, help="already permitted neural recording of exactly 'Hello, world!'")
    interpreter = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    parser.add_argument("--kokoro-python", type=Path, default=KOKORO / "env" / interpreter)
    parser.add_argument("--models", type=Path, default=KOKORO / "model-files-v1.1")
    try:
        execute(parser.parse_args())
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        parser.exit(1, f"NOT READY ({platform.system()}): {e}\n"
                    f"Check local tool access and write permissions under {LOCAL / 'hello-world'}; "
                    "no installs, downloads or paid calls are performed.\n"
                    f'Retry: "{sys.executable}" "{Path(__file__).resolve()}" (with your original options).\n')


if __name__ == "__main__":
    main()
