#!/usr/bin/env bash
set -euo pipefail

mode="${1:-all}"
if [[ $# -gt 1 || ( "$mode" != all && "$mode" != encode && "$mode" != kokoro ) ]]; then
  echo "Usage: $0 [encode|kokoro|all]" >&2
  exit 2
fi
renderer="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
scratch="${PWD}/.local/renderer-smoke-$$"
if [[ -e "$scratch" || -L "$scratch" ]]; then
  echo "Smoke-test directory already exists: $scratch" >&2
  exit 1
fi
mkdir -p "$scratch/input" "$scratch/output"
trap 'rm -rf -- "$scratch"' EXIT
export MAKE_VIDEO_INPUT="$scratch/input" MAKE_VIDEO_OUTPUT="$scratch/output"
compose=(docker compose -f "$renderer/compose.yaml")
run=(run --rm --pull never --user "$(id -u):$(id -g)")

printf '1\n00:00:00,000 --> 00:00:01,000\nRenderer smoke test\n' > "$scratch/input/captions.srt"
"${compose[@]}" "${run[@]}" encode sh -ec '
  test "$(id -u)" -ne 0
  test ! -w /input
  test -w /work && test -w /output
  ffmpeg -hide_banner -h filter=ass >/dev/null
  ffmpeg -hide_banner -encoders | grep -q libx264
  ffmpeg -hide_banner -encoders | grep -q " aac "
  ffprobe -version >/dev/null
'
if [[ "$mode" == encode ]]; then
  "${compose[@]}" "${run[@]}" encode ffmpeg -hide_banner -loglevel error -y \
    -f lavfi -i 'sine=frequency=440:sample_rate=24000:duration=1' \
    -ac 1 -c:a pcm_s16le /output/speech.wav
else
  "${compose[@]}" "${run[@]}" kokoro python /opt/make-video/scripts/kokoro.py \
    --model-dir /opt/make-video/models --voice af_heart \
    --text 'This is a local Kokoro smoke test.' --out /output/speech.wav
fi
cp "$scratch/output/speech.wav" "$scratch/input/speech.wav"
"${compose[@]}" "${run[@]}" encode python -c '
import struct, wave
with wave.open("/input/speech.wav", "rb") as wav:
    assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 24000)
    frames = wav.getnframes()
    samples = wav.readframes(frames)
assert frames > 0 and len(samples) == frames * 2
assert max(abs(value) for (value,) in struct.iter_unpack("<h", samples)) > 256
'
"${compose[@]}" "${run[@]}" encode ffmpeg -hide_banner -loglevel error -y \
  -f lavfi -i 'color=c=black:s=320x240:r=24:d=1' -i /input/speech.wav \
  -vf 'subtitles=/input/captions.srt' -c:v libx264 -c:a aac -shortest /output/smoke.mp4
"${compose[@]}" "${run[@]}" encode ffprobe -v error -show_entries stream=codec_type \
  -of csv=p=0 /output/smoke.mp4 | grep -qx video
"${compose[@]}" "${run[@]}" encode ffprobe -v error -show_entries stream=codec_type \
  -of csv=p=0 /output/smoke.mp4 | grep -qx audio
test -s "$scratch/output/speech.wav"
test -s "$scratch/output/smoke.mp4"
if [[ "$mode" == encode ]]; then
  echo "Verified captioned H.264/AAC encoding without Kokoro."
else
  echo "Verified prepared Kokoro speech and captioned H.264/AAC encoding."
fi
