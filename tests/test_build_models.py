import csv
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from PIL import Image
from tools.build_models import build_sprite, build_samples


class SpriteTests(unittest.TestCase):
    def setUp(self):
        self.photo = Image.new("RGB", (4, 3), (120, 45, 99))
        self.mask = Image.new("L", (4, 3))
        self.mask.putdata([0, 1, 2, 4, 0, 5, 1, 3, 0, 0, 0, 0])

    def test_exact_texture_and_alpha(self):
        sprite, meta = build_sprite(self.photo, self.mask, 1)
        self.assertEqual(sprite.size, (4, 4))
        self.assertEqual(meta["cell_pixels"], 4)
        self.assertEqual(meta["nucleus_pixels"], 1)
        self.assertEqual(sprite.getpixel((1, 1)), (120, 45, 99, 255))
        self.assertEqual(sprite.getpixel((0, 0)), (0, 0, 0, 0))
        self.assertEqual(sprite.getchannel("A").histogram()[255], 4)

    def test_indexed_palette_not_luminance(self):
        mask = self.mask.convert("P")
        mask.putpalette([255 - (i // 3) for i in range(768)])
        a, meta = build_sprite(self.photo, mask)
        self.assertEqual(meta["cell_pixels"], 4)

    def test_reject_size_mismatch(self):
        with self.assertRaises(ValueError):
            build_sprite(self.photo, Image.new("L", (2, 2)))

    def test_reject_bad_labels(self):
        self.mask.putpixel((0, 0), 255)
        with self.assertRaises(ValueError):
            build_sprite(self.photo, self.mask)

    def test_reject_missing_nucleus(self):
        with self.assertRaises(ValueError):
            build_sprite(self.photo, Image.new("L", self.photo.size, 1))

    def test_archive_to_sprite_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "data.tar"
            with tarfile.open(archive, "w") as tar:
                for image, name, fmt in (
                    (self.photo, "SNE_example.jpg", "JPEG"),
                    (self.mask, "SNE_example_mask.png", "PNG"),
                ):
                    buf = io.BytesIO()
                    image.save(buf, format=fmt)
                    raw = buf.getvalue()
                    entry = tarfile.TarInfo("pbcseg_final_v1/" + name)
                    entry.size = len(raw)
                    tar.addfile(entry, io.BytesIO(raw))
            attributes = root / "attributes.csv"
            attributes.write_text(
                "img_name,label,nucleus_shape\nSNE_example.jpg,Neutrophil,segmented\n"
            )
            out = root / "models"
            manifest = build_samples(archive, attributes, out, 1)
            self.assertEqual(len(manifest["samples"]), 1)
            self.assertTrue((out / "SNE_example_sprite.png").is_file())
            self.assertEqual(
                json.loads((out / "manifest.json").read_text())["samples"][0][
                    "cell_pixels"
                ],
                4,
            )
            self.assertTrue((out / "ATTRIBUTION.txt").is_file())


if __name__ == "__main__":
    unittest.main()
