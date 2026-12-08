import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from tools.build_catalog import CLASSES
from tools.build_models import file_sha256
from tools.pack_game import package, load_policy, ROOT


class PackTests(unittest.TestCase):
    def fixture(self, root, per_class=1):
        source = root / "source"
        source.mkdir()
        samples = []
        for i, k in enumerate(CLASSES):
            for j in range(per_class):
                id = k + "_" + str(j + 1)
                paths = {
                    key: source / (id + "_" + key + ".png")
                    for key in ("photo", "mask", "sprite")
                }
                for path in paths.values():
                    im = Image.new(
                        "RGBA", (12, 12), (30 + i * 20, 60 + j * 20, 90, 255)
                    )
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
            self.assertEqual(data["schema"], 2)
            for s in data["samples"]:
                self.assertNotIn("dataUrl", s)
                sprite = output / s["spritePath"]
                self.assertEqual(file_sha256(sprite), s["sha256"])
                self.assertEqual(sprite.stat().st_size, s["spriteBytes"])
                self.assertEqual(sprite.name, s["sha256"] + ".png")
                photo = output / s["photoPath"]
                self.assertEqual(file_sha256(photo), s["photoSha256"])
                self.assertEqual(photo.stat().st_size, s["photoBytes"])
                self.assertEqual([s["photoWidth"], s["photoHeight"]], [12, 12])
            self.assertEqual(len(list((output / "assets/models").rglob("*.png"))), 5)
            self.assertEqual(
                result["starter_bundle_bytes"],
                sum(p.stat().st_size for p in output.rglob("*") if p.is_file()),
            )
            self.assertLess(
                result["initial_runtime_bytes"], result["starter_bundle_bytes"]
            )
            self.assertEqual(
                result["texture_bytes"], sum(s["spriteBytes"] for s in data["samples"])
            )
            self.assertTrue((output / "index.html").is_file())
            self.assertTrue((output / "atlas.html").is_file())
            self.assertTrue((output / "reference.html").is_file())
            self.assertTrue((output / "atlas/reference.js").is_file())
            self.assertTrue((output / "atlas/reference.css").is_file())
            self.assertTrue((output / "atlas/quiz.js").is_file())
            self.assertEqual(
                result["photo_bytes"], sum(s["photoBytes"] for s in data["samples"])
            )
            self.assertEqual(
                sum(result["model_pack_bytes"].values()),
                result["texture_bytes"] + result["photo_bytes"],
            )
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

    def test_budget_failures_leave_no_partial_bundle(self):
        for key in ("textureBytes", "manifestBytes", "startupBytes", "assetPackBytes"):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                src = self.fixture(root)
                policy = load_policy(ROOT)
                if key == "textureBytes":
                    policy[key] = [1, 2]
                else:
                    policy["buildBudgets"][key] = [1, 2]
                with patch("tools.pack_game.load_policy", return_value=policy):
                    with self.assertRaisesRegex(ValueError, "exceeds hard limit"):
                        package(src, root / "out")
                self.assertFalse((root / "out").exists())

    def test_warning_is_not_blocking(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = self.fixture(root)
            policy = load_policy(ROOT)
            policy["textureBytes"] = [1, 512000]
            with patch("tools.pack_game.load_policy", return_value=policy):
                result = package(src, root / "out")
            self.assertEqual(len(result["warnings"]), 10)

    def test_pack_is_reproducible(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = self.fixture(root)
            a, b = root / "a", root / "b"
            self.assertEqual(package(src, a), package(src, b))
            inventory = lambda d: {
                p.relative_to(d).as_posix(): file_sha256(p)
                for p in d.rglob("*")
                if p.is_file()
            }
            self.assertEqual(inventory(a), inventory(b))

    def test_untrusted_specimen_id_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = self.fixture(root)
            path = src / "catalog.json"
            data = json.loads(path.read_text())
            data["samples"][0]["id"] = "../escape"
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "invalid specimen id"):
                package(src, root / "out")
            self.assertFalse((root / "out").exists())
