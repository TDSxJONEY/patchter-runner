import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from scripts import fetch_manifest


class ManifestTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {
            "JOB_ID": "review-123",
            "EXP": "1500",
            "APP_BASE_URL": "https://cloud.example",
            "APP_RUNNER_SECRET": "test-only",
        }, clear=True)
        environment.start()
        self.addCleanup(environment.stop)

    @patch("scripts.fetch_manifest.time.time", return_value=1000)
    @patch("scripts.fetch_manifest.export_env")
    @patch("scripts.fetch_manifest.urllib.request.urlopen")
    def test_signs_in_process_without_dispatch_credentials(self, open_url, export, _clock):
        manifest = {"repo": "owner/project", "pr_number": 2, "installation_token": "test-install"}
        open_url.return_value.__enter__.return_value.read.return_value = json.dumps(manifest).encode()
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(fetch_manifest.main(), 0)
        token = fetch_manifest.sign("review-123", "1500", b"test-only")
        request = open_url.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), f"Bearer review-123.1500.{token}")
        self.assertNotIn(token, output.getvalue())
        self.assertNotIn("test-install", output.getvalue())
        export.assert_any_call("CALLBACK_TOKEN", fetch_manifest.sign("review-123", "1600", b"test-only"))

    @patch("scripts.fetch_manifest.time.time", return_value=1000)
    @patch("scripts.fetch_manifest.urllib.request.urlopen")
    def test_rejects_bad_or_stale_dispatches_before_fetching(self, open_url, _clock):
        for job, expiry in [("../job", "1500"), ("job", ""), ("job", "999"), ("job", "2200")]:
            with self.subTest(job=job, expiry=expiry), redirect_stdout(io.StringIO()):
                os.environ.update(JOB_ID=job, EXP=expiry)
                self.assertEqual(fetch_manifest.main(), 1)
        open_url.assert_not_called()
