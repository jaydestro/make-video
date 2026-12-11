#!/usr/bin/env python3
"""Build the Microsoft 365 Copilot app package and personal skill ZIP."""

import argparse
import json
import re
import subprocess
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".github/skills/make-video"
SOURCE = ROOT / "m365"
PLUGIN_MANIFEST = ROOT / ".github/skills/.claude-plugin/plugin.json"
SAFE_NAME = re.compile(r"^[A-Za-z0-9._ !-]+$")
RESERVED = {f"{name}{suffix}" for name in ("CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))) for suffix in ("", ".TXT")}


def skill_files(skill=SKILL):
    tracked = subprocess.check_output(["git", "ls-files", "-z", "--", "."], cwd=skill, text=True)
    files = [Path(name) for name in tracked.split("\0") if name]
    for relative in files:
        path = skill / relative
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"expected a regular skill file: {relative}")
    return files


def frontmatter():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md is missing YAML front matter")
    block = text.split("---", 2)[1]
    found = {}
    for line in block.splitlines():
        if not line.strip() or line.startswith(" "):
            continue
        key, _, value = line.partition(":")
        found[key.strip()] = value.strip().strip("\"'")
    return found, text


def validate(manifest, files):
    errors = []
    version = json.loads(PLUGIN_MANIFEST.read_text(encoding="utf-8"))["version"]
    if manifest.get("version") != version:
        errors.append(f"m365/manifest.json version {manifest.get('version')!r} must match plugin {version}")
    if manifest.get("manifestVersion") != "1.29":
        errors.append("manifestVersion must be 1.29")
    skills = manifest.get("agentSkills")
    if skills != [{"folder": "skills/make-video"}]:
        errors.append("agentSkills must reference skills/make-video only")
    meta, body = frontmatter()
    if meta.get("name") != "make-video":
        errors.append("SKILL.md name must be make-video so it matches the package folder")
    description = meta.get("description", "")
    if not 1 <= len(description) <= 1024:
        errors.append("SKILL.md description must be 1-1024 characters")
    if len(body) > 30000:
        errors.append("SKILL.md is longer than the Copilot Chat authoring recommendation")
    short = manifest["description"]["short"]
    full = manifest["description"]["full"]
    if len(short) > 80 or len(full) > 4000 or len(manifest["name"]["short"]) > 30:
        errors.append("app name or description exceeds the manifest limits")
    companions = [path for path in files if path.name != "SKILL.md"]
    for path in files:
        text = path.as_posix()
        if ".." in path.parts or "\\" in text or "\0" in text or any(part.startswith(".") for part in path.parts):
            errors.append(f"unsafe skill path: {text}")
        if not SAFE_NAME.fullmatch(path.name) or path.stem.upper() in RESERVED or path.name.upper() in RESERVED:
            errors.append(f"unsafe skill filename: {path.name}")
        if (SKILL / path).stat().st_size > 5_000_000:
            errors.append(f"companion exceeds 5 MB: {text}")
    if sum((SKILL / path).stat().st_size for path in companions) > 10_000_000:
        errors.append("skill companions exceed 10 MB")
    for icon, size in (("color.png", (192, 192)), ("outline.png", (32, 32))):
        data = (SOURCE / icon).read_bytes()
        if data[12:16] != b"IHDR":
            errors.append(f"{icon} is not a PNG")
            continue
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if (width, height) != size:
            errors.append(f"{icon} must be {size[0]}x{size[1]}, got {width}x{height}")
    if errors:
        raise SystemExit("\n".join(errors))
    return companions


def write_zip(path, entries):
    if path.exists():
        raise SystemExit(f"refusing to overwrite {path}")
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as archive:
        for name, source in entries:
            archive.write(source, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((SOURCE / "manifest.json").read_text(encoding="utf-8"))
    files = skill_files()
    if not any(path.as_posix() == "SKILL.md" for path in files):
        raise SystemExit("skill folder is missing SKILL.md")
    companions = validate(manifest, files)
    args.out.mkdir(parents=True, exist_ok=True)
    version = manifest["version"]
    app = args.out / f"make-video-m365-{version}.zip"
    personal = args.out / f"make-video-skill-{version}.zip"
    app_entries = [
        ("manifest.json", SOURCE / "manifest.json"),
        ("color.png", SOURCE / "color.png"),
        ("outline.png", SOURCE / "outline.png"),
    ]
    skill_entries = []
    for relative in files:
        source = SKILL / relative
        name = "LICENSE.txt" if relative == Path("LICENSE") else relative.as_posix()
        app_entries.append((f"skills/make-video/{name}", source))
        skill_entries.append((name, source))
    write_zip(app, app_entries)
    write_zip(personal, skill_entries)
    print(f"{app} ({len(companions)} companion files)")
    print(personal)


if __name__ == "__main__":
    main()
