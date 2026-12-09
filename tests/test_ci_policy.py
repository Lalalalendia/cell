"""Check the workflow fan-out and hard execution budgets against policy."""

import json
from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class CiPolicyTests(unittest.TestCase):
    def setUp(self):
        self.budgets = json.loads((ROOT / "architecture/policy.json").read_text())[
            "ciBudgets"
        ]
        self.workflows = {
            p.name: yaml.load(p.read_text(), Loader=yaml.BaseLoader)
            for p in (ROOT / ".github/workflows").glob("*.yml")
        }

    def test_only_main_push_and_pr_run_ci(self):
        self.assertLessEqual(len(self.workflows), self.budgets["workflowMaximum"])
        self.assertEqual(set(self.workflows), {"ci.yml", "model-catalog.yml"})
        for workflow in self.workflows.values():
            self.assertEqual(workflow["on"]["push"]["branches"], ["main"])
            self.assertIn("pull_request", workflow["on"])
            self.assertEqual(workflow["concurrency"]["cancel-in-progress"], "true")
            self.assertEqual(len(workflow["jobs"]), 1)

    def test_download_install_and_job_limits(self):
        runs = [
            step.get("run", "")
            for workflow in self.workflows.values()
            for job in workflow["jobs"].values()
            for step in job["steps"]
        ]
        self.assertEqual(
            sum(run.count("curl --fail") for run in runs),
            2 * self.budgets["sourceDownloadsMaximum"],
        )
        self.assertEqual(
            sum(run.count("playwright install") for run in runs),
            self.budgets["chromiumInstallsMaximum"],
        )
        for name, key in (
            ("ci.yml", "unitP90Seconds"),
            ("model-catalog.yml", "integrationP90Seconds"),
        ):
            job = next(iter(self.workflows[name]["jobs"].values()))
            self.assertLessEqual(int(job["timeout-minutes"]) * 60, self.budgets[key][1])

    def test_exact_cache_key_and_no_fallback(self):
        steps = self.workflows["model-catalog.yml"]["jobs"]["integration"]["steps"]
        restore = next(s for s in steps if s.get("uses") == "actions/cache/restore@v4")
        self.assertNotIn("restore-keys", restore["with"])
        for part in (
            "tools/build_models.py",
            "tools/build_catalog.py",
            "tools/ci_models.py",
            "tools/catalog_profile.py",
            "tools/control_catalog.py",
            "pillow11.3.0",
            "2a1730ce3a772e34bd1089b1aec44597e75b94ab0d26fbe697cb1189a9155090",
            "5061872d1eaef209231895aac66a1af2a201019755ce9d64d9bcb80408f128cd",
        ):
            self.assertIn(part, restore["with"]["key"])
        self.assertTrue(
            any(
                "tools.ci_models" in s.get("run", "") and "verify" in s.get("run", "")
                for s in steps
            )
        )
