"""One owner-approved live MAS-010 run: one GitHub Issue, one Claude Code channel job.

Uses the production GithubIssueRegister and ChannelProjectJobs. Speech recognition is
skipped: the approved request text is passed in. Tokens come only from the environment
and are never printed. `preview` makes no network call.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from uuid import uuid4

from github_jobs import ISSUE_URL, GithubIssueRegister, Issue, IssueError, issue_payload
from masal_server import ChannelProjectJobs, ProviderError


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("preview", "run"))
    p.add_argument("--project", required=True)
    p.add_argument("--repo", required=True)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--text", required=True)
    p.add_argument("--job-id", default=uuid4().hex)
    p.add_argument("--minutes", type=float, default=15)
    p.add_argument("--issue-url", help="Resend this already created Issue; never opens another one")
    a = p.parse_args()

    title, body = issue_payload(a.text, a.job_id)
    if a.mode == "preview":
        print(json.dumps({"job_id": a.job_id, "repo": a.repo, "title": title, "body": body},
                         ensure_ascii=False, indent=2))
        return 0

    log = {"job_id": a.job_id, "repo": a.repo}
    if a.issue_url:
        m = ISSUE_URL.fullmatch(a.issue_url)
        if not m or m[1].casefold() != a.repo.casefold():
            raise SystemExit("Issue URL must belong to --repo")
        issue = Issue(int(m[2]), a.issue_url, hashlib.sha256(body.encode("utf8")).hexdigest())
        jobs = ChannelProjectJobs({a.project: {"port": a.port, "repo": a.repo}},
                                  os.environ.get("MASAL_CLAUDE_CHANNEL_TOKEN", ""), None)
        log["resent"] = True
    else:
        issues = GithubIssueRegister(os.environ.get("MASAL_GITHUB_TOKEN", ""))
        jobs = ChannelProjectJobs({a.project: {"port": a.port, "repo": a.repo}},
                                  os.environ.get("MASAL_CLAUDE_CHANNEL_TOKEN", ""), issues)
        try:
            log["public"] = jobs.public(a.project)
            issue = jobs.create(a.project, a.text, a.job_id)  # exactly once
        except IssueError as e:
            log.update(error=str(e), uncertain=e.uncertain)
            print(json.dumps(log))  # ASCII: PS 5.1 job output is not UTF-8-safe
            return 2
    log.update(issue=issue.url, body_sha256=issue.body_sha256)
    print(json.dumps({"issue": issue.url, "resent": bool(a.issue_url)}), flush=True)

    deadline = time.monotonic() + a.minutes * 60
    attempts = 0
    while time.monotonic() < deadline:  # retries resend the same Issue, never a new one
        attempts += 1
        try:
            jobs.send(a.project, issue, a.job_id)
            log["channel_accepted"] = True
            break
        except ProviderError:
            time.sleep(3)
    log["send_attempts"] = attempts
    if not log.get("channel_accepted"):
        log["channel_accepted"] = False
        print(json.dumps(log))  # ASCII: PS 5.1 job output is not UTF-8-safe
        return 3

    state = ""
    while time.monotonic() < deadline:
        try:
            state = jobs.status(a.project, a.job_id)
        except ProviderError:
            state = "channel closed"
            break
        if state.startswith(("Claude görevi bitirdiğini", "Claude görevin durduğunu")):
            break
        time.sleep(3)
    log["final_status"] = state
    print(json.dumps(log))  # ASCII: PS 5.1 job output is not UTF-8-safe
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
