from __future__ import annotations

import unittest
from pathlib import Path

from app.model import PlateRecognizer
from app.utils import decode_image


SAMPLES = [
    ("samples/example.jpg", "03두2902"),
    ("samples/example2.jpg", "30무7575"),
]


class PlateRecognitionSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recognizer = PlateRecognizer()

    def test_samples_match_expected_plate(self):
        for rel_path, expected_plate in SAMPLES:
            with self.subTest(image=rel_path):
                img_path = Path(rel_path)
                self.assertTrue(img_path.exists(), f"missing sample image: {img_path}")
                data = img_path.read_bytes()
                rgb = decode_image(data)
                h, w = rgb.shape[:2]

                result = self.recognizer.predict(data)
                self.assertEqual(
                    expected_plate,
                    result["plate"],
                    f"plate mismatch for {rel_path}",
                )

                x1, y1, x2, y2 = result["bbox"]
                self.assertLess(x1, x2, "bbox has non-positive width")
                self.assertLess(y1, y2, "bbox has non-positive height")
                self.assertGreaterEqual(x1, 0)
                self.assertGreaterEqual(y1, 0)
                self.assertLessEqual(x2, w)
                self.assertLessEqual(y2, h)


if __name__ == "__main__":
    unittest.main()
