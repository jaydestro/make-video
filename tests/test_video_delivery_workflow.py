import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/video-delivery.yml"
DELIVERY = ROOT / ".github/skills/make-video/references/delivery.md"


class VideoDeliveryWorkflow(unittest.TestCase):
    def test_pull_request_bundle_is_uploaded_and_reported(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        for required in (
            "pull_request:",
            "'artifacts/video-delivery.zip'",
            "'artifacts/video-delivery.json'",
            "pull-requests: write",
            "group: video-delivery-pr-${{ github.event.pull_request.number }}",
            "cancel-in-progress: true",
            "github.event.pull_request.head.repo.full_name == github.repository",
            "Detect the staged bundle",
            "steps.bundle.outputs.present == 'true'",
            "Both the video ZIP and its output summary must be present",
            "actions/upload-artifact@",
            "archive: false",
            "retention-days: 90",
            "steps.upload.outputs.artifact-url",
            "<!-- make-video-delivery-bundle -->",
            "import re",
            '"gh", "api"',
            "OUTPUT_DETAILS:",
        ):
            with self.subTest(required=required):
                self.assertIn(required, workflow)

    def test_delivery_instructions_use_direct_pr_comment_attachment(self):
        delivery = DELIVERY.read_text(encoding="utf-8")
        self.assertIn("attach the verified ZIP directly to a PR comment", delivery)
        self.assertIn("Do not commit the ZIP or output summary", delivery)
        self.assertIn("do not require or wait for `.github/workflows/video-delivery.yml`", delivery)
        self.assertIn("comparing its SHA-256 with the package manifest", delivery)
        self.assertNotIn("alternative staging command", delivery)

        skill = (ROOT / ".github/skills/make-video/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("attach it directly to a PR comment", skill)
        self.assertIn("Do not commit the ZIP to the repository or require the video-delivery Actions workflow", skill)


if __name__ == "__main__":
    unittest.main()
