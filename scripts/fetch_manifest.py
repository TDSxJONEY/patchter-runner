#!/usr/bin/env python3
"""Fetch the job manifest from Patchter Cloud and export it as runner env.

Security notes:
- The dispatch provides the job identifier and expiry. Sign inside this
  process so the workflow's step environment never logs a bearer credential.
- Token format must match src/lib/jobs.ts: base64url(HMAC-SHA256(secret,
  "{jobId}.{exp}")) with padding stripped, like Node's digest("base64url").
- Every fetched value is masked with ::add-mask:: so it can't leak into logs
  even if a later step echoes the environment.
"""

import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request


def sign(job_id: str, exp: str, secret: bytes) -> str:
    digest = hmac.new(secret, f"{job_id}.{exp}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def export_env(name: str, value: str) -> None:
    value = value.replace("\r", " ").replace("\n", " ")  # GITHUB_ENV is line-based
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as handle:
        handle.write(f"{name}={value}\n")
    print(f"::add-mask::{value}")  # workflow command: never log this value


def main() -> int:
    job_id = os.environ.get("JOB_ID", "")
    exp = os.environ.get("EXP", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", job_id) or not re.fullmatch(r"[0-9]{1,10}", exp):
        print("invalid job identifier or expiry")
        return 1
    if not 0 < int(exp) - int(time.time()) <= 600:
        print("dispatch outside the 10-minute manifest window")
        return 1
    base = os.environ["APP_BASE_URL"].rstrip("/")
    secret = os.environ["APP_RUNNER_SECRET"].encode()
    token = sign(job_id, exp, secret)

    request = urllib.request.Request(
        f"{base}/api/jobs/{job_id}/manifest",
        headers={"Authorization": f"Bearer {job_id}.{exp}.{token}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            manifest = json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        print(f"manifest fetch failed: HTTP {error.code}")
        return 1

    export_env("REPO", manifest["repo"])
    export_env("PR_NUMBER", str(manifest["pr_number"]))
    export_env("GOAL", manifest.get("goal", ""))
    export_env("GITHUB_TOKEN", manifest["installation_token"])
    export_env("NVIDIA_API_KEY", manifest.get("llm_keys", {}).get("nvidia", ""))
    export_env("OPENROUTER_API_KEY", manifest.get("llm_keys", {}).get("openrouter", ""))

    # Interactive mode + per-repo review rules (all arrive inside the manifest;
    # question text is masked like any other value).
    export_env("MODE", manifest.get("mode", "review"))
    export_env("QUESTION", manifest.get("question", ""))
    export_env("REVIEW_FINDINGS", json.dumps(manifest.get("prior_findings", [])))
    config = manifest.get("config", {})
    export_env("AGENT_STRICTNESS", config.get("strictness", "balanced"))
    export_env("AGENT_IGNORE_PATHS", ",".join(config.get("ignore_paths", [])))
    export_env("AGENT_DENY_EXTRA", ",".join(config.get("deny_extra", [])))
    export_env("AGENT_CUSTOM_INSTRUCTIONS", config.get("custom_instructions", ""))

    callback_exp = str(int(time.time()) + 600)
    export_env("CALLBACK_EXP", callback_exp)
    export_env("CALLBACK_TOKEN", sign(job_id, callback_exp, secret))
    print(f"manifest ok: {manifest['repo']}#{manifest['pr_number']} mode={manifest.get('mode', 'review')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
