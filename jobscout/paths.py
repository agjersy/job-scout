"""Where things live.

  TOOL  this repository (scripts/, jobscout/, docs/).
  HOME  the workspace that holds YOUR settings and leads. Found in this order:
          1. JOBSCOUT_HOME (or `scripts/jobs --home DIR`);
          2. the nearest folder at or above the current directory that looks like a workspace: it has profile/ or base/
             (a resume-builder workspace), or jobs/search.yaml or local/jobs/search.yaml;
          3. the folder that contains TOOL, if it looks like a workspace (job-scout used as a git submodule);
          4. TOOL itself (a plain clone of job-scout).

Inside HOME:
  local/jobs/                PRIVATE (git-ignored), the default: search.yaml, companies.yaml, leads/
  jobs/                      TRACKED, only after `scripts/jobs track` (for a private workspace repo)
  local/jobs/cache/          HTTP cache (always private)
  approved.yaml (next to search.yaml)   the outgoing requests you approved
  local/jobs/credentials.yaml   API keys, if you don't use environment variables (always private)
  profile/, local/profile/   a resume-builder profile, read when present (never sent anywhere)
"""
from __future__ import annotations

import os
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent


def is_workspace(d: Path) -> bool:
    return ((d / "profile").is_dir() or (d / "base").is_dir() or (d / "jobs" / "search.yaml").is_file()
            or (d / "local" / "jobs" / "search.yaml").is_file())


def _home() -> Path:
    h = os.environ.get("JOBSCOUT_HOME")
    if h:
        return Path(h).expanduser().resolve()
    try:
        cwd = Path.cwd().resolve()
    except OSError:
        cwd = TOOL
    for d in (cwd, *cwd.parents):
        if is_workspace(d):
            return d
    return TOOL.parent if is_workspace(TOOL.parent) else TOOL


HOME = _home()
LOCAL = HOME / "local"
PRIVATE_JOBS = LOCAL / "jobs"
TRACKED_JOBS = HOME / "jobs"
CACHE = PRIVATE_JOBS / "cache"
CREDENTIALS = PRIVATE_JOBS / "credentials.yaml"
PROFILE_DIRS = [HOME / "profile", LOCAL / "profile"]


def tracked() -> bool:
    """Tracked mode: the user ran `scripts/jobs track` (settings and leads live in jobs/)."""
    return (TRACKED_JOBS / "search.yaml").is_file() or (TRACKED_JOBS / "leads").is_dir()


def jobs_dir() -> Path:
    return TRACKED_JOBS if tracked() else PRIVATE_JOBS


def approved_file() -> Path:
    return jobs_dir() / "approved.yaml"


def leads_dir() -> Path:
    return jobs_dir() / "leads"


def rel(p: Path) -> str:
    p = Path(p).resolve()
    for r in (HOME, TOOL):
        if p.is_relative_to(r):
            return str(p.relative_to(r)) or "."
    return str(p)
