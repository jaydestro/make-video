# Moonshift

A 16-second original animated short. [Watch the captioned landscape cut](v2/landscape/burned/video.mp4?raw=true) directly from this repository; no render or `.local` folder is needed. The landscape and portrait versions share a single 120 BPM soundtrack, but use different camera framing and paths. Each MP4 has its own JPEG thumbnail and SRT in the same folder.

In v2, the narrator says **Miso** like the soup: **MEE-soh**. [Hear the isolated line](v2/miso.wav?raw=true) or compare the [original cut](landscape/burned/video.mp4?raw=true).

**Production settings for v2:** GitHub Copilot CLI was the authoring agent, using the `make-video` skill and the `gpt-6.2-astra` model. The run did not record a thinking (reasoning effort) level. Speech was generated separately with local Kokoro-82M, voice `af_heart`.

| Time | Picture and sound |
| --- | --- |
| 0–5.6 s | Biscuit the aviator corgi flies over a sunset skyline, scarf and paws trailing. “Gravity? Not on Biscuit’s shift.” |
| 3.7–10.8 s | The foreground roof rises. Miso dances in sunglasses: alternating paws, bent legs, and a shifting center of gravity. “Miso has the rooftop tonight.” |
| 9.5–11 s | The disk of the moon expands into a star field. “Next stop? The stars.” |
| 10.65–16 s | A rocket grows from a distant speck, banks past a ringed planet and leaves the frame. The music resolves and the picture fades to black. |

The [animation source](animate.py) draws the characters and scenery from geometric paths with Pillow. The [soundtrack source](moonshift_audio.py) synthesizes the drums, bass, chords and melody, renders the three lines with local Kokoro `af_heart`, and ducks the score under speech. No stock footage, recordings or music loops are used. See [audio credits](audio-credits.json) and the [local voice installation guide](../../voices/README.md).

**Rebuild from the repo root in PowerShell** with FFmpeg/ffprobe on PATH, Pillow installed for `python`, and the local Kokoro environment set up. Start in a fresh version; don't overwrite a previous delivery.

```powershell
$p = '.local\moonshift-rebuild'
$a = "$p\assets\v1"
$w = "$p\work\v1"
if (Test-Path $p) { throw 'Choose a fresh project or version first.' }
New-Item -ItemType Directory $a,$w | Out-Null
Copy-Item examples\moonshift\*.py $a
& .\.local\kokoro\env\Scripts\python.exe "$a\moonshift_audio.py" --out $a
python "$a\animate.py" landscape "$w\landscape.mp4"
python "$a\animate.py" portrait "$w\portrait.mp4"
python "$a\finish.py"
```

The completed videos and editable `HANDOFF.md` land in `.local\moonshift-rebuild\completed\v1`. The soundtrack stems, timings, scene plan and generation assets stay under `assets\v1`.
