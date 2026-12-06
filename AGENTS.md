# Instructions for AI agents (any harness)

job-scout finds US job postings that fit a person (the **owner**), from public APIs, and saves them as lead files. It's
deterministic and offline except for the requests the owner approved. AI agents help the owner tune the search and triage the leads.

## Non-negotiable rules

1. **Never send anything the owner didn't approve.** Don't run `scripts/jobs plan --approve` on the owner's behalf for new
   requests without showing them the plan and getting a yes. Never add keywords that describe the owner personally (name,
   employer, program names, clearance details, location history).
2. **Never weaken the privacy block.** Don't add `allow_terms` or edit denylists unless the owner asks for that exact term.
3. **Private stays private.** Leads, `search.yaml`, and everything in `local/` stay out of commits, PRs, and public repos.
   Commit `jobs/` only in the owner's private repo, and only if they ran `scripts/jobs track`.
4. **No scraping.** Use only the sources in `docs/SOURCES.md`. Postings found elsewhere go in by hand with `scripts/jobs add`.
5. **No invented fit.** A triage note may only cite the posting's own text and the owner's profile facts (by id). Gaps are
   stated plainly. Don't inflate a weak match.
6. **Keys** come from environment variables, `local/jobs/credentials.yaml`, or the cloud environment's network secrets.
   Never write a key or the registration email into a tracked file.

## Tools

```
scripts/jobs doctor                 # where everything is, credentials, source smoke test: start here
scripts/jobs init                   # search.yaml + companies.yaml (prefilled from a resume-builder profile)
scripts/jobs plan [--approve]       # outgoing requests (show them to the owner before approving)
scripts/jobs search                 # fetch, filter, score, write leads
scripts/jobs list | show | shortlist | dismiss | applied
scripts/jobs company add "Name"
scripts/jobs add --url … --company … --title … --file posting.txt
scripts/jobs triage LEAD --fit … --note … [--fact ID] [--gap …] --by <harness>   # fit notes cite the posting and fact ids only
scripts/jobs digest [--since 7d]
```

Claude Code skills: `/find-jobs` and `/triage` (in `.claude/skills/`; copied into a resume-builder workspace by
`workspace init --with job-scout`).

## Workspaces

Settings and leads live in the **workspace**: `--home`/`JOBSCOUT_HOME`, else the nearest folder up from the current directory
with `profile/`, `base/`, `jobs/search.yaml`, or `local/jobs/search.yaml`, else the repo that holds job-scout as a submodule, else
this repo. In a resume-builder workspace, that repo's own `AGENTS.md` applies too, and the builder's rules (no new facts,
guardrails, banned terms) apply to anything written from a lead.

## Developing job-scout

- Python 3.10+, PyYAML only. Tests: `python3 -m unittest discover -s tests -t .` (offline, recorded **fictional** fixtures).
- Every source module declares exactly what each request reveals (`Request.outgoing`); `plan` and the privacy block rely on it.
- No real people, companies' posting text, or personal data in fixtures, examples, or docs.
- Log changes in `CHANGELOG.md`.
