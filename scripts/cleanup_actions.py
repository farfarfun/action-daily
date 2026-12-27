"""Remove old workflow runs and their associated artifacts from farfarfun."""

import json
import subprocess
import time
from datetime import datetime, timedelta, timezone


def api(*args):
    return subprocess.check_output(["gh", "api", *args], text=True)


def cleanup(repo, cutoff):
    if not repo.startswith("farfarfun/"):
        raise ValueError("Unexpected repository owner")
    path = f"repos/{repo}/actions/runs"
    deleted = set()
    # Read page one again after deletion so shifting pages never skip runs.
    while True:
        result = api(f"{path}?status=completed&created=%3C{cutoff}&per_page=100")
        rows = json.loads(result)["workflow_runs"]
        if rows and all(run["id"] in deleted for run in rows):
            raise ValueError("GitHub still lists previously deleted runs")
        for run in rows:
            if (
                run["repository"]["full_name"] != repo
                or run["status"] != "completed"
                or run["created_at"] >= cutoff
                or type(run["id"]) is not int
            ):
                raise ValueError("Unexpected workflow run outside cleanup scope")
            if run["id"] in deleted:
                continue
            # GitHub deletes the run's artifacts along with the run.
            api("--method", "DELETE", f"{path}/{run['id']}")
            deleted.add(run["id"])
            time.sleep(1)
        if len(rows) < 100:
            return len(deleted)


def main():
    cutoff = (datetime.now(timezone.utc) - timedelta(days=3)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    repos = api(
        "orgs/farfarfun/repos?type=all&per_page=100",
        "--paginate",
        "--jq",
        ".[].full_name",
    ).splitlines()
    if not repos:
        raise SystemExit("No repositories visible")
    total = failures = 0
    for index, repo in enumerate(repos, 1):
        try:
            total += cleanup(repo, cutoff)
        except (subprocess.CalledProcessError, ValueError):
            print(f"::error::Cleanup failed for repository #{index}")
            failures += 1
    print(
        f"Cutoff {cutoff}, repositories {len(repos)}, confirmed deletions {total}, failures {failures}"
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
