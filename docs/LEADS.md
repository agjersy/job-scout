# Lead files

One Markdown file per posting, in `local/jobs/leads/` (private, the default) or `jobs/leads/` (after `scripts/jobs track`).
Name: `<first seen YYYY-MM-DD>_<company>_<role>.md`, the same pattern as resume-builder application folders.

```markdown
---
id: greenhouse-101                 # <source>-<the source's own id>; stable across runs
source: greenhouse                 # usajobs | greenhouse | lever | ashby | manual
url: https://…                     # the posting
company: Northwind Freight
title: Operations Manager
location: Columbus, OH
remote: false
posted: '2026-11-20'
salary: $95K–$120K                 # yearly; null when the posting doesn't say
clearance: null                    # the highest level the posting mentions, or null
score: 84                          # 0-100 (see README, "How scoring works")
matched_titles: [Operations Manager]
matched_terms: [lean, sql, vendor]
missing_must: []
matched_facts: [bw.pick-accuracy]  # profile fact ids whose tags appear in the posting (with resume-builder)
flags: [$95K–$120K]
status: new                        # new | shortlisted | dismissed | applied
first_seen: '2026-12-01'
last_seen: '2026-12-01'
notes: []                          # `--note` entries, dated
also_at: []                        # the same job found at another source
---

# Operations Manager at Northwind Freight

Columbus, OH · $95K–$120K · Full-time

<https://…>

## Posting

(the full posting text)
```

Rules:
- A later search **refreshes** a lead (score, text, `last_seen`) but never resets `status`, `notes`, or `first_seen`.
  Dismissed leads are left alone, and never shown again by `list` unless you pass `--all`.
- The same job at two sources (same company, title, and first location) becomes one lead; the other address is kept in `also_at`.
- You may edit a lead by hand (e.g. add notes). Keep the front matter valid YAML.

## Handing a lead to resume-builder

`scripts/resume new --lead <lead file or id>` (resume-builder 2.2+) creates the application folder. It copies the posting into
`job-description.md` and prefills `brief.yaml` (`company`, `role`, `source`, `posting_url`, `lead`), and the folder's
`background.md` lists the matched facts and gaps as a starting point. When you mark the application `sent`, the lead becomes `applied`.
