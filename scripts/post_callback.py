#!/usr/bin/env python3
"""Post review results back to Patchter Cloud (HMAC-signed, direction:
runner -> app). Idempotent server-side: a retry for an already-completed job
is a no-op, so this may safely be re-run."""

import json
import os
import sys
import urllib.request
from public_repository import require_public, RepositoryBlocked

base = os.environ["APP_BASE_URL"].rstrip("/")
job_id = os.environ["JOB_ID"]
exp = os.environ["CALLBACK_EXP"]
token = os.environ["CALLBACK_TOKEN"]

try:
    require_public(os.environ.get("REPO", ""))
    report = json.load(open("out/report.json", encoding="utf-8"))
except RepositoryBlocked:
    report = {"status": "failed", "summary": "Only verified public repositories are supported", "findings": []}
except (OSError, ValueError) as error:
    report = {"status": "failed", "summary": f"report.json unreadable: {error}", "findings": []}

usage = report.get("usage", {})
# engine report.json carries calls/prompt_tokens/completion_tokens (no total)
total_tokens = int(usage.get("total_tokens", 0)) or (
    int(usage.get("prompt_tokens", 0)) + int(usage.get("completion_tokens", 0))
)
body = {
    "status": report.get("status", "failed"),
    "summary": report.get("summary", ""),
    "findings": report.get("findings", []),
    "trace": report,  # full report doubles as the trace record in beta
    "provider": report.get("provider", ""),
    "llm_calls": usage.get("calls", 0),
    "tokens": total_tokens,
}

request = urllib.request.Request(
    f"{base}/api/jobs/{job_id}/callback",
    data=json.dumps(body).encode(),
    headers={
        "Authorization": f"Bearer {job_id}.{exp}.{token}",
        "Content-Type": "application/json",
    },
    method="POST",
)
with urllib.request.urlopen(request, timeout=60) as response:
    print(f"callback: {response.status} {response.read().decode()[:200]}")
