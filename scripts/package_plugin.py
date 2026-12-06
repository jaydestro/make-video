"""Build the Claude Code distribution from version-controlled plugin files."""

import argparse
import json
import re
import subprocess
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ".github/skills/"
MANIFEST = PLUGIN + ".claude-plugin/plugin.json"
PACKAGE_PATHS = (MANIFEST, PLUGIN + "make-video", "LICENSE")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def version(value):
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value):
        raise ValueError(f"Expected a stable MAJOR.MINOR.PATCH version, got {value!r}")
    return tuple(map(int, value.split(".")))


def check_increment(previous, current):
    new = version(current)
    if previous is None:
        if new != (1, 0, 0):
            raise ValueError("The first stable plugin release must be 1.0.0")
        return
    major, minor, patch = version(previous)
    if new not in {(major, minor, patch + 1), (major, minor + 1, 0), (major + 1, 0, 0)}:
        raise ValueError(
            f"Package changes from {previous} require one version bump; got {current}. "
            f"Use {major}.{minor}.{patch + 1} (patch), {major}.{minor + 1}.0 (minor), "
            f"or {major + 1}.0.0 (major)."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="Require a version bump if packaged files differ from this Git revision")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    current = json.loads((ROOT / MANIFEST).read_text(encoding="utf-8"))["version"]
    try:
        if args.base is not None and git("diff", "--name-only", args.base, "--", *PACKAGE_PATHS):
            previous = None
            if git("ls-tree", "--name-only", args.base, "--", MANIFEST).strip():
                previous = json.loads(git("show", f"{args.base}:{MANIFEST}"))["version"]
            check_increment(previous, current)
        else:
            version(current)
    except ValueError as error:
        parser.exit(1, f"{MANIFEST}: {error}\n")

    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"video-{current}.zip"
    files = git("ls-files", "-z", "--", *PACKAGE_PATHS).split("\0")
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as archive:
        for path in filter(None, files):
            archive.write(ROOT / path, path.removeprefix(PLUGIN))
    print(target)


if __name__ == "__main__":
    main()
