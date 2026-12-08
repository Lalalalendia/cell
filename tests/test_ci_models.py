import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.ci_models import inventory, seal, verify


class CacheTests(unittest.TestCase):
    def test_roundtrip_and_changed_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            model = root / "model.png"
            model.write_bytes(b"sample")
            with patch("tools.ci_models.validate_prepared") as validation:
                self.assertEqual(seal(root), 1)
                self.assertEqual(verify(root), 1)
                self.assertEqual(validation.call_count, 2)
                model.write_bytes(b"corrupt")
                with self.assertRaisesRegex(ValueError, "inventory mismatch"):
                    verify(root)

    def test_missing_and_extra_file(self):
        for extra in (False, True):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                model = root / "model.png"
                model.write_bytes(b"sample")
                with patch("tools.ci_models.validate_prepared"):
                    seal(root)
                    if extra:
                        (root / "unexpected.png").write_bytes(b"extra")
                    else:
                        model.unlink()
                    with self.assertRaisesRegex(ValueError, "inventory mismatch"):
                        verify(root)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "link").symlink_to("/tmp")
            with self.assertRaisesRegex(ValueError, "symlink"):
                inventory(root)

    def test_wrong_schema_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "inventory.json").write_text(json.dumps({"schema": 2, "files": {}}))
            with self.assertRaisesRegex(ValueError, "inventory mismatch"):
                verify(root)

    def test_invalid_prepared_output_is_not_sealed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with patch(
                "tools.ci_models.validate_prepared", side_effect=ValueError("snapshot")
            ):
                with self.assertRaisesRegex(ValueError, "snapshot"):
                    seal(root)
            self.assertFalse((root / "inventory.json").exists())
