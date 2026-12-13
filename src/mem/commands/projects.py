"""`mem projects [<filter>]`: list memory use by project and worktree."""

import argparse
import time
from typing import final

from cli_kit import cli
from cli_kit.colour import Style
from cli_kit.outcome import NothingToDo, Precondition

from mem import platforms, render, survey
from mem.commands import headroom, options
from mem.platforms import Platform
from mem.projects import Locator

_DESCRIPTION = """\
Lists what's using memory by project: each repo under the projects root, then each of its
worktrees, with the Claude Code sessions working there, the compose projects started there and
any other process running there. Sessions and containers outside every project are listed
under "other". The root is ~/projects, or MEM_PROJECTS when that's set.

Name a project (any part of it, ignoring case) to see inside it, down to each session and each
container. On macOS containers run in a VM, so their memory is inside the VM's, not extra.
"""


@final
class _Arguments(argparse.Namespace):
    """projects's arguments. --sample has a default, so argparse always gives it."""

    filter: str | None = None
    depth: int | None = None
    sample: float

    def __init__(self, *, sample: float, **parsed: object) -> None:
        super().__init__(**parsed)
        self.sample = sample


def register(subparsers: cli.Subparsers) -> None:
    parser = subparsers.add_command(
        "projects",
        "list memory use by project and worktree; name one to see inside it",
        _DESCRIPTION,
        _Arguments,
        lambda args: projects(args.filter, args.depth, args.sample, platforms.current()),
    )
    _ = parser.add_argument("filter", nargs="?", help="show only projects whose name contains this")
    _ = parser.add_argument(
        "--depth", type=int, metavar="levels", help="levels to show (default 2, or 4 with filter)"
    )
    options.add_sample(parser)


def projects(
    name_filter: str | None, depth: int | None, sample: float, platform: Platform
) -> NothingToDo:
    found = survey.take(sample, platform)
    nodes = render.by_project(found.items, Locator(survey.projects_root()), time.time())
    if name_filter:
        nodes = render.matching(nodes, name_filter)
        if not nodes:
            raise Precondition(f"No project's name contains {name_filter!r}.")
    if not found.docker_running:
        print("Docker isn't answering, so containers aren't listed.")
    colour = Style.for_stream()
    print("\n".join(render.lines(nodes, depth or (4 if name_filter else 2), colour)))
    print()
    return NothingToDo(headroom.summary(found.headroom))
