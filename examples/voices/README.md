# Kokoro English voice gallery

Each WAV says **“Hi, thanks for using the make-video skill.”** Open the links to compare the voices. These are local CPU renders of six stock neural voices, not recordings of people using this project. No account, API key, GPU, or network connection is needed to play them or to synthesize after setup.

| Voice | Sample (from repository root) | Duration | Longest interior quiet interval | Loudness |
|---|---|---:|---:|---:|
| Heart · US female | [af_heart.wav](af_heart.wav) | 2.45 s | 170 ms | −21.8 LUFS |
| Bella · US female | [af_bella.wav](af_bella.wav) | 2.45 s | 260 ms | −22.0 LUFS |
| Nicole · US female | [af_nicole.wav](af_nicole.wav) | 3.04 s | 430 ms | −22.1 LUFS |
| Michael · US male | [am_michael.wav](am_michael.wav) | 2.68 s | 150 ms | −22.4 LUFS |
| Fenrir · US male | [am_fenrir.wav](am_fenrir.wav) | 2.15 s | 70 ms | −21.8 LUFS |
| George · British male | [bm_george.wav](bm_george.wav) | 2.79 s | 150 ms | −22.5 LUFS |

All six are 24 kHz mono, signed 16-bit PCM, at the model's normal speed. The helper applies one gain per clip (−21 dBFS RMS target, 95% peak ceiling), without compression or removing internal pauses. Loudness above is measured using FFmpeg's `ebur128` filter. Quiet intervals are consecutive 10 ms frames below −40 dBFS RMS, not word boundaries. Leading quiet was 40–100 ms and trailing quiet 270–350 ms. The helper converts the text to the misaki phoneme tokens Kokoro v1.0 was trained on before synthesis; see [voice](../../.github/skills/make-video/references/voice.md#local-kokoro-pronunciation).

## Install once

The commands in this section are for a separately authorized operator, not discovery or a video job. The exception is a video request on a confirmed GitHub Copilot cloud worker, which approves this reviewed setup on that worker only. Approve the host, package and model sources, destination and downloads first. If setup is declined, leave the host unchanged.

From the repository root, use 64-bit CPython **3.13** (gallery rendered with 3.13.14). The lock selects ONNX Runtime 1.23.2 on Intel macOS 13+ and 1.32.0 on the other documented platforms. The examples use a fresh virtual environment and download **two** assets into the ignored `.local/kokoro` directory. The commands assume `.local/kokoro/env` does not exist; pip does not reverify already-installed packages. Do not commit the environment, model, or style bank. Internet access is needed for this installation only.

Each synthesis stages a verified snapshot and needs about 354 MB of free temporary disk space, about 28 MB of additional bank memory, and extra startup I/O. The snapshot isolates later changes to the original files, but a same-account or privileged process can still change staged paths before Kokoro opens them; use a private account and protected temporary directory.

**Windows (PowerShell)**

Native Windows ARM64 was tested with Python 3.13.17, the same Kokoro lock, and an ARM64 FFmpeg build. On ARM64, use `py -V:3.13-arm64` in place of `py -3.13`; see the [operator setup guide](../../.github/skills/make-video/references/readiness.md#operator-only-setup-handoff) for an isolated Python install and the five-second proof.

```powershell
py -3.13 -m venv .local\kokoro\env
& .\.local\kokoro\env\Scripts\Activate.ps1
python -m pip install --require-hashes --only-binary=:all: -r examples\voices\requirements.lock
$dir = '.local\kokoro\model-files-v1.1'
$url = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1'
New-Item -ItemType Directory -Force $dir | Out-Null
foreach ($file in 'kokoro-v1.0.onnx','voices-v1.0.bin') {
    curl.exe --fail --location "$url/$file" --output "$dir\$file"
    if ($LASTEXITCODE -ne 0) { throw "Download failed: $file" }
    Get-FileHash "$dir\$file" -Algorithm SHA256
}
```

If PowerShell activation is disabled, substitute `& .\.local\kokoro\env\Scripts\python.exe` for `python` in the install and synthesis commands; no execution-policy change is needed.

**macOS / Linux (sh, with `python3.13` and `curl` installed)**

```sh
python3.13 -m venv .local/kokoro/env
. .local/kokoro/env/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r examples/voices/requirements.lock
dir=.local/kokoro/model-files-v1.1
url=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1
mkdir -p "$dir"
for file in kokoro-v1.0.onnx voices-v1.0.bin; do
  curl --fail --location "$url/$file" --output "$dir/$file" || exit 1
done
python -c "import hashlib, pathlib; print(*(f'{p.name}: {hashlib.file_digest(p.open(\"rb\"), \"sha256\").hexdigest()}' for p in sorted(pathlib.Path('$dir').glob('*')) if p.is_file()), sep='\n')"
```

Compare both hashes before running the model. The distribution tag is **model-files-v1.1**; select its **v1.0** full-precision English model and matching bank, not the Chinese v1.1 or quantized models.

| Release asset | Expected SHA-256 |
|---|---|
| [`kokoro-v1.0.onnx`](https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx) | `beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a` |
| [`voices-v1.0.bin`](https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin) | `bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d` |

## Synthesize locally

With the environment active, run these from the repository root:

```console
python examples/voices/synthesize.py --voice af_heart --text "Hello world" --out .local/hello/assets/v1/hello.wav
python examples/voices/synthesize.py --list
python examples/voices/synthesize.py --gallery --out-dir .local/auditions/assets/v1
```

`--list` reads the installed bank and lists all 28 English IDs. Pick any of them for custom text. The helper selects `en-us` or `en-gb` from the ID and uses ONNX Runtime's CPU provider. Gallery generation requires an explicit destination and never overwrites existing WAVs. If storing the two assets elsewhere, pass `--model-dir PATH`.

New takes keep the voice's own punctuation pauses and use overlapping context for long passages. The table above measures the checked-in reference recordings, not new renders.

## Source, rights, and more voices

- **Model:** Hexgrad publishes [Kokoro-82M v1.0](https://huggingface.co/hexgrad/Kokoro-82M), with weights under [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). Its model card describes the training data and attributes third-party datasets.
- **Local runtime:** [thewh1teagle/kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) is an [MIT-licensed wrapper](https://github.com/thewh1teagle/kokoro-onnx/blob/main/LICENSE); it supplies the [ONNX conversion and packaged voice styles](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1). Its code license is not a license to a person's voice.
- **Speech frontend:** The locked [phonemizer](https://github.com/bootphon/phonemizer) is GPL-3.0-or-later, and its eSpeak NG backend has GPLv3 licensing. Review these and other dependency notices before redistribution.
- **Voice provenance:** The six IDs above correspond to published [Hexgrad voice styles](https://huggingface.co/hexgrad/Kokoro-82M/tree/main/voices), selected unmodified from that release's style bank. No reference recording, voice cloning, or hosted speech provider was used for these clips. The [voice catalog](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) gives locales, traits, quality estimates, and some training-data details; it does not identify individual performers or provide individual releases for these six English voices. Do not infer identity, consent, or endorsement from a style name or the model license.
- **Explore:** Browse the catalog for more languages and [listen to upstream samples](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/SAMPLES.md). This helper intentionally lists and renders English styles only.
