#!/usr/bin/env bash
set -euo pipefail

renderer="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
receipt="${MAKE_VIDEO_RECEIPT:-$PWD/.local/make-video-renderer-receipt.txt}"
daemon_id() { docker info --format '{{.ID}}'; }
image_id() { docker image inspect --format '{{.Id}}' "make-video-$1:local"; }

case "${1:-}" in
  record)
    mode="${2:-all}"
    [[ $# -le 2 && ( "$mode" == all || "$mode" == encode || "$mode" == kokoro ) ]] || {
      echo "Usage: $0 record [encode|kokoro|all]" >&2; exit 2;
    }
    daemon="$(daemon_id)"
    if [[ "$mode" != kokoro ]]; then encode="$(image_id encode)"; fi
    if [[ "$mode" != encode ]]; then kokoro="$(image_id kokoro)"; fi
    mkdir -p "$(dirname "$receipt")"
    if [[ -L "$receipt" ]]; then echo "Receipt must not be a symlink: $receipt" >&2; exit 1; fi
    {
      printf 'daemon %s\n' "$daemon"
      if [[ "$mode" != kokoro ]]; then printf 'encode %s\n' "$encode"; fi
      if [[ "$mode" != encode ]]; then printf 'kokoro %s\n' "$kokoro"; fi
    } > "$receipt"
    echo "Recorded prepared renderer IDs in $receipt"
    ;;
  verify)
    [[ $# -eq 2 && ( "$2" == encode || "$2" == kokoro ) ]] || {
      echo "Usage: $0 verify encode|kokoro" >&2; exit 2;
    }
    [[ -f "$receipt" && ! -L "$receipt" ]] || {
      echo "Renderer setup receipt missing or invalid: $receipt" >&2; exit 1;
    }
    daemon="$(daemon_id)" || { echo "Docker daemon unavailable" >&2; exit 1; }
    expected_daemon="$(awk '$1 == "daemon" {print $2}' "$receipt")"
    [[ -n "$expected_daemon" && "$daemon" == "$expected_daemon" ]] || {
      echo "Docker daemon differs from prepared setup receipt" >&2; exit 1;
    }
    image="$(image_id "$2")" || { echo "Prepared $2 image is unavailable locally" >&2; exit 1; }
    expected_image="$(awk -v service="$2" '$1 == service {print $2}' "$receipt")"
    [[ -n "$expected_image" && "$image" == "$expected_image" ]] || {
      echo "Prepared $2 image ID differs from setup receipt" >&2; exit 1;
    }
    [[ "$(id -u)" -ne 0 ]] || { echo "Run the renderer check as a non-root host user" >&2; exit 1; }
    compose=(docker compose -f "$renderer/compose.yaml")
    run=(run --rm --pull never --user "$(id -u):$(id -g)")
    if ! "${compose[@]}" "${run[@]}" "$2" sh -ec '
      test "$(id -u)" -ne 0
      test ! -w /input && test -w /work && test -w /output
      ffmpeg -hide_banner -h filter=ass >/dev/null
      ffmpeg -hide_banner -encoders | grep -q libx264
      ffmpeg -hide_banner -encoders | grep -q " aac "
      ffprobe -version >/dev/null
      python -c "import tempfile; tempfile.TemporaryFile(dir=\"/output\").close()"
    '; then
      echo "Renderer runtime check failed: non-root user, mounts, writable output, ffprobe, libass, H.264 or AAC" >&2
      exit 1
    fi
    if [[ "$2" == kokoro ]]; then
      if ! "${compose[@]}" "${run[@]}" kokoro python -c '
import sys
sys.path.insert(0, "/opt/make-video/scripts")
import kokoro_onnx, onnxruntime, numpy, phonemizer, espeakng_loader
from kokoro_assets import verify_assets
verify_assets("/opt/make-video/models/kokoro-v1.0.onnx", "/opt/make-video/models/voices-v1.0.bin")
'; then
        echo "Kokoro import or approved asset digest check failed" >&2
        exit 1
      fi
    fi
    echo "Verified prepared $2 renderer and setup receipt."
    ;;
  *) echo "Usage: $0 record [encode|kokoro|all] | verify encode|kokoro" >&2; exit 2 ;;
esac
