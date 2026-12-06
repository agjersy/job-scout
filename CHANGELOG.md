# Changelog

## 0.1.0 (2026-12-06): phase v0, standalone
- CLI `scripts/jobs`: `init`, `plan [--approve]`, `search`, `list`, `show`, `shortlist`/`dismiss`/`applied`, `company add|list`,
  `add` (a posting found by hand), `doctor`, `track`/`untrack`.
- Sources: USAJOBS (key), Greenhouse, Lever, Ashby (public boards). One normalized posting format; US detection; yearly
  salaries; clearance detection.
- Deterministic filtering and scoring with evidence; dedupe across sources; lead files that keep status and notes across runs.
- Privacy: settings and leads private by default (`local/jobs/`); every outgoing request is previewed and approved; keywords
  containing private terms from the profile or denylists are blocked; keys only from the environment or `local/`.
- 24 h cache, polite pacing, offline fixture mode; fictional demo workspace; offline tests and CI.
