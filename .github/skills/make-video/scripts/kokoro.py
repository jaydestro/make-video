#!/usr/bin/env python3
"""Standalone Kokoro helper: export the approved lock or render English speech."""

import argparse
import json
from pathlib import Path
import wave

from kokoro_assets import load_kokoro, english_phonemes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-lock", type=Path, help="write the bundled lock to a fresh file")
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--voice", default="af_heart")
    parser.add_argument("--text")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--lexicon", type=Path, help="JSON object mapping words to misaki phonemes")
    parser.add_argument("--show-phonemes", action="store_true",
                        help="print the phonemes Kokoro would receive and exit without synthesis")
    args = parser.parse_args()
    if args.write_lock:
        if args.model_dir or args.text is not None or args.out:
            parser.error("--write-lock cannot be combined with synthesis")
        lock = Path(__file__).resolve().with_name("requirements.txt").read_bytes()
        with args.write_lock.open("xb") as file:
            file.write(lock)
        return
    if not args.voice.startswith(("af_", "am_", "bf_", "bm_")):
        parser.error("the bundled helper supports English voice IDs only")
    british = args.voice.startswith("b")
    lexicon = json.loads(args.lexicon.read_text(encoding="utf-8")) if args.lexicon else None
    if args.show_phonemes:
        if not args.text or not args.text.strip():
            parser.error("--show-phonemes requires --text")
        print(english_phonemes(args.text, british, lexicon))
        return
    if not args.model_dir or not args.text or not args.text.strip() or not args.out:
        parser.error("synthesis requires --model-dir, --text and --out")
    if not 0.5 <= args.speed <= 2.0:
        parser.error("--speed must be between 0.5 and 2.0")
    if args.out.exists():
        parser.error("output already exists; choose a fresh path")
    engine = load_kokoro(args.model_dir / "kokoro-v1.0.onnx", args.model_dir / "voices-v1.0.bin")
    phonemes = english_phonemes(args.text, british, lexicon)
    audio, rate = engine.create(phonemes, voice=args.voice, lang="en-gb" if british else "en-us",
                                speed=args.speed, is_phonemes=True)
    with args.out.open("xb") as file, wave.open(file, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes((audio.clip(-1, 1) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main()
