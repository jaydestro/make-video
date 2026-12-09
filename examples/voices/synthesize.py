"""Render Kokoro English voice samples locally. Run with --help for examples."""

import argparse
import importlib.util
from pathlib import Path
import wave

import numpy as np


HERE = Path(__file__).resolve().parent
HELPER = HERE.parents[1] / ".github" / "skills" / "make-video" / "scripts" / "kokoro_assets.py"
spec = importlib.util.spec_from_file_location("make_video_kokoro_assets", HELPER)
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)
MODELS = HERE.parents[1] / ".local" / "kokoro" / "model-files-v1.1"
TRANSCRIPT = "Hi, thanks for using the make-video skill."
GALLERY = ("af_heart", "af_bella", "af_nicole", "am_michael", "am_fenrir", "bm_george")


def render(engine, voice, text, path):
    british = voice.startswith("b")
    audio, rate = engine.create(assets.english_phonemes(text, british), voice=voice,
                                lang="en-gb" if british else "en-us", speed=1.0, is_phonemes=True)
    if not audio.size or not np.isfinite(audio).all() or not np.any(audio):
        raise ValueError(f"No usable speech for {voice}")
    gain = min(10 ** (-21 / 20) / np.sqrt(np.mean(audio**2)), 0.95 / np.max(np.abs(audio)))
    pcm = np.rint(audio * gain * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as file, wave.open(file, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())
    print(f"{voice}: {path} ({len(audio) / rate:.2f} s)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--gallery", action="store_true", help="render the six reference samples")
    mode.add_argument("--voice", help="render one stock English voice, e.g. af_heart")
    mode.add_argument("--list", action="store_true", help="list installed English voice IDs")
    parser.add_argument("--model-dir", type=Path, default=MODELS)
    parser.add_argument("--text", help="words to speak (single voice only)")
    parser.add_argument("--out", type=Path, help="output WAV (single voice only)")
    parser.add_argument("--out-dir", type=Path, help="fresh gallery directory under your private project")
    args = parser.parse_args()
    if args.voice and (not args.text or not args.text.strip() or not args.out):
        parser.error("--voice requires nonempty --text and an --out WAV path")
    if not args.voice and (args.text is not None or args.out):
        parser.error("--text and --out are for --voice only")
    if args.out_dir and not args.gallery:
        parser.error("--out-dir is for --gallery only")
    if args.gallery and not args.out_dir:
        parser.error("--gallery requires --out-dir; use a fresh path under .local")
    targets = [args.out_dir / f"{v}.wav" for v in GALLERY] if args.gallery else [args.out]
    if any(p and p.exists() for p in targets):
        parser.error("Output already exists; choose a fresh path to keep earlier recordings")
    model = args.model_dir / "kokoro-v1.0.onnx"
    styles = args.model_dir / "voices-v1.0.bin"
    if not (model.is_file() and styles.is_file()):
        parser.error(f"Missing Kokoro v1.0 assets in {args.model_dir}; see examples/voices/README.md")
    assets.verify_assets(model, styles)
    with np.load(assets.open_verified_bank(styles)) as bank:
        english = sorted(v for v in bank.files if v.startswith(("af_", "am_", "bf_", "bm_")))
    if args.list:
        print("\n".join(english))
        return
    if args.voice and args.voice not in english:
        parser.error("Unknown English voice; use --list for the installed IDs")
    engine = assets.load_kokoro(model, styles, threads=4)
    if args.gallery:
        for voice in GALLERY:
            render(engine, voice, TRANSCRIPT, args.out_dir / f"{voice}.wav")
    else:
        render(engine, args.voice, args.text, args.out)


if __name__ == "__main__":
    main()
