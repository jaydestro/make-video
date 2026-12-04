import json
from pathlib import Path
import re
import subprocess
import unittest
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".github" / "skills" / "make-video"
MOONSHIFT = ROOT / "examples" / "moonshift"

# Inline destinations and reference definitions; labels and optional titles
# aren't paths. Angle brackets allow filenames containing spaces.
DESTINATION = r"(?:<([^>\n]+)>|([^\s)]+))"
LINK = re.compile(r"(?:\]\(\s*|^ {0,3}\[[^\]\n]+\]:[ \t]*)" + DESTINATION, re.M)


def local_path(document, href):
    url = urlsplit(href)
    if url.scheme or url.netloc or not url.path:
        return None
    return (document.parent / unquote(url.path)).resolve()


class ShippedDocumentation(unittest.TestCase):
    def test_getting_started_links(self):
        for doc in [ROOT / "README.md", ROOT / "CHANGELOG.md", *(ROOT / "docs").rglob("*.md")]:
            for match in LINK.finditer(doc.read_text(encoding="utf-8")):
                href = match[1] or match[2]
                url = urlsplit(href)
                if url.scheme or url.netloc:
                    continue
                target = local_path(doc, href) or doc
                with self.subTest(document=doc.name, href=href):
                    self.assertTrue(target.exists(), f"Missing documentation target: {target}")
                    if url.fragment and target.suffix == ".md":
                        headings = re.findall(r"^#{1,6}\s+(.+)$", target.read_text(encoding="utf-8"), re.M)
                        anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                        self.assertIn(unquote(url.fragment), anchors)

    def test_installed_skill_file_links_resolve_inside_bundle(self):
        references = sorted((SKILL / "references").rglob("*.md"))
        self.assertTrue(references, "Missing bundled reference docs")
        for doc in [SKILL / "SKILL.md", *references]:
            for match in LINK.finditer(doc.read_text(encoding="utf-8")):
                href = match[1] or match[2]
                target = local_path(doc, href)
                if target is not None:
                    with self.subTest(document=doc.relative_to(SKILL), href=href):
                        self.assertTrue(target.is_relative_to(SKILL), "Link escapes installed skill")
                        self.assertTrue(target.is_file(), f"Missing file: {target}")

    def test_readme_moonshift_preview_links_to_playable_export(self):
        doc = ROOT / "README.md"
        readme = doc.read_text(encoding="utf-8")
        previews = re.findall(r"\[!\[[^\]\n]*\]\(([^)\s]+)\)\]\(([^)\s]+)\)", readme)
        for image, href in previews:
            gif = local_path(doc, image)
            if gif is None or not gif.is_relative_to(MOONSHIFT) or gif.suffix.lower() != ".gif":
                continue
            export = local_path(doc, href)
            self.assertIsNotNone(export, "The preview must open a local Moonshift export")
            self.assertTrue(export.is_relative_to(MOONSHIFT) and export.suffix.lower() == ".mp4", href)
            watch_links = re.findall(r"(?<!!)\[[^\[\]\n]+\]\(([^)\s]+)\)", readme)
            self.assertIn(export, [local_path(doc, link) for link in watch_links],
                          "The README must also offer a text link to the same export")
            streams = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                "-show_entries", "stream=codec_name,nb_read_frames", "-of", "json", str(gif),
            ]))["streams"]
            self.assertEqual(streams[0]["codec_name"], "gif")
            self.assertGreater(int(streams[0]["nb_read_frames"]), 1, "Preview is not animated")
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-abort_on", "empty_output_stream",
                "-f", "mp4", "-i", str(export), "-map", "0:V:0", "-map", "0:a:0", "-f", "null", "-",
            ], check=True)
            return
        self.fail("README has no clickable Moonshift GIF preview")
