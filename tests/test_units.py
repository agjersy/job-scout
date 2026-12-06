"""Unit tests: text helpers, source parsers (on recorded fixtures), scoring, privacy. Offline; run `python3 -m unittest`."""
import datetime as dt
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jobscout import text  # noqa: E402
from jobscout.config import DEFAULTS  # noqa: E402
from jobscout.http import fixture_name  # noqa: E402
from jobscout.model import Posting, Request  # noqa: E402
from jobscout.privacy import blocked  # noqa: E402
from jobscout.score import evaluate, location_fit, title_fit  # noqa: E402
from jobscout.sources import ALL  # noqa: E402

FX = ROOT / "tests" / "fixtures"


def fixture(url):
    return json.loads((FX / fixture_name(url)).read_text())


def cfg(**kw):
    c = {**DEFAULTS, **kw}
    c["skills"] = [(s, 1.0) if isinstance(s, str) else s for s in c.get("skills") or []]
    c["keywords"] = c.get("keywords") or c.get("titles") or []
    return c


class TextTests(unittest.TestCase):
    def test_us_locations(self):
        for loc, want in [("Columbus, OH", True), ("Remote - United States", True), ("Boston, Massachusetts", True),
                          ("Toronto, Canada", False), ("London, UK", False), ("Zürich, CH", False), ("Remote", None),
                          ("North America", None)]:
            self.assertEqual(text.is_us_location(loc), want, loc)
        self.assertEqual(text.states_in("Washington, DC"), {"DC"})
        self.assertEqual(text.states_in("Seattle, WA | Austin, Texas"), {"WA", "TX"})

    def test_salary(self):
        self.assertEqual(text.salary_from_text("Salary range: $95,000 - $120,000 per year."), (95000, 120000))
        self.assertEqual(text.salary_from_text("$150K–$190K"), (150000, 190000))
        self.assertEqual(text.salary_from_text("$45 - $60 per hour"), (93600, 124800))
        self.assertEqual(text.salary_from_text("$5 - $10 off lunch"), (None, None))

    def test_clearance(self):
        self.assertEqual(text.detect_clearance("active TS/SCI required"), "ts_sci")
        self.assertEqual(text.detect_clearance("Requires an active Secret clearance"), "secret")
        self.assertEqual(text.detect_clearance("no clearance needed"), "none")
        self.assertGreater(text.clearance_rank("top_secret"), text.clearance_rank("secret"))

    def test_terms(self):
        n = text.norm("Phased-array radar, C++, CI/CD; surfing")
        self.assertTrue(text.has_term(n, "phased array"))
        self.assertTrue(text.has_term(n, "C++"))
        self.assertTrue(text.has_term(n, "ci/cd"))
        self.assertFalse(text.has_term(n, "rf"))
        self.assertTrue(text.has_term(text.norm("radio frequency design"), "rf", {"rf": ["radio frequency"]}))


