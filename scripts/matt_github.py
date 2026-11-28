#!/usr/bin/env python3
"""Read-only Matt/GitHub Issue consistency observation entry point."""

from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS / "agents"))
sys.path.insert(0, str(SCRIPTS))

from agents.github_issues import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
