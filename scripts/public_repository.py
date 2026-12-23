"""Public-only execution policy, checked without a content-capable credential."""
import json
import re
import urllib.request


class RepositoryBlocked(SystemExit):
    def __init__(self):
        super().__init__("Only verified public repositories are supported")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def require_public(repo):
    if not isinstance(repo, str) or not re.fullmatch(r"[\w-]+/[\w.-]+", repo):
        raise RepositoryBlocked()
    try:
        request = urllib.request.Request(
            "https://api.github.com/repos/" + repo,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "patchter-runner",
                     "Cache-Control": "no-cache"},
        )
        with urllib.request.build_opener(NoRedirect).open(request, timeout=15) as response:
            value = json.load(response)
        if (value.get("private") is not False or value.get("visibility") != "public"
                or value.get("full_name", "").lower() != repo.lower()):
            raise RepositoryBlocked()
    except Exception:
        raise RepositoryBlocked() from None


def install_guards(github_class, llm_class, repo):
    original_request = github_class._request
    original_complete = llm_class.complete

    def guarded_request(self, method, path, **kwargs):
        if not path.lower().startswith("/repos/" + repo.lower() + "/"):
            raise RepositoryBlocked()
        require_public(repo)
        kwargs["allow_redirects"] = False
        return original_request(self, method, path, **kwargs)

    def guarded_complete(self, *args, **kwargs):
        require_public(repo)
        return original_complete(self, *args, **kwargs)

    github_class._request = guarded_request
    llm_class.complete = guarded_complete