class SourceTests(unittest.TestCase):
    def test_greenhouse(self):
        r = Request("greenhouse", "", {"board": "northwind"}, "Northwind Freight")
        ps = ALL["greenhouse"].parse(r, fixture("https://boards-api.greenhouse.io/v1/boards/northwind/jobs?content=true"))
        self.assertEqual(len(ps), 4)
        p = ps[0]
        self.assertEqual((p.title, p.location, p.us, p.posted), ("Operations Manager", "Columbus, OH", True, "2026-11-20"))
        self.assertEqual((p.salary_min, p.salary_max), (95000, 120000))
        self.assertIn("lean process improvement", p.description)
        self.assertNotIn("<", p.description)
        self.assertFalse(ps[2].us)                      # Toronto
        self.assertTrue(ps[1].remote)

    def test_lever(self):
        r = Request("lever", "", {"board": "contoso"}, "Contoso Supply")
        ps = ALL["lever"].parse(r, fixture("https://api.lever.co/v0/postings/contoso?mode=json"))
        self.assertEqual(len(ps), 3)
        self.assertEqual((ps[0].salary_min, ps[0].salary_max, ps[0].posted), (90000, 115000, "2026-11-25"))
        self.assertIn("Improve pick accuracy", ps[0].description)
        self.assertEqual(ps[2].clearance, "secret")

    def test_ashby(self):
        r = Request("ashby", "", {"board": "fabrikam"}, "Fabrikam Goods")
        ps = ALL["ashby"].parse(r, fixture("https://api.ashbyhq.com/posting-api/job-board/fabrikam?includeCompensation=true"))
        self.assertEqual(len(ps), 2)
        self.assertEqual((ps[0].remote, ps[0].us, ps[0].salary_min, ps[0].salary_max), (True, True, 105000, 130000))

    def test_usajobs(self):
        c = cfg(titles=["Operations Manager"], max_age_days=30)
        reqs = list(ALL["usajobs"].requests(c, [], {"usajobs_key": "k", "usajobs_email": "e@example.com"}))
        self.assertEqual(reqs[0].outgoing, {"keyword": "Operations Manager"})
        self.assertEqual(reqs[0].headers["Authorization-Key"], "k")
        self.assertEqual(list(ALL["usajobs"].requests(c, [], {}))[0].headers, {})      # no key: no headers (plan marks it)
        ps = ALL["usajobs"].parse(reqs[0], fixture(reqs[0].url))
        self.assertEqual(len(ps), 1)
        p = ps[0]
        self.assertEqual((p.us, p.salary_min, p.salary_max, p.clearance), (True, 98000, 127000, "none"))
        self.assertIn("Supervise staff", p.description)
        from jobscout.sources.usajobs import _clearance
        for raw, want in [("Sensitive Compartmented Information", "ts_sci"), ("Top Secret", "top_secret"), ("Secret", "secret"),
                          ("Q Access Authorization", "top_secret"), ("Not Required", "none"), ("Other", "none")]:
            self.assertEqual(_clearance({"SecurityClearance": raw}, ""), want, raw)
        self.assertEqual(_clearance({"SecurityClearance": "Other"}, "must hold an active TS/SCI"), "ts_sci")


class HnRemotiveTests(unittest.TestCase):
    def test_hn(self):
        from jobscout.search import fetch
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"JOBSCOUT_FIXTURES": str(FX)}):
            ps = fetch(next(ALL["hn"].requests({}, [], {})))
        self.assertEqual(len(ps), 3)                                         # chatter and deleted comments are skipped
        a, b, c = ps
        self.assertEqual((a.company, a.title, a.us, a.salary_min), ("Tailspin Logistics", "Operations Manager", True, 100000))
        self.assertIn("Columbus, OH", a.location)
        self.assertEqual((b.title, b.remote, b.us), ("Senior Backend Engineer", True, True))
        self.assertEqual((c.title, c.us), ("(see posting)", False))
        self.assertEqual(a.url, "https://news.ycombinator.com/item?id=9100001")

    def test_remotive(self):
        r = next(ALL["remotive"].requests({}, [], {}))
        ps = ALL["remotive"].parse(r, fixture(r.url))
        self.assertEqual([p.us for p in ps], [True, False, None])
        self.assertEqual((ps[0].salary_min, ps[0].remote, ps[0].location), (110000, True, "Remote (USA)"))


class AdzunaAndSecretsTests(unittest.TestCase):
    def test_adzuna(self):
        c = cfg(titles=["Operations Manager"], locations=["Columbus, OH", "remote"], max_age_days=30)
        reqs = list(ALL["adzuna"].requests(c, [], {"adzuna_app_id": "ID123", "adzuna_app_key": "KEY456"}))
        self.assertEqual(len(reqs), 1)                                   # "remote" isn't sent as a place
        r = reqs[0]
        self.assertEqual(r.outgoing, {"keyword": "Operations Manager", "where": "Columbus, OH"})
        self.assertNotIn("KEY456", r.url + r.key + fixture_name(r.url))  # keys never in the URL, plan key, or file names
        self.assertEqual(r.secret_params, {"app_id": "ID123", "app_key": "KEY456"})
        ps = ALL["adzuna"].parse(r, fixture(r.url))
        self.assertEqual((ps[0].title, ps[0].us, ps[0].salary_min), ("Operations Manager - Distribution", True, 92000))
        self.assertIsNone(ps[1].salary_min)                              # predicted salaries are ignored

    def test_secret_params_not_cached(self):
        import os, tempfile
        from unittest import mock
        from jobscout import http
        body = json.dumps({"ok": 1}).encode()

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return body
        seen = {}

        def fake(req, timeout=0):
            seen["url"] = req.full_url
            return Resp()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(http, "CACHE", Path(d)), \
                mock.patch.dict(os.environ, {"JOBSCOUT_FIXTURES": ""}), mock.patch("urllib.request.urlopen", fake):
            self.assertEqual(http.get_json("https://h.example/plain"), {"ok": 1})             # no secrets: plain URL
            self.assertEqual(seen["url"], "https://h.example/plain")
            self.assertEqual(http.get_json("https://h.example/x?a=1", secret_params={"app_key": "S3CRET"}), {"ok": 1})
            self.assertIn("app_key=S3CRET", seen["url"])
            for f in Path(d).iterdir():
                self.assertNotIn("S3CRET", f.name + f.read_text())


