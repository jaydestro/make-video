#!/usr/bin/env bash
set -euo pipefail
umask 077

skill=.github/skills/make-video/scripts
kokoro=.local/kokoro
models="$kokoro/model-files-v1.1"
assets=(kokoro-v1.0.onnx voices-v1.0.bin)
if [[ $# -gt 1 || ( $# -eq 1 && "$1" != --use-restored-models ) ]]; then
  echo "Usage: $0 [--use-restored-models]" >&2
  exit 2
fi

if [[ -e "$kokoro/env" || -L "$kokoro/env" ]]; then
  echo "Kokoro setup needs a fresh virtual environment at $kokoro/env." >&2
  exit 1
fi
if [[ $# -eq 1 ]]; then
  if [[ ! -d "$models" || -L "$models" ]]; then
    echo "Kokoro cache did not restore a regular directory at $models." >&2
    exit 1
  fi
  for asset in "${assets[@]}"; do
    if [[ ! -f "$models/$asset" || -L "$models/$asset" ]]; then
      echo "Kokoro cache is missing a regular file at $models/$asset." >&2
      exit 1
    fi
  done
elif [[ -e "$models" || -L "$models" ]]; then
  echo "Kokoro setup needs fresh paths under $kokoro." >&2
  exit 1
fi

mkdir -p "$kokoro"
python -m venv "$kokoro/env"
kokoro_python="$kokoro/env/bin/python"
"$kokoro_python" -m pip install --require-hashes --only-binary=:all: -r "$skill/requirements.txt"

if [[ $# -eq 0 ]]; then
  mkdir "$models"
  base=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1
  for asset in "${assets[@]}"; do
    curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
      --retry 3 "$base/$asset" --output "$models/$asset"
  done
fi

proof_dir="$(mktemp -d "${TMPDIR:-/tmp}/make-video-kokoro-proof.XXXXXX")"
trap 'rm -f -- "$proof_dir/speech.wav"; rmdir -- "$proof_dir"' EXIT
# The helper verifies both asset hashes before loading the model.
"$kokoro_python" "$skill/kokoro.py" --model-dir "$models" --voice af_heart \
  --text 'This is a local Kokoro smoke test.' --out "$proof_dir/speech.wav"
"$kokoro_python" - "$proof_dir/speech.wav" <<'PY'
import struct
import sys
import wave

with wave.open(sys.argv[1], "rb") as wav:
    assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 24000)
    frames = wav.getnframes()
    samples = wav.readframes(frames)
assert frames > 0 and len(samples) == frames * 2
assert max(abs(value) for (value,) in struct.iter_unpack("<h", samples)) > 256
print(f"Verified {frames / 24000:.2f} seconds of non-silent 24 kHz mono PCM")
PY
