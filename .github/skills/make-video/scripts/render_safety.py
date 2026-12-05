#!/usr/bin/env python3
"""Helpers for keeping text and local filenames out of ASS control syntax."""

import argparse
import json
from pathlib import Path
import re
import sys


def escape_ass_text(text):
    """Encode plain text for an ASS event, not for an override block."""
    # A word joiner prevents a literal backslash from starting an ASS escape.
    text = text.replace("\\", "\\\u2060").replace("{", r"\{").replace("}", r"\}")
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", r"\N")


def ass_filter_path(filename):
    """Build an ASS filter for a generated, simple local filename only."""
    if not isinstance(filename, str) or not re.fullmatch(
            r"[A-Za-z0-9_][A-Za-z0-9_-]*\.ass", filename, flags=re.ASCII):
        raise ValueError("ASS filename must be a simple generated local .ass basename")
    return f"ass=filename={filename}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path, help="UTF-8 JSON boundary corpus")
    args = parser.parse_args()
    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    result = {
        "escaped": [escape_ass_text(case["input"]) for case in corpus["texts"]],
        "ass_filters": {name: ass_filter_path(name) for name in corpus["safe_ass_filenames"]},
    }
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8") + b"\n")


if __name__ == "__main__":
    main()
