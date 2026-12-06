# job-scout: Claude Code

@AGENTS.md

- Start with `scripts/jobs doctor`. Show the owner `scripts/jobs plan` output and get a yes before `--approve`.
- In a cloud session, a source host may be blocked by the environment's network policy: say which host, and propose adding it
  (data.usajobs.gov, api.adzuna.com, boards-api.greenhouse.io, api.lever.co, api.ashbyhq.com).
- Commit prefixes: `sources: …`, `scoring: …`, `cli: …`, `docs: …`, `tests: …`.
