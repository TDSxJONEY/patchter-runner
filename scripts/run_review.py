"""Run the pinned engine with a visibility check at each tool and model boundary."""
import os
import sys
from public_repository import install_guards, require_public


def main():
    repo = os.environ.get("REPO", "")
    require_public(repo)
    from patchter.tools.github import GitHubTool
    from patchter.llm_client import LLMClient
    from patchter.cli import main as engine_main
    install_guards(GitHubTool, LLMClient, repo)
    return engine_main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
