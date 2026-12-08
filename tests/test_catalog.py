import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from PIL import Image, ImageDraw
from tools.build_models import build_sprite, file_sha256
from tools.build_catalog import audit, build_catalog, CLASSES, Rejected


def fixture(color=(140, 80, 170)):
    photo = Image.new("RGB", (32, 32), color)
    mask = Image.new("L", photo.size)
    d = ImageDraw.Draw(mask)
    d.rectangle((4, 4, 27, 27), fill=1)
    d.rectangle((10, 10, 20, 20), fill=2)
    d.point((7, 7), fill=5)
    return photo, mask


def entry(tar, im, name, fmt):
    buf = io.BytesIO()
    im.save(buf, format=fmt)
    data = buf.getvalue()
    m = tarfile.TarInfo("pbcseg_final_v1/" + name)
    m.size = len(data)
    tar.addfile(m, io.BytesIO(data))


class CatalogTests(unittest.TestCase):
    def test_exact_rgba_audit(self):
        photo, mask = fixture()
        sprite, meta = build_sprite(photo, mask)
        q = audit(photo, mask, sprite, meta)
        self.assertEqual(q["verified_foreground_pixels"], 576)
        self.assertEqual(q["pixel_mismatches"], 0)
        self.assertEqual(q["expert_review"], "pending")

    def test_detect_rgb_change(self):
        photo, mask = fixture()
        sprite, meta = build_sprite(photo, mask)
        sprite.putpixel((5, 5), (0, 0, 0, 255))
        with self.assertRaisesRegex(Rejected, "rgba_pixel_mismatch"):
            audit(photo, mask, sprite, meta)

    def test_detect_transparent_padding_change(self):
        photo, mask = fixture()
        sprite, meta = build_sprite(photo, mask)
        sprite.putpixel((0, 0), (255, 0, 0, 0))
        with self.assertRaisesRegex(Rejected, "rgba_pixel_mismatch"):
            audit(photo, mask, sprite, meta)

    def test_border_rejected(self):
        photo, mask = fixture()
        mask.putpixel((0, 0), 1)
        sprite, meta = build_sprite(photo, mask)
        with self.assertRaisesRegex(Rejected, "foreground_touches_border"):
            audit(photo, mask, sprite, meta)

    def test_fragment_rejected(self):
        photo, mask = fixture()
        d = ImageDraw.Draw(mask)
        d.rectangle((1, 1, 2, 30), fill=1)
        sprite, meta = build_sprite(photo, mask)
        with self.assertRaisesRegex(Rejected, "fragmented_foreground"):
            audit(photo, mask, sprite, meta)

    def test_balanced_real_format_fixture_reproducibility(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "fixture.tar"
            csv = root / "attrs.csv"
            rows = ["img_name,label,nucleus_shape"]
            with tarfile.open(archive, "w") as tar:
                for i, k in enumerate(CLASSES):
                    for j in range(2):
                        photo, mask = fixture((80 + i * 20, 60 + j * 40, 160))
                        stem = f"{k}_{j}"
                        rows.append(f"{stem}.jpg,{k},test")
                        entry(tar, photo, stem + ".jpg", "JPEG")
                        entry(tar, mask, stem + "_mask.png", "PNG")
            csv.write_text("\n".join(rows), encoding="utf-8")
            one, two = root / "one", root / "two"
            report = build_catalog(archive, csv, one, 1)
            build_catalog(archive, csv, two, 1)
            self.assertEqual(report["accepted"], 5)
            self.assertEqual(report["classes"], {k: 1 for k in CLASSES})
            self.assertEqual(
                (one / "catalog.json").read_bytes(), (two / "catalog.json").read_bytes()
            )
            data = json.loads((one / "catalog.json").read_text())
            self.assertEqual(len(set(s["photo_sha256"] for s in data["samples"])), 5)
            for s in data["samples"]:
                self.assertEqual(file_sha256(one / s["sprite"]), s["sprite_sha256"])
                self.assertTrue((one / "review" / (s["cell_type"] + ".png")).is_file())

    def test_shortage_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with tarfile.open(root / "empty.tar", "w"):
                pass
            (root / "attrs.csv").write_text("img_name,label\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "accepted 0/1"):
                build_catalog(root / "empty.tar", root / "attrs.csv", root / "out", 1)
            self.assertFalse((root / "out" / "catalog.json").exists())
