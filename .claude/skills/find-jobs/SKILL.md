---
name: find-jobs
description: Set up or tune a job search with job-scout (titles, skills, locations, companies), show the owner every outgoing request for approval, run the search, and summarize the best new leads.
---

# /find-jobs: search for jobs that fit the owner

Owner's input: $ARGUMENTS

Follow job-scout's `AGENTS.md` (in a resume-builder workspace: `job-scout/AGENTS.md`, plus the workspace's own `AGENTS.md`). Run
every command from the workspace root as `scripts/jobs …`.

1. **Where things stand:** `scripts/jobs doctor`. It shows the workspace, whether a profile exists, the credentials, and whether
   settings are private (`local/jobs/`, the default) or tracked (`jobs/`).
2. **Settings.** If there's no `search.yaml`, run `scripts/jobs init` (add `--location` for places the owner named). With a
   profile, titles and skills come prefilled. Then tune `search.yaml` with the owner, asking only what you can't infer:
   - titles they want (not only past titles), locations or remote, minimum salary, clearance held, dealbreakers, excluded titles;
   - skills: weight the ones that matter most (`{"term": 2}`); add aliases for acronyms (`rf: ["radio frequency"]`);
   - `keywords` are **sent** to keyword sources (USAJOBS, Adzuna). Keep them to job titles and skills: never the owner's name,
     employer, program names, or anything personal.
3. **Companies.** Suggest companies that hire for these roles. Use public company names only, and suggest, never assume. For each
   one the owner accepts, run `scripts/jobs company add "Name"`; if no board is found, say so (some companies use systems
   job-scout can't read).
4. **Plan, then approval.** Run `scripts/jobs plan` and show the owner the request list (sources, keywords, boards). If anything
   is BLOCKED, explain which private term it contains and change the keyword; don't add `allow_terms` unless the owner asks for
   that exact term. Approve **only after the owner says yes**: `scripts/jobs plan --approve`.
5. **Search:** `scripts/jobs search`. If a host is refused by the network (cloud sessions), name the host and stop; don't work
   around it.
6. **Report** the top new leads (`scripts/jobs list --limit 10`): score, title, company, location, salary, the evidence (matched
   titles, terms, facts), and anything missing. Point out filters that removed many postings (from the search summary), so the
   owner can loosen them. Offer `/triage` for a closer look, and `scripts/resume new --lead <lead>` (with resume-builder) for
   any they want to apply to.

Never commit leads or settings unless the owner ran `scripts/jobs track` and the repo is private.
