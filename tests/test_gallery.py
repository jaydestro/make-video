import hashlib
import re
import unittest
import wave
from pathlib import Path


class ShippedVoiceGallery(unittest.TestCase):
    def test_readme_offers_six_distinct_playable_local_samples(self):
        root = Path(__file__).resolve().parents[1]
        readme = (root / "README.md").read_text(encoding="utf-8")
        files = re.findall(r"\]\((examples/voices/[^)?]+\.wav)(?:\?raw=true)?\)", readme)
        self.assertEqual(len(files), 6)
        fingerprints = set()
        for name in files:
            with self.subTest(sample=name), wave.open(str(root / name), "rb") as wav:
                seconds = wav.getnframes() / wav.getframerate()
                self.assertGreater(seconds, 1)
                self.assertLess(seconds, 10)
                pcm = wav.readframes(wav.getnframes())
                self.assertGreater(len(set(pcm)), 32, "empty or silent example")
                fingerprints.add(hashlib.sha256(pcm).digest())
        self.assertEqual(len(fingerprints), 6, "duplicate samples in the gallery")
