#!/usr/bin/env python3
"""Package verified video exports into a safe, self-contained download ZIP."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import zipfile


VARIANT_FILES = ("video.mp4", "captions.srt", "captions.vtt", "thumbnail.jpg")
SHARED_FILES = ("HANDOFF.md", "transcript.txt", "poster.jpg", "alt-text.txt")
AUDIO_MODES = ("narrated", "music-only", "silent")
CAPTION_FILES = ("captions.srt", "captions.vtt")
ORIENTATION = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}\Z")


def _regular_file(path):
    try:
        mode = path.lstat().st_mode
    except OSError as error:
        raise ValueError(f"Required bundle file is unavailable: {path.name}") from error
    if not stat.S_ISREG(mode) or path.stat().st_size == 0:
        raise ValueError(f"Bundle inputs must be nonempty regular files: {path.name}")
    return path


def _load_qa_report(qa_report):
    try:
        report = json.loads(Path(qa_report).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("The QA report must be readable UTF-8 JSON") from error
    if not isinstance(report, dict):
        raise ValueError("The QA report must contain a JSON object")
    return report


def audio_mode(qa_report):
    """Return the approved audio mode recorded in the QA report; absent means narrated."""
    mode = _load_qa_report(qa_report).get("audio_mode", "narrated")
    if mode not in AUDIO_MODES:
        raise ValueError(f"QA report audio_mode must be one of: {', '.join(AUDIO_MODES)}")
    return mode


def collect_files(completed_dir, qa_report, verification_report=None):
    """Return a fixed allowlist of the viewer-facing outputs and QA reports.

    Speech captions and the transcript are required only for narrated cuts. An
    approved no-narration cut requires a text alternative instead, and may carry
    non-speech captions only as a complete SRT/WebVTT pair.
    """
    narrated = audio_mode(qa_report) == "narrated"
    root = Path(completed_dir)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Completed delivery must be an existing directory, not a symlink")
    root = root.resolve()
    files = []

    def add(source, archive_name):
        source = _regular_file(source)
        files.append((source, archive_name))

    for name in SHARED_FILES:
        if name == "transcript.txt" and not narrated:
            continue
        add(root / name, name)
    if not narrated:
        add(root / "text-alternative.txt", "text-alternative.txt")

    variants = 0
    for orientation in sorted(root.iterdir()):
        if orientation.name in {"as-delivered"} or not orientation.is_dir():
            continue
        if orientation.is_symlink() or not ORIENTATION.fullmatch(orientation.name):
            raise ValueError(f"Invalid or linked orientation directory: {orientation.name}")
        for variant in sorted(orientation.iterdir()):
            if variant.name not in {"burned", "clean"}:
                continue
            if variant.is_symlink() or not variant.is_dir():
                raise ValueError(f"Invalid caption variant directory: {variant.name}")
            names = list(VARIANT_FILES)
            if not narrated:
                present = [name for name in CAPTION_FILES if os.path.lexists(variant / name)]
                if len(present) == 1:
                    raise ValueError(
                        f"Non-speech captions must include both SRT and WebVTT: {variant.name}"
                    )
                if not present:
                    names = [name for name in names if name not in CAPTION_FILES]
            for name in names:
                relative = Path(orientation.name) / variant.name / name
                add(variant / name, relative.as_posix())
            variants += 1
    if not variants:
        raise ValueError("Completed delivery must contain at least one clean or burned video variant")

    add(Path(qa_report), "QA/qa-report.json")
    if verification_report is not None:
        add(Path(verification_report), "QA/verification.json")
    return sorted(files, key=lambda item: item[1])


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_bundle(path, expected_files):
    """Verify archive integrity, exact file membership, and payload hashes."""
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("The generated download bundle failed its CRC check")
        names = archive.namelist()
        expected = {name for _, name in expected_files}
        if len(names) != len(set(names)) or set(names) != expected | {"SHA256SUMS.txt"}:
            raise ValueError("The generated download bundle has unexpected or missing files")
        lines = archive.read("SHA256SUMS.txt").decode("utf-8").splitlines()
        checksums = {}
        for line in lines:
            match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_./-]+)", line)
            if not match or match.group(2) in checksums:
                raise ValueError("The generated checksum manifest is invalid")
            checksums[match.group(2)] = match.group(1)
        if set(checksums) != expected:
            raise ValueError("The checksum manifest does not match the bundle contents")
        for name in expected:
            digest = hashlib.sha256()
            with archive.open(name) as member:
                for chunk in iter(lambda: member.read(1024 * 1024), b""):
                    digest.update(chunk)
            if checksums[name] != digest.hexdigest():
                raise ValueError(f"Bundle checksum mismatch: {name}")


def _output_summary(qa_report, files, bundle_path):
    report = _load_qa_report(qa_report)
    status = report.get("status")
    if not isinstance(status, str) or status not in {"Ready", "Needs review", "Blocked", "Incomplete"}:
        status = "Unspecified"
    measured = {}
    outputs = report.get("outputs", [])
    if not isinstance(outputs, list):
        outputs = []
    for output in outputs:
        if not isinstance(output, dict):
            continue
        key = (output.get("orientation"), output.get("variant"))
        if (not isinstance(key[0], str) or not ORIENTATION.fullmatch(key[0])
                or not isinstance(key[1], str) or key[1] not in {"burned", "clean"}):
            continue
        fields = {}
        for field in ("width", "height", "fps"):
            value = output.get(field)
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                fields[field] = value
        for field in ("duration_seconds", "integrated_lufs", "max_true_peak_dbtp"):
            value = output.get(field)
            if (isinstance(value, (int, float)) and not isinstance(value, bool)
                    and math.isfinite(value)):
                fields[field] = value
        measured[key] = fields

    outputs = []
    for _, name in files:
        path = Path(name)
        if path.name != "video.mp4":
            continue
        orientation, variant = path.parts[-3:-1]
        outputs.append({
            "orientation": orientation,
            "variant": variant,
            **measured.get((orientation, variant), {}),
        })
    return {
        "schema_version": 1,
        "bundle_sha256": _sha256(bundle_path),
        "bundle_size_bytes": bundle_path.stat().st_size,
        "file_count": len(files),
        "status": status,
        "audio_mode": audio_mode(qa_report),
        "outputs": outputs,
    }


def _copy_for_pr(bundle, destination, summary):
    destination = Path(destination)
    if destination.name != "video-delivery.zip":
        raise ValueError("The PR bundle must use the fixed name video-delivery.zip")
    metadata = destination.with_suffix(".json")
    for parent in (destination.parent, *destination.parent.parents):
        if parent.exists() and parent.is_symlink():
            raise ValueError("PR bundle path cannot contain a symlink")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or destination.is_symlink() or metadata.exists() or metadata.is_symlink():
        raise FileExistsError("Refusing to overwrite an existing PR bundle or metadata file")
    if not destination.parent.is_dir() or destination.parent.is_symlink():
        raise ValueError("PR bundle directory must already exist and cannot be a symlink")
    created = []
    try:
        with bundle.open("rb") as source, destination.open("xb") as target:
            created.append(destination)
            shutil.copyfileobj(source, target)
        with metadata.open("x", encoding="utf-8") as target:
            created.append(metadata)
            json.dump(summary, target, indent=2)
            target.write("\n")
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return destination, metadata


def build_bundle(completed_dir, qa_report, output=None, verification_report=None, pr_copy=None):
    root = Path(completed_dir)
    files = collect_files(root, qa_report, verification_report)
    target = Path(output) if output is not None else root / "download-bundle.zip"
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing bundle: {target}")
    if not target.parent.is_dir() or target.parent.is_symlink():
        raise ValueError("Bundle output directory must already exist and cannot be a symlink")

    created = False
    try:
        with target.open("xb") as bundle_file:
            created = True
            with zipfile.ZipFile(bundle_file, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                checksums = []
                for source, name in files:
                    archive.write(source, name)
                    checksums.append(f"{_sha256(source)}  {name}")
                archive.writestr("SHA256SUMS.txt", "\n".join(checksums) + "\n")
        verify_bundle(target, files)
        if pr_copy is not None:
            if Path(pr_copy).resolve() == target.resolve():
                raise ValueError("PR bundle path cannot be the ZIP's source path")
            summary = _output_summary(qa_report, files, target)
            _copy_for_pr(target, pr_copy, summary)
    except Exception:
        if created:
            target.unlink(missing_ok=True)
        raise
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--completed-dir", required=True, type=Path)
    parser.add_argument("--qa-report", required=True, type=Path)
    parser.add_argument("--verification-report", type=Path)
    parser.add_argument("--output", type=Path, help="Defaults to download-bundle.zip in completed-dir")
    parser.add_argument(
        "--pr-copy", type=Path,
        help="Also stage a copy and output summary at the PR artifact path and its .json sibling",
    )
    args = parser.parse_args()
    try:
        target = build_bundle(
            args.completed_dir, args.qa_report, args.output, args.verification_report, args.pr_copy
        )
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"package_delivery.py: {error}\n")
    print(f"Verified bundle: {target}")
    print(f"SHA-256: {_sha256(target)}")
    if args.pr_copy is not None:
        print(f"PR artifact staging copy: {args.pr_copy}")
        print(f"PR output summary: {args.pr_copy.with_suffix('.json')}")


if __name__ == "__main__":
    main()
