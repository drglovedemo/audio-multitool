"""Run again the jobs that GitHub cancelled because it had no machine free for them (nearly always the Mac ones).

Started by .github/workflows/restart-lost-jobs.yml when a run ends. By hand, to see what it would decide:
    python .github/restart_lost_jobs.py <owner/repo> <run id> --dry-run
Needs only Python and GitHub's `gh` program.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime

MOST_ATTEMPTS = 4           # the first try and three restarts; then somebody has to look
WAITED_MINUTES = 14         # GitHub gives up after 15; a run cancelled by hand or by a newer push ends sooner


def is_lost(job: dict) -> bool:
    """Cancelled after the full wait, without ever getting a machine."""
    if job['conclusion'] != 'cancelled' or job['steps'] or job.get('runner_name'):
        return False
    start, end = (datetime.fromisoformat(job[key]) for key in ('created_at', 'completed_at'))
    return (end - start).total_seconds() >= WAITED_MINUTES * 60


def decide(run: dict, jobs: list[dict], branch_head: str | None) -> tuple[bool, str]:
    """(restart?, the reason in words). ``branch_head``: the newest commit of the run's branch, None when it is gone."""
    bad = [job for job in jobs if job['conclusion'] not in ('success', 'skipped')]
    if not bad:
        return False, 'nothing failed'
    if not all(map(is_lost, bad)):
        return False, 'a job really failed or was cancelled on purpose: left for a person'
    if run['run_attempt'] >= MOST_ATTEMPTS:
        return False, f'already tried {run["run_attempt"]} times'
    if run['head_sha'] != branch_head:
        return False, 'the branch has newer commits (or is gone): their own runs count'
    return True, 'no machine was free for: ' + ', '.join(job['name'] for job in bad)


def gh(*args: str) -> str:
    return subprocess.run(['gh', 'api', *args], check=True, capture_output=True, text=True, encoding='utf-8').stdout


def main(args: list[str]) -> int:
    repo, run_id = args[0], int(args[1])
    base = f'repos/{repo}/actions/runs/{run_id}'
    run = json.loads(gh(base))
    if '--attempt' in args:     # look at an earlier try of the run (with --dry-run)
        run = json.loads(gh(f'{base}/attempts/{int(args[args.index("--attempt") + 1])}'))
    jobs = json.loads(gh(f'{base}/attempts/{run["run_attempt"]}/jobs?per_page=100'))['jobs']
    heads = json.loads(gh(f'repos/{repo}/git/matching-refs/heads/{run["head_branch"]}'))
    head = next((ref['object']['sha'] for ref in heads if ref['ref'] == f'refs/heads/{run["head_branch"]}'), None)
    restart, why = decide(run, jobs, head)
    print(f'{run["name"]} {run_id}, try {run["run_attempt"]}: {"restart" if restart else "leave"} ({why})')
    if restart and '--dry-run' not in args:
        gh('--method', 'POST', f'{base}/rerun-failed-jobs')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
