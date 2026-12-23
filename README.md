# patchter-runner

Compute layer for **Patchter Cloud** (`TDSxJONEY/patchter-cloud`). Reviews run
here on GitHub Actions; the web app never runs them.

## Why this shape

- The GitHub App's private key stays in Cloud. The runner signs a single-use
  manifest request locally using the job ID, expiry and shared runner secret.
  The manifest contains a fresh GitHub installation token.
- **No app code here.** The engine (`TDSxJONEY/patchter`) is installed from a
  immutable commit at run time, so engine upgrades are one reviewed SHA bump.
- **Public repo = free Actions minutes**, which is what makes the whole SaaS
  free-tier viable at beta scale.

## Required repository secrets

| Secret | Value |
|---|---|
| `APP_BASE_URL` | Web app URL (e.g. `http://localhost:3000`, later the Vercel domain) |
| `APP_RUNNER_SECRET` | Shared HMAC secret — **identical** to the web app's `APP_RUNNER_SECRET` |

Keep write access to the runner restricted to trusted maintainers. The public
workflow skips review artifacts. Authorized users can read the saved trace
in the Cloud dashboard.

## Flow

```
webhook -> web app -> workflow_dispatch(job_id, exp) -> this workflow
  -> fetch_manifest.py   (HMAC-verified; returns repo, PR, installation token, BYOK keys)
  -> pip install patchter==pinned && python -m patchter review
  -> post_callback.py    (HMAC-signed results back)
  -> upload-artifact     (private runners only)
schedule cron */10 -> sweeper endpoint re-dispatches stuck jobs
```
