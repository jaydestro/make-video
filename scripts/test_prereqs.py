import struct
import tempfile
import unittest
from pathlib import Path

from prereqs import LOCAL, RATE, reserve, speech_bounds


class ProofTests(unittest.TestCase):
    def test_bounds_exclude_padding_and_preserve_inner_pause(self):
        samples = [0] * (RATE // 4) + ([1200] * 1600 + [0] * 1600) * 2
        bounds, peak = speech_bounds(struct.pack(f"<{len(samples)}h", *samples))
        self.assertEqual(bounds, (250, 550))
        self.assertLess(peak, 0)

    def test_reject_silence_and_clipping(self):
        for sample in (0, 32767):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                speech_bounds(struct.pack("<h", sample) * RATE)

    def test_reserve_skips_completed_and_partial_runs(self):
        LOCAL.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=LOCAL) as folder:
            root = Path(folder)
            (root / "completed" / "v3").mkdir(parents=True)
            (root / "assets" / "v4").mkdir(parents=True)
            first, final = reserve(root)
            second, _ = reserve(root)
            self.assertEqual((first.name, final.name, second.name), ("v5", "v5", "v6"))
            self.assertFalse(final.exists())


if __name__ == "__main__":
    unittest.main()
