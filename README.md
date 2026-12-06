# job-scout

Find **US job postings that fit you**, from the best public sources, without sending your personal data anywhere.
`job-scout` downloads public job boards and runs keyword searches, then filters and scores every posting **on your machine**
against your settings (and, if you have one, your [resume-builder](https://github.com/agjersy/resume-builder) profile).
Good matches are saved as **lead files** you can read, shortlist, dismiss, or turn into a tailored application.

- **Private by default.** Settings, leads, cache, and keys live in `local/jobs/`, which git ignores. Nothing about you is
  sent, except the search keywords you approve.
- **You see every request first.** `scripts/jobs plan` lists every request a search would make. New ones need your approval.
  Any keyword that contains a private term from your profile (your name, your employer, a code name) is blocked.
- **Explainable scores.** Each lead records the titles, skills, and profile facts it matched, and what it's missing.
- **On demand.** Nothing runs unless you run it. Scheduling is optional ([docs/SCHEDULING.md](docs/SCHEDULING.md)).
- **AI optional.** Claude Code skills `/find-jobs` (set up, approve, search, summarize) and `/triage` (fit notes that cite profile
  facts) sit on top of a deterministic CLI that works without them.
- **Works alone or with resume-builder.** Use it on its own with a short `search.yaml`, or next to the builder in your private
  resume repo, where it reads your profile and hands leads to `scripts/resume new --lead`.

## Quick start (standalone)

```bash
git clone https://github.com/agjersy/job-scout && cd job-scout
scripts/jobs init --location "Boston, MA" --location remote   # local/jobs/search.yaml + companies.yaml (private)
$EDITOR local/jobs/search.yaml                              # titles, skills, must-haves, dealbreakers, salary, clearance
scripts/jobs company add "Acme Robotics"                    # finds its Greenhouse, Lever, or Ashby board
scripts/jobs plan                                           # see exactly what will be sent
scripts/jobs plan --approve
scripts/jobs search                                         # fetch, filter, score → local/jobs/leads/
scripts/jobs list                                           # best first
scripts/jobs show acme && scripts/jobs shortlist acme       # or: dismiss, applied
```

Needs Python 3.10+ and PyYAML (`pip install pyyaml`). Try it offline first, with the fictional demo:

```bash
export JOBSCOUT_FIXTURES=$PWD/tests/fixtures JOBSCOUT_TODAY=2026-12-01 JOBSCOUT_USAJOBS_KEY=demo JOBSCOUT_USAJOBS_EMAIL=demo@example.com
scripts/jobs --home examples/demo plan --approve && scripts/jobs --home examples/demo search
```

## With resume-builder (recommended for a private resume repo)

Add job-scout as a second submodule next to the builder, in your **private** data repo:

```bash
git submodule add https://github.com/agjersy/job-scout job-scout
builder/scripts/resume workspace init --with job-scout     # adds the scripts/jobs wrapper and the job skills
scripts/jobs init                                          # prefilled from profile/ (titles, skills); nothing is sent
```

From then on, job-scout reads `profile/` and `local/profile/`, scores postings against your skills and records **matched fact
ids**, and blocks any keyword containing a private term from your profile. `scripts/resume new --lead <lead>` turns a lead into an
application folder. Leads stay private in `local/jobs/` unless you run `scripts/jobs track`, which moves them to `jobs/` so
they're versioned with the rest of your private repo (`untrack` reverses it).

## Sources (US)

| Source | What | Key |
|---|---|---|
| USAJOBS | every US federal job, keyword search | free API key ([docs/SOURCES.md](docs/SOURCES.md)) |
| Adzuna | US job aggregator (many boards), keyword search | free app id + key |
| Greenhouse | company job boards | none |
| Lever | company job boards | none |
| Ashby | company job boards | none |
| Hacker News "Who is hiring?" | the monthly thread (tech, startups); off by default | none |
| Remotive | remote jobs (a small sample per call); off by default | none |

Board sources download a company's whole board, so the only thing they reveal is which company you looked at. Details,
limits, and the sources that are deliberately left out are in [docs/SOURCES.md](docs/SOURCES.md).

## Commands

```
scripts/jobs init [--location L] [--blank]   create search.yaml + companies.yaml (prefilled from a profile if present)
scripts/jobs plan [--approve]                every outgoing request; approve the new ones
scripts/jobs search [--source S] [--refresh] fetch (24 h cache), filter, score, write leads
scripts/jobs list [--all] [--status S] [--min-score N]
scripts/jobs show | shortlist | dismiss | applied LEAD [--note TEXT]
scripts/jobs company add "Name" [--greenhouse S] [--lever S] [--ashby S]   |   company list
scripts/jobs add --url U --company C --title T [--file posting.txt]   a posting you found yourself
scripts/jobs digest [--since 7d] [--save]    Markdown summary: new, shortlisted, recently applied
scripts/jobs triage LEAD --fit strong|possible|weak --note "…" [--fact ID] [--gap "…"]   a fit note that survives refreshes
scripts/jobs doctor [--live]                 settings, credentials, and a smoke test of each source
scripts/jobs track | untrack                 move settings and leads between local/jobs/ and jobs/
# any command: --home DIR (or JOBSCOUT_HOME) to use another workspace
```

LEAD is a lead file, its id, or any unique part of its file name, company, or title.

## How scoring works

Postings are first **filtered**: US only, your locations or remote, age, minimum salary, the clearance you hold, dealbreakers,
excluded titles. The rest are **scored** from 0 to 100: title fit (40), skills (35, weighted, from `search.yaml` plus your profile's
skills), must-haves (15), nice-to-haves (5), location (5). Parts you leave empty are dropped from the scale, and holding a
clearance the posting asks for adds 5. Leads below `min_score` aren't saved. The scoring is deterministic: no AI, no network.

## Files

```
search.yaml, companies.yaml   your settings          docs/LEADS.md     lead file format (the contract with resume-builder)
leads/*.md                    one file per posting   docs/SOURCES.md   sources, keys, limits
(all in local/jobs/, or jobs/ when tracked)          AGENTS.md         instructions for AI agents
```

## License

MIT. Job postings belong to their publishers. job-scout uses only official public APIs, within their terms.
