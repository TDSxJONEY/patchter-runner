import io
import json
import unittest
import os
import pathlib
import runpy
import sys
from unittest.mock import Mock, patch
from scripts.public_repository import RepositoryBlocked, install_guards, require_public


class PublicRepositoryTests(unittest.TestCase):
    @patch("scripts.public_repository.urllib.request.build_opener")
    def test_private_unknown_and_visibility_changes(self, opener):
        response = opener.return_value.open.return_value.__enter__
        for body, accepted in [
            ({"full_name": "owner/repo", "private": False, "visibility": "public"}, True),
            ({"full_name": "owner/repo", "private": True, "visibility": "private"}, False),
            ({"full_name": "owner/repo", "private": False, "visibility": "internal"}, False),
            ({}, False),
        ]:
            with self.subTest(body=body):
                response.return_value = io.StringIO(json.dumps(body))
                if accepted:
                    require_public("owner/repo")
                else:
                    with self.assertRaises(RepositoryBlocked):
                        require_public("owner/repo")
        request = opener.return_value.open.call_args.args[0]
        self.assertIsNone(request.get_header("Authorization"))

    @patch("scripts.public_repository.urllib.request.build_opener")
    def test_api_failure_stops_work(self, opener):
        opener.return_value.open.side_effect = OSError("unavailable")
        with self.assertRaises(RepositoryBlocked):
            require_public("owner/repo")

    @patch("scripts.public_repository.require_public")
    def test_checks_reads_comment_writes_and_model_calls(self, check):
        class Github:
            _request = Mock(return_value={})
        class Model:
            complete = Mock(return_value="answer")
        original_request, original_complete = Github._request, Model.complete
        install_guards(Github, Model, "owner/repo")
        Github()._request("GET", "/repos/owner/repo/pulls/1")
        self.assertEqual(original_request.call_count, 1)
        check.side_effect = RepositoryBlocked()
        for call in [
            lambda: Github()._request("GET", "/repos/owner/repo/contents/x"),
            lambda: Github()._request("POST", "/repos/owner/repo/issues/1/comments"),
            lambda: Model().complete("sensitive prompt"),
        ]:
            with self.assertRaises(RepositoryBlocked):
                call()
        self.assertEqual(original_request.call_count, 1)
        original_complete.assert_not_called()

    @patch("scripts.public_repository.require_public")
    def test_cannot_read_another_repository(self, check):
        class Github:
            _request = Mock()
        class Model:
            complete = Mock()
        original = Github._request
        install_guards(Github, Model, "owner/repo")
        with self.assertRaises(RepositoryBlocked):
            Github()._request("GET", "/repos/other/private/contents/x")
        original.assert_not_called()

    def test_private_callback_never_reads_the_report(self):
        scripts = str(pathlib.Path(__file__).resolve().parents[1] / "scripts")
        with patch.object(sys, "path", [scripts] + sys.path):
            import public_repository
            with patch.dict(os.environ, {
                "REPO": "owner/repo", "APP_BASE_URL": "https://cloud.invalid",
                "JOB_ID": "j", "CALLBACK_EXP": "100", "CALLBACK_TOKEN": "test",
            }, clear=True), patch.object(public_repository, "require_public",
                                        side_effect=public_repository.RepositoryBlocked()), \
                    patch("builtins.open") as read, \
                    patch("urllib.request.urlopen") as send:
                send.return_value.__enter__.return_value.status = 200
                send.return_value.__enter__.return_value.read.return_value = b'{"ok":true}'
                runpy.run_path(str(pathlib.Path(scripts) / "post_callback.py"))
                read.assert_not_called()
                body = json.loads(send.call_args.args[0].data)
                self.assertEqual(body["status"], "failed")
                self.assertNotIn("patch", json.dumps(body))
