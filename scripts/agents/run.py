"""Narrow entrypoint for execution observations; existing coordinator commands stay separate."""
from __future__ import annotations

import argparse
from pathlib import Path

try:
    from . import execution_status, overview
except ImportError:
    import execution_status
    import overview


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", action="append", default=[], help="Repository/worktree; defaults to current directory")
    parser.add_argument("command", choices=("execution-status", "overview"),
                        help="Only observation routes; no coordinator/device fallback")
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    route_parser = argparse.ArgumentParser(add_help=False)
    route_parser.add_argument("--root", action="append", default=[])
    route_args, forwarded = route_parser.parse_known_args(args.arguments)
    roots = args.root + route_args.root
    if len(roots) > 1:
        parser.error("Provide --root exactly once; duplicate/conflicting roots are not supported")
    root = roots[0] if roots else str(Path.cwd())
    target = execution_status.main if args.command == "execution-status" else overview.main
    return target(["--root", root, *forwarded])


if __name__ == "__main__":
    raise SystemExit(main())
