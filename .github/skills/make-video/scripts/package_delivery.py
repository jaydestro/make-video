#!/usr/bin/env python3
"""Package verified video exports into a safe, self-contained download ZIP."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import sys
import zipfile


VARIANT_FILES = ("video.mp4", "captions.srt", "captions.vtt", "thumbnail.jpg")
SHARED_FILES = ("HANDOFF.md", "transcript.txt", "poster.jpg", "alt-text.txt")
ORIENTATION = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}\Z")


def _regular_file(path):
    try:
        mode = path.lstat().st_mode
    except OSError as error:
        raise ValueError(f"Required bundle file is unavailable: {path.name}") from error
    if not stat.S_ISREG(mode) or path.stat().st_size == 0:
        raise ValueError(f"Bundle inputs must be nonempty regular files: {path.name}")
    return path


def collect_files(completed_dir, qa_report, verification_report=None):
    """Return a fixed allowlist of the viewer-facing outputs and QA reports."""
    root = Path(completed_dir)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Completed delivery must be an existing directory, not a symlink")
    root = root.resolve()
    files = []

    def add(source, archive_name):
        source = _regular_file(source)
        files.append((source, archive_name))

    for name in SHARED_FILES:
        add(root / name, name)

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
            for name in VARIANT_FILES:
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
            digest = hashlib.sha256(archive.read(name)).hexdigest()
            if checksums[name] != digest:
                raise ValueError(f"Bundle checksum mismatch: {name}")


def build_bundle(completed_dir, qa_report, output=None, verification_report=None):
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
    args = parser.parse_args()
    try:
        target = build_bundle(
            args.completed_dir, args.qa_report, args.output, args.verification_report
        )
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"package_delivery.py: {error}\n")
    print(f"Verified bundle: {target}")
    print(f"SHA-256: {_sha256(target)}")


if __name__ == "__main__":
    main()
