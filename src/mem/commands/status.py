"""`mem status`: how close to the limit, the biggest users, and what could be freed."""

import argparse
import time
from typing import final

from cli_kit import cli
from cli_kit.colour import GREEN, RED, YELLOW, Style
from cli_kit.outcome import NothingToDo

from mem import platforms, render, survey
from mem.commands import headroom, options
from mem.platforms import Platform
from mem.projects import Locator
from mem.suggest import suggestions
from mem.system import CRITICAL, WARNING
from mem.units import size

TOP = 5


_DESCRIPTION = """\
How close the machine is to running out of memory, the apps and projects using the most, and
how much the suggestions would free. Run with no command, mem does this.
"""


@final
class _Arguments(argparse.Namespace):
    """status's options, which have defaults, so argparse always gives them."""

    sample: float
    idle: float

    def __init__(self, *, sample: float, idle: float, **parsed: object) -> None:
        super().__init__(**parsed)
        self.sample = sample
        self.idle = idle


def register(subparsers: cli.Subparsers) -> None:
    parser = subparsers.add_command(
        "status",
        "how close to the limit, the biggest users, and what could be freed",
        _DESCRIPTION,
        _Arguments,
        lambda args: status(args.sample, args.idle, platforms.current()),
    )
    options.add_sample(parser)
    options.add_idle(parser)


def status(sample: float, idle: float, platform: Platform) -> NothingToDo:
    found = survey.take(sample, platform)
    now = time.time()
    locator = Locator(survey.projects_root())
    colour = Style.for_stream()
    sections = {
        "Top apps": render.by_app(found.items, now),
        "Top projects": render.by_project(found.items, locator, now),
    }
    print(
        "\n\n".join(
            "\n".join([heading, *render.lines(nodes[:TOP], 1, colour)])
            for heading, nodes in sections.items()
            if nodes
        )
    )
    ranked = suggestions(found, locator, now, idle)
    if ranked:
        host = sum(s.item.memory for s in ranked if not s.item.in_vm)
        print(f"\n{len(ranked)} suggestions, freeing up to {size(host)}: run `mem suggest`.")
    print()
    level_colour = {WARNING: YELLOW, CRITICAL: RED}.get(found.headroom.level, GREEN)
    return NothingToDo(colour(level_colour, headroom.summary(found.headroom)))
