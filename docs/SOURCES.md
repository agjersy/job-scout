# Sources

job-scout uses only **official, public APIs**, within their terms, with a 24-hour cache, about two requests per second per
host at most, and a User-Agent that names the tool.

## USAJOBS (US federal jobs)

- API: `https://data.usajobs.gov/api/search` ([reference](https://developer.usajobs.gov/api-reference/get-api-search)).
- **Key:** free. Request one at <https://developer.usajobs.gov/apirequest/>. The API requires two headers on every request:
  `Authorization-Key` (your key) and `User-Agent` (the email you registered with). Give job-scout both, never in a tracked file:
  - environment variables `JOBSCOUT_USAJOBS_KEY` and `JOBSCOUT_USAJOBS_EMAIL`, or
  - `local/jobs/credentials.yaml` (git-ignored):
    ```yaml
    usajobs_key: "…"
    usajobs_email: "you@example.com"
    ```
  - In a Claude Code cloud session, save the key as a network secret for `data.usajobs.gov` with header **`Authorization-Key`**
    and **no prefix** (not `Authorization`/Bearer: USAJOBS answers 401), set `JOBSCOUT_USAJOBS_KEY` to a placeholder such as
    `proxy-injected` (the proxy replaces it), and set `JOBSCOUT_USAJOBS_EMAIL` as an environment variable.
- **What's sent:** each keyword (your `keywords`, or your `titles` when `keywords` is empty), the posting age (`DatePosted`, at
  most 60 days), and `RemoteIndicator` when you search remote-only. Up to 250 results per keyword.
- **Clearance:** taken from the posting's SecurityClearance field, or from the text when that's higher.

## Adzuna (US job aggregator)

- API: `https://api.adzuna.com/v1/api/jobs/us/search/1` ([docs](https://developer.adzuna.com/docs/search)). Collects postings
  from many US job boards and employer sites.
- **Key:** free app id and key from <https://developer.adzuna.com/signup>. Set `JOBSCOUT_ADZUNA_APP_ID` and
  `JOBSCOUT_ADZUNA_APP_KEY`, or `adzuna_app_id` / `adzuna_app_key` in `local/jobs/credentials.yaml`. Adzuna takes them in the
  query string. job-scout adds them only on the wire: they're never in the cache, fixture names, leads, or `plan` output.
  (A cloud environment's network secrets can't fill query parameters, so set the variables in the session.)
- **What's sent:** each keyword, and each of your locations except "remote" (`where`), plus the age limit. Up to 50 results per
  request.
- Descriptions are short snippets, so scores lean on the title. Estimated ("predicted") salaries are ignored.

## Greenhouse, Lever, Ashby (company job boards)

| | Board API | Board name is the last part of… |
|---|---|---|
| Greenhouse | `boards-api.greenhouse.io/v1/boards/<board>/jobs?content=true` | `boards.greenhouse.io/<board>` or `job-boards.greenhouse.io/<board>` |
| Lever | `api.lever.co/v0/postings/<board>?mode=json` | `jobs.lever.co/<board>` |
| Ashby | `api.ashbyhq.com/posting-api/job-board/<board>?includeCompensation=true` | `jobs.ashbyhq.com/<board>` |

- No key. Each request downloads the company's whole board, and all filtering happens locally, so **the only thing revealed is the
  board name**.
- `scripts/jobs company add "Name"` guesses board names (e.g. `acmerobotics`, `acme-robotics`, `acme`) on each service. A
  Greenhouse guess must match the company name the board reports. Pass `--greenhouse/--lever/--ashby SLUG` to set one yourself.
  Adding a company approves its board requests.
- US: from Lever's `country`, Ashby's address country, Greenhouse's office location, or the location text.
- Salary: Lever's `salaryRange` and Ashby's compensation, when published; otherwise the first yearly range in the text
  (hourly ranges are annualized at 2,080 hours).

## Hacker News "Who is hiring?" (off by default)

- The public Algolia HN API (`hn.algolia.com`). Always fetches the latest monthly thread, so it reveals nothing about you.
- Each top-level comment is a posting; the header line ("Company | Role | Location | REMOTE …") gives company, title, and place.
  Posts without a role in the header are titled "(see posting)". Mostly tech and startups. Turn on with `sources: {hn: {enabled: true}}`.

## Remotive (off by default)

- `remotive.com/api/remote-jobs`: downloads the current list (the free API returns a small sample, about 15 jobs) and filters
  locally. Remote only; US eligibility comes from "candidate required location" ("Worldwide" counts as unknown, which is kept).
- Remotive's terms: link back to the job on Remotive and name Remotive as the source (every lead has `source: remotive` and the
  Remotive `url`), and fetch at most a few times a day (the 24 h cache does). Turn on with `sources: {remotive: {enabled: true}}`.

## Not included, and why

| Site | Why |
|---|---|
| LinkedIn, Indeed, Glassdoor, ZipRecruiter | no public job-search API; their terms forbid automated access |
| ClearanceJobs | no public API |
| Workday, iCIMS, Taleo boards | no public, documented posting API |
| The Muse | public API, but it refuses requests from cloud machines (HTTP 403); may be added as an option |
| Adzuna's "predicted" salaries | estimates, not the employer's numbers |

Found a posting elsewhere? Save it as a lead with `scripts/jobs add --url … --company … --title … --file posting.txt`.

## Adding a source

A source is one module in `jobscout/sources/` with `NAME`, `HOST`, `KIND` (`board` or `search`), `requests(cfg, companies, creds)`
(each request's `outgoing` dict is exactly what it reveals), and `parse(request, data)` returning `Posting`s. Add a recorded,
**fictional** fixture under `tests/fixtures/` and a parser test. CI never touches the network.
