import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from scripts import prereqs


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / ".github" / "skills" / "make-video" / "scripts" / "render_safety.py"
CORPUS = ROOT / "tests" / "fixtures" / "security" / "render-boundaries.json"
DATA = json.loads(CORPUS.read_text(encoding="utf-8"))
SPEC = importlib.util.spec_from_file_location("render_safety", HELPER)
render_safety = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(render_safety)


class RenderSafety(unittest.TestCase):
    def test_ass_text_corpus(self):
        for case in DATA["texts"]:
            with self.subTest(text=case["input"]):
                self.assertEqual(render_safety.escape_ass_text(case["input"]), case["expected"])

    def test_filter_filename_corpus(self):
        for name in DATA["safe_ass_filenames"]:
            with self.subTest(name=name):
                self.assertEqual(render_safety.ass_filter_path(name), f"ass=filename={name}")
        for name in DATA["unsafe_ass_filenames"] + [None, 42]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                render_safety.ass_filter_path(name)

    def test_cli_uses_same_corpus(self):
        output = subprocess.run([sys.executable, str(HELPER), str(CORPUS)],
                                check=True, capture_output=True)
        result = json.loads(output.stdout.decode("utf-8"))
        self.assertEqual(result["escaped"], [case["expected"] for case in DATA["texts"]])
        self.assertEqual(result["ass_filters"], {
            name: f"ass=filename={name}" for name in DATA["safe_ass_filenames"]
        })

    def test_prereqs_run_preserves_source_arguments_without_shell(self):
        for source in DATA["source_paths"]:
            with self.subTest(source=source), patch("scripts.prereqs.subprocess.run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = b"ok"
                args = ["ffmpeg", "-i", source, "-vf", render_safety.ass_filter_path("scenes.ass")]
                self.assertEqual(prereqs.run(args, cwd=ROOT), b"ok")
                positional, kwargs = run.call_args
                self.assertEqual(positional[0], args)
                self.assertFalse(kwargs.get("shell", False))
                self.assertNotIn(source, positional[0][-1])


if __name__ == "__main__":
    unittest.main()
