# Changelog

## 0.2.0 (2026-12-06): phase v1, with resume-builder
- Reads a resume-builder profile (`profile/` + `local/profile/`, schema 1 in resume-builder's `docs/PROFILE.md`): target titles
  and skills for `init` and scoring, approved facts matched by tag (`matched_facts` in each lead), private terms for the block.
- `track` / `untrack`: settings and leads move between `local/jobs/` (private, default) and `jobs/` (versioned in a private repo).
- Hand-off: resume-builder 2.2's `new --lead` and `sent` read and update lead files (`application`, `applied`).
- Adzuna source (US aggregator, keyword search; app id and key kept out of the cache, fixtures, and output).
- Sources may define `fetch()` for multi-step APIs.

## 0.1.0 (2026-12-06): phase v0, standalone
- CLI `scripts/jobs`: `init`, `plan [--approve]`, `search`, `list`, `show`, `shortlist`/`dismiss`/`applied`, `company add|list`,
  `add` (a posting found by hand), `doctor`, `track`/`untrack`.
- Sources: USAJOBS (key), Greenhouse, Lever, Ashby (public boards). One normalized posting format; US detection; yearly
  salaries; clearance detection.
- Deterministic filtering and scoring with evidence; dedupe across sources; lead files that keep status and notes across runs.
- Privacy: settings and leads private by default (`local/jobs/`); every outgoing request is previewed and approved; keywords
  containing private terms from the profile or denylists are blocked; keys only from the environment or `local/`.
- 24 h cache, polite pacing, offline fixture mode; fictional demo workspace; offline tests and CI.