def posting(**kw):
    base = dict(source="t", source_id="1", company="Acme", title="Operations Manager", url="u", location="Columbus, OH",
                us=True, posted="2026-11-25", description="lean methods, sql dashboards, vendor management, PMP")
    base.update(kw)
    return Posting(**base)


class ScoreTests(unittest.TestCase):
    today = dt.date(2026, 12, 1)

    def ev(self, p, **kw):
        return evaluate(p, cfg(**kw), today=self.today)

    def test_title_fit(self):
        self.assertEqual(title_fit("Senior Operations Manager", ["Operations Manager"])[0], 1.0)
        self.assertLess(title_fit("Operations Analyst", ["Operations Manager"])[0], 1.0)

    def test_filters(self):
        self.assertEqual(self.ev(posting(us=False)).reason, "outside the US")
        self.assertEqual(self.ev(posting(posted="2026-09-01"), max_age_days=30).reason, "too old")
        self.assertEqual(self.ev(posting(salary_max=70000), min_salary=80000).reason, "salary below minimum")
        self.assertIn("clearance", self.ev(posting(clearance="secret")).reason)
        self.assertTrue(self.ev(posting(clearance="secret"), clearance="ts_sci").keep)
        self.assertIn("dealbreaker", self.ev(posting(), dealbreakers=["sql"]).reason)
        self.assertIn("title", self.ev(posting(title="Operations Intern"), exclude_titles=["intern"]).reason)

    def test_locations(self):
        c = cfg(locations=["Columbus, OH", "remote"])
        self.assertEqual(location_fit(posting(), c), (True, "Columbus, OH"))
        self.assertEqual(location_fit(posting(location="Remote (US)", remote=True), c), (True, "remote"))
        self.assertEqual(location_fit(posting(location="Austin, TX"), c)[0], False)
        self.assertEqual(location_fit(posting(location="Cincinnati, Ohio"), cfg(locations=["OH"]))[0], True)
        self.assertEqual(location_fit(posting(location="Columbus, GA"), cfg(locations=["Columbus, OH"]))[0], False)
        self.assertEqual(location_fit(posting(remote=None), cfg(remote="only"))[0], False)

    def test_score_and_evidence(self):
        good = self.ev(posting(), titles=["Operations Manager"], skills=["lean", "sql", "vendor"], must_have=["pmp"])
        weak = self.ev(posting(title="Program Coordinator", description="filing"), titles=["Operations Manager"],
                       skills=["lean", "sql", "vendor"], must_have=["pmp"])
        self.assertGreater(good.score, 90)
        self.assertLess(weak.score, 30)
        self.assertEqual(sorted(good.terms), ["lean", "sql", "vendor"])
        self.assertEqual(weak.missing_must, ["pmp"])
        facts = [{"id": "f.lean", "tags": ["lean", "quality"]}, {"id": "f.none", "tags": ["cooking"]}]
        self.assertEqual(evaluate(posting(), cfg(titles=["x"]), facts=facts, today=self.today).facts, ["f.lean"])


class PrivacyTests(unittest.TestCase):
    def test_blocked(self):
        terms = {"Jordan Avery", "Jordan", "Brightwater Logistics", "bw"}
        self.assertEqual(blocked(["Operations Manager"], terms, []), [])
        self.assertTrue(blocked(["Brightwater Logistics operations"], terms, []))
        self.assertTrue(blocked(["jordan"], terms, []))
        self.assertEqual(blocked(["bwi airport"], terms, []), [])           # short ids match whole words only
        self.assertEqual(blocked(["Brightwater Logistics"], terms, ["Brightwater Logistics"]), [])


if __name__ == "__main__":
    unittest.main()
