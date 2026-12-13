"""`mem apps [<filter>]`: list memory use by app; name one to see inside it."""

import argparse
import time
from typing import final

from cli_kit import cli
from cli_kit.colour import Style
from cli_kit.outcome import NothingToDo, Precondition

from mem import platforms, render, survey
from mem.commands import headroom, options
from mem.platforms import Platform
from mem.units import size

SMALL = 50 * 2**20

_DESCRIPTION = """\
Lists what's using memory by app: all of a browser's or editor's helper processes as one line,
each Claude Code session's shells and MCP servers with it, and Docker's containers. Apps under
50 MB are summed into one line unless you pass --all.

Name an app (any part of it, ignoring case) to see inside it: its items, such as each Claude
session with its idle time, and theirs, such as each container of a compose project.
"""


@final
class _Arguments(argparse.Namespace):
    """apps's arguments. --all and --sample have defaults, so argparse always gives them."""

    filter: str | None = None
    depth: int | None = None
    everything: bool
    sample: float

    def __init__(self, *, everything: bool, sample: float, **parsed: object) -> None:
        super().__init__(**parsed)
        self.everything = everything
        self.sample = sample


def register(subparsers: cli.Subparsers) -> None:
    parser = subparsers.add_command(
        "apps",
        "list memory use by app; name one to see inside it",
        _DESCRIPTION,
        _Arguments,
        lambda args: apps(
            args.filter,
            args.depth,
            everything=args.everything,
            sample=args.sample,
            platform=platforms.current(),
        ),
    )
    _ = parser.add_argument("filter", nargs="?", help="show only apps whose name contains this")
    _ = parser.add_argument(
        "--depth", type=int, metavar="levels", help="levels to show (default 1, or 3 with filter)"
    )
    _ = parser.add_argument(
        "--all", dest="everything", action="store_true", help="list small apps one by one too"
    )
    options.add_sample(parser)


def apps(
    name_filter: str | None,
    depth: int | None,
    *,
    everything: bool,
    sample: float,
    platform: Platform,
) -> NothingToDo:
    found = survey.take(sample, platform)
    nodes = render.by_app(found.items, time.time())
    small = []
    if name_filter:
        nodes = render.matching(nodes, name_filter)
        if not nodes:
            raise Precondition(f"No app's name contains {name_filter!r}.")
    elif not everything:
        small = [node for node in nodes if node.memory < SMALL]
        nodes = nodes[: len(nodes) - len(small)]
    colour = Style.for_stream()
    print("\n".join(render.lines(nodes, depth or (3 if name_filter else 1), colour)))
    if small:
        print(f"{len(small)} more under {size(SMALL)}, {size(sum(n.memory for n in small))} in all")
    print()
    return NothingToDo(headroom.summary(found.headroom))
