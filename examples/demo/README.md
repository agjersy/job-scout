# Demo workspace (fictional)

A fictional operations manager (the same persona as resume-builder's demo) looking for jobs in Columbus, OH or remote.
Everything here is made up: the profile, the companies (Northwind Freight, Contoso Supply, Fabrikam Goods), and the agency.
Requests are answered from `tests/fixtures/`, so no network is used.

```bash
export JOBSCOUT_FIXTURES=$PWD/tests/fixtures JOBSCOUT_TODAY=2026-12-01 JOBSCOUT_USAJOBS_KEY=demo JOBSCOUT_USAJOBS_EMAIL=demo@example.com
scripts/jobs --home examples/demo plan --approve
scripts/jobs --home examples/demo search
scripts/jobs --home examples/demo list
```

The demo uses the **tracked** layout (`jobs/`) so its settings and sample leads can be read here. Your own use defaults to
the private layout (`local/jobs/`).
