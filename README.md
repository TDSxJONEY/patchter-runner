# patchter-runner

Compute layer for **Patchter Cloud** (`TDSxJONEY/patchter-cloud`). Reviews run
here on GitHub Actions; the web app never runs them.

## Why this shape

- **No private key here.** The GitHub App's private key stays in the web app —
  this repo cannot mint tokens. Every run receives a single-use, 10-minute
  HMAC capability (`job_id.exp.token`) plus a fresh installation token inside
  the fetched manifest.
- **No app code here.** The engine (`TDSxJONEY/patchter`) is installed from a
  immutable commit at run time, so engine upgrades are one reviewed SHA bump.
- **Public repo = free Actions minutes**, which is what makes the whole SaaS
  free-tier viable at beta scale.

## Required repository secrets

| Secret | Value |
|---|---|
| `APP_BASE_URL` | Web app URL (e.g. `http://localhost:3000`, later the Vercel domain) |
| `APP_RUNNER_SECRET` | Shared HMAC secret — **identical** to the web app's `APP_RUNNER_SECRET` |

Manifest fetches authenticate with per-job tokens, so nothing else is needed.

## Flow

```
webhook -> web app -> workflow_dispatch(job_id, exp, token) -> this workflow
  -> fetch_manifest.py   (HMAC-verified; returns repo, PR, installation token, BYOK keys)
  -> pip install patchter==pinned && python -m patchter review
  -> post_callback.py    (HMAC-signed results back)
  -> upload-artifact     (trace.jsonl, report.json, report.md)
schedule cron */10 -> sweeper endpoint re-dispatches stuck jobs
```
