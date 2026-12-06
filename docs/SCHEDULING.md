# Running job-scout on a schedule (optional)

job-scout runs **on demand** by default: nothing happens unless you run `scripts/jobs search`. If you want a regular run, here
are two ways. Both reuse the requests you already approved, and neither sends anything new.

## Option 1: a Claude Code scheduled task

In a Claude Code cloud session on your private resume repo, ask Claude to create a weekly scheduled task with a prompt like:

> Run `scripts/jobs search`, then `scripts/jobs digest --since 7d --save`. Summarize the top 5 new leads with scores and
> missing requirements. Don't approve new requests, and don't commit anything.

- The session's environment must allow the source hosts: `data.usajobs.gov`, `api.adzuna.com`, `boards-api.greenhouse.io`,
  `api.lever.co`, `api.ashbyhq.com` (and `hn.algolia.com`, `remotive.com` if enabled).
- Keys: save the USAJOBS key as an environment network secret for `data.usajobs.gov` (header `Authorization-Key`). Adzuna keys
  must be environment variables of the session (the proxy can't fill query parameters).
- With private leads (the default), each run starts from a fresh container, so leads don't carry over between runs unless they're
  tracked. For history, run `scripts/jobs track` in your private repo and let the task commit `jobs/`.

## Option 2: GitHub Actions in your PRIVATE repo

Only for a **private** repository, and only after `scripts/jobs track` (settings, approvals, and leads in `jobs/`). Save keys as
repository secrets. Copy [`examples/jobs-weekly.yml`](examples/jobs-weekly.yml) to `.github/workflows/` in your private repo.
It runs every Monday, commits new leads and a digest to `jobs/`, and never approves new requests.

Never put this workflow in a public repository: your leads, settings, and digests would be published.
