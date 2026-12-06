"""End-to-end tests of scripts/jobs on a copy of the fictional demo, answered from recorded fixtures (no network)."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JOBS = str(ROOT / "scripts" / "jobs")


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ws = self.tmp / "ws"
        shutil.copytree(ROOT / "examples" / "demo", self.ws, ignore=shutil.ignore_patterns("leads", "local", "approved.yaml", "digests"))
        self.env = {**os.environ, "JOBSCOUT_FIXTURES": str(ROOT / "tests" / "fixtures"), "JOBSCOUT_TODAY": "2026-12-01",
                    "JOBSCOUT_USAJOBS_KEY": "test", "JOBSCOUT_USAJOBS_EMAIL": "test@example.com", "JOBSCOUT_HOME": str(self.ws)}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jobs(self, *args, ok=True, env=None):
        r = subprocess.run([JOBS, *args], capture_output=True, text=True, env=env or self.env, cwd=self.tmp)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def leads(self):
        return sorted(p.name for p in (self.ws / "jobs" / "leads").glob("*.md"))

    def test_approve_then_search(self):
        out = self.jobs("search")
        self.assertIn("not approved yet", out)
        self.assertFalse((self.ws / "jobs" / "leads").exists())
        self.assertIn("NEW", self.jobs("plan"))
        self.jobs("plan", "--approve")
        out = self.jobs("search")
        self.assertIn("4 new", out)
        self.assertEqual(len(self.leads()), 4)
        self.assertIn("0 new, 4 updated", self.jobs("search"))
        self.assertTrue((self.ws / "jobs" / "approved.yaml").exists())         # approvals live next to the settings

    def test_status_survives_search(self):
        self.jobs("plan", "--approve")
        self.jobs("search")
        self.jobs("dismiss", "northwind")
        self.jobs("shortlist", "fabrikam", "--note", "call recruiter")
        self.jobs("search")
        txt = next((self.ws / "jobs" / "leads").glob("*northwind*")).read_text()
        self.assertIn("status: dismissed", txt)
        fab = next((self.ws / "jobs" / "leads").glob("*fabrikam*")).read_text()
        self.assertIn("status: shortlisted", fab)
        self.assertIn("call recruiter", fab)
        self.assertNotIn("Northwind", self.jobs("list"))
        self.assertIn("Northwind", self.jobs("list", "--all"))

    def test_private_term_blocked(self):
        f = self.ws / "jobs" / "search.yaml"
        f.write_text(f.read_text().replace('keywords: []', 'keywords: ["Jordan Avery operations", "Operations Manager"]'))
        out = self.jobs("plan", "--approve")
        self.assertIn("BLOCK", out)
        self.assertIn("contains 'Jordan Avery'", out)
        approved = (self.ws / "jobs" / "approved.yaml").read_text()
        self.assertNotIn("Jordan", approved)

    def test_profile_facts_matched(self):
        self.jobs("plan", "--approve")
        self.jobs("search")
        txt = next((self.ws / "jobs" / "leads").glob("*northwind*")).read_text()
        self.assertIn("matched_facts:", txt)
        self.assertIn("bw.", txt)

    def test_digest_and_triage(self):
        self.jobs("plan", "--approve")
        self.jobs("search")
        self.jobs("triage", "northwind", "--fit", "strong", "--note", "Lean and WMS rollout match.", "--fact", "bw.wms-rollout",
                  "--by", "claude")
        self.jobs("shortlist", "northwind")
        self.jobs("search")                                              # a refresh keeps the triage
        out = self.jobs("digest", "--since", "2026-11-01")
        self.assertIn("## New", out)
        self.assertIn("## Shortlisted", out)
        self.assertIn("triage (strong): Lean and WMS rollout match.", out)
        self.jobs("digest", "--save")
        self.assertTrue((self.ws / "jobs" / "digests" / "2026-12-01.md").exists())

    def test_manual_add(self):
        p = self.tmp / "posting.txt"
        p.write_text("Operations Manager. Lean, SQL, vendor management. $100,000 - $120,000")
        out = self.jobs("add", "--url", "https://example.com/j/1", "--company", "Acme", "--title", "Operations Manager",
                        "--file", str(p))
        self.assertIn("new:", out)

    def test_standalone_private_by_default(self):
        ws = self.tmp / "plain"
        ws.mkdir()
        env = {**self.env, "JOBSCOUT_HOME": str(ws)}
        self.jobs("init", "--blank", env=env)
        self.assertTrue((ws / "local" / "jobs" / "search.yaml").exists())
        self.assertFalse((ws / "jobs").exists())

    def test_track_untrack(self):
        ws = self.tmp / "private-repo"
        (ws / "profile").mkdir(parents=True)
        env = {**self.env, "JOBSCOUT_HOME": str(ws)}
        self.jobs("init", "--blank", env=env)
        self.jobs("track", env=env)
        self.assertTrue((ws / "jobs" / "search.yaml").exists())
        self.jobs("untrack", env=env)
        self.assertTrue((ws / "local" / "jobs" / "search.yaml").exists())


if __name__ == "__main__":
    unittest.main()
