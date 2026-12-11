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


class VideoBriefIssueTemplate(unittest.TestCase):
    def test_issue_template_starts_with_command_and_matches_reference(self):
        issue = (ROOT / ".github" / "ISSUE_TEMPLATE" / "make-video.md").read_text(encoding="utf-8")
        front, body = re.fullmatch(r"---\n(.*?)\n---\n(.*)", issue, re.S).groups()
        self.assertRegex(front, r"(?m)^name: \S")
        self.assertRegex(front, r"(?m)^about: \S")
        self.assertEqual(body.splitlines()[0], "/make-video")
        reference = (SKILL / "references" / "video-brief-template.md").read_text(encoding="utf-8")
        block = re.search(r"```text\n(.*?)```", reference, re.S).group(1)
        self.assertEqual(body.strip("\n"), block.strip("\n"),
                         "The issue template must match the brief in the skill reference")


class MusicStyles(unittest.TestCase):
    def test_style_ids_match_wherever_users_can_name_them(self):
        music = (SKILL / "references" / "music.md").read_text(encoding="utf-8")
        section = music.split("## Music styles", 1)[1].split("\n## ", 1)[0]
        tables = re.findall(r"((?:^\|.*\n)+)", section, re.M)
        self.assertEqual(len(tables), 2, "Expected a style table and a recipe table")
        ids = [re.findall(r"^\| `([a-z]+)` \|", table, re.M) for table in tables]
        self.assertTrue(ids[0])
        self.assertEqual(ids[0], ids[1], "Every style needs exactly one recipe, in the same order")
        intake = (SKILL / "references" / "intake.md").read_text(encoding="utf-8")
        yolo_row = re.search(r"^\| Music \| The agent .*$", intake, re.M).group(0)
        self.assertEqual(re.findall(r"`([a-z]+)`", yolo_row.split("music: <style>", 1)[1])[:len(ids[0])], ids[0])
        brief = (SKILL / "references" / "video-brief-template.md").read_text(encoding="utf-8")
        field = re.search(r"^Music \((.*)\):$", brief, re.M).group(1)
        self.assertEqual(re.findall(r"\b(" + "|".join(ids[0]) + r")\b", field), ids[0])


class SourceInspection(unittest.TestCase):
    def test_url_workflow_requires_type_specific_recovery_before_blocking(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        intake = (SKILL / "references" / "intake.md").read_text(encoding="utf-8")
        self.assertIn("references/intake.md#source-inspection-and-recovery", skill)
        section = intake.split("### Source inspection and recovery\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Required before `blocked-source`", section)
        for route in ("**Article or documentation:**", "**JavaScript app, gallery or link index:**",
                      "**Public GitHub repository or file:**", "**Image or other media:**"):
            self.assertIn(route, section)
        self.assertIn("Inspect the README", section)
        self.assertIn("available image/media-capable tool", section)
        self.assertIn("five additional relevant public resources", section)
        self.assertIn("same public-HTTPS, validated DNS/IP pinning", section)
        self.assertIn("Continue unattended when sufficient evidence is found", section)


class FirewallApproval(unittest.TestCase):
    def test_blocked_urls_need_owner_approval_and_no_bypass(self):
        readiness = (SKILL / "references" / "readiness.md").read_text(encoding="utf-8")
        section = readiness.split("### When a firewall blocks a required URL", 1)[1].split("\n#", 1)[0]
        for phrase in ("Only the repository owner can approve it",
                       "The agent never changes firewall settings itself",
                       "Don't work around the rule"):
            self.assertIn(phrase, section)
        for document in ("SKILL.md", "references/intake.md", "references/microsoft-service-icons.md"):
            self.assertIn("readiness.md#when-a-firewall-blocks-a-required-url",
                          (SKILL / document).read_text(encoding="utf-8"), document)
