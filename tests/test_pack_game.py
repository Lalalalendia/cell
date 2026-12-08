import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from tools.build_catalog import CLASSES
from tools.build_models import file_sha256
from tools.pack_game import package


class PackTests(unittest.TestCase):
    def fixture(self, root):
        source = root / "source"
        source.mkdir()
        samples = []
        for i, k in enumerate(CLASSES):
            id = k + "_1"
            paths = {
                key: source / (id + "_" + key + ".png")
                for key in ("photo", "mask", "sprite")
            }
            for path in paths.values():
                im = Image.new("RGBA", (12, 12), (30 + i * 20, 60, 90, 255))
                im.putpixel((0, 0), (0, 0, 0, 0))
                im.save(path)
            samples.append(
                {
                    "id": id,
                    "cell_type": k,
                    "annotation": {"label": k},
                    "qa": {"status": "technical_pass", "pixel_mismatches": 0},
                    "sprite_size_px": [12, 12],
                    "nucleus_area_fraction": 0.4,
                    **{key: path.name for key, path in paths.items()},
                    **{
                        key + "_sha256": file_sha256(path)
                        for key, path in paths.items()
                    },
                }
            )
        (source / "catalog.json").write_text(
            json.dumps(
                {
                    "schema": 1,
                    "kind": "cell-raster-catalog",
                    "sources": {},
                    "samples": samples,
                }
            ),
            encoding="utf-8",
        )
        (source / "ATTRIBUTION.txt").write_text("fixture", encoding="utf-8")
        return source

    def test_offline_pack_preserves_all_classes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = self.fixture(root)
            output = root / "out"
            result = package(src, output)
            self.assertEqual(result["count"], 5)
            data = json.loads(
                (output / "cell-catalog-data.js")
                .read_text()
                .split(" = ", 1)[1]
                .strip()
                .rstrip(";")
            )
            self.assertEqual(len(data["samples"]), 5)
            self.assertEqual(
                data["sourceCatalogSha256"], file_sha256(src / "catalog.json")
            )
            self.assertTrue(
                all(
                    s["dataUrl"].startswith("data:image/png;base64,")
                    for s in data["samples"]
                )
            )
            self.assertTrue((output / "index.html").is_file())
            self.assertTrue((output / "cell-camera.js").is_file())
            self.assertTrue((output / "ATTRIBUTION.txt").is_file())

    def test_tampered_source_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = self.fixture(root)
            (src / "neutrophil_1_sprite.png").write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "hash or path mismatch"):
                package(src, root / "out")
            self.assertFalse((root / "out" / "index.html").exists())
