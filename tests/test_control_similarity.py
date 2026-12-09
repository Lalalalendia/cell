from pathlib import Path
import tempfile
import unittest
from hashlib import sha256

from PIL import Image, ImageDraw
from tools.control_similarity import compare, fingerprint, gradient_hash, pair


def row(identifier, bits=0, rgb=None):
    return {
        "id": identifier,
        "class": "neutrophil",
        "cohort": "candidate",
        "photo_sha256": sha256(identifier.encode()).hexdigest(),
        "rgb": rgb or identifier,
        "photo_hash": bits,
        "sprite_hash": bits,
    }


class SimilarityTests(unittest.TestCase):
    def test_hash_has_128_bits_and_is_deterministic(self):
        image = Image.new("L", (81, 80))
        ImageDraw.Draw(image).rectangle((12, 8, 39, 61), fill=220)
        value = gradient_hash(image)
        self.assertLess(value, 1 << 128)
        self.assertEqual(value, gradient_hash(image.convert("RGB")))
        self.assertNotEqual(
            value, gradient_hash(image.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
        )

    def test_flag_boundary_and_exact_decoded_pixels(self):
        a = row("a")
        self.assertTrue(pair(a, row("b", (1 << 20) - 1))["flagged"])
        self.assertFalse(pair(a, row("b", (1 << 21) - 1))["flagged"])
        result = pair(a, row("b", (1 << 128) - 1, rgb="a"))
        self.assertTrue(result["exact_rgb"])
        self.assertTrue(result["flagged"])

    def test_all_cross_and_internal_pairs_without_double_counting(self):
        a, b, c, d = [row(key) for key in "abcd"]
        report = compare([a, a, b], [c, d])
        self.assertEqual(report["previous"], 2)
        self.assertEqual(report["cross_pairs"], 4)
        self.assertEqual(report["candidate_pairs"], 1)
        self.assertEqual(len(report["pairs"]), 5)
        self.assertEqual(report["flagged_pairs"], 5)
        self.assertEqual(report["exact_rgb_pairs"], 0)

    def test_duplicate_and_conflicting_identity_rejected(self):
        a, b = row("a"), row("b")
        with self.assertRaisesRegex(ValueError, "candidate ID"):
            compare([a], [a])
        with self.assertRaisesRegex(ValueError, "photo SHA-256"):
            compare([a], [{**b, "photo_sha256": a["photo_sha256"]}])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            compare([a, {**a, "photo_sha256": "changed"}], [b])

    def test_lossless_reencoding_and_file_integrity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            image = Image.new("RGB", (32, 24), "white")
            ImageDraw.Draw(image).ellipse((4, 3, 25, 20), fill="purple")
            image.save(root / "a.png", compress_level=0)
            image.save(root / "b.png", compress_level=9)
            image.convert("RGBA").save(root / "sprite.png")

            def spec(identifier):
                photo = identifier + ".png"
                return {
                    "id": identifier,
                    "cell_type": "neutrophil",
                    "photo": photo,
                    "sprite": "sprite.png",
                    "photo_sha256": sha256((root / photo).read_bytes()).hexdigest(),
                    "sprite_sha256": sha256(
                        (root / "sprite.png").read_bytes()
                    ).hexdigest(),
                }

            a = fingerprint(root, spec("a"), "game")
            b = fingerprint(root, spec("b"), "candidate")
            self.assertNotEqual(a["photo_sha256"], b["photo_sha256"])
            self.assertTrue(pair(a, b)["exact_rgb"])
            self.assertEqual(pair(a, b)["photo_distance"], 0)
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                fingerprint(root, {**spec("a"), "photo_sha256": "invalid"}, "game")
