"""`mem suggest`: list what's worth stopping, why, and the command that stops it."""

import argparse
import time
from typing import final

from cli_kit import cli
from cli_kit.colour import BOLD, GREY, Style
from cli_kit.outcome import NothingToDo

from mem import platforms, survey
from mem.commands import headroom, options
from mem.platforms import Platform
from mem.projects import Locator
from mem.suggest import LIKELY, suggestions
from mem.units import size

_DESCRIPTION = """\
Lists what's worth stopping to free memory, with why and the command that stops it. It runs
nothing itself.

- "likely": a Claude Code session idle for longer than --idle. Its transcript is kept, so the
  resume line brings it back. A session in VS Code also ends when you close its tab.
- "maybe": a compose project whose containers used no CPU during the sample, in a worktree with
  no Claude session active within --idle. You may be working there without Claude.
- the container VM, when no containers are running, or all of them are suggested. On macOS
  stopping containers frees memory only inside the VM; stopping the VM gives it back.

Never suggests the Claude session that ran it.
"""


@final
class _Arguments(argparse.Namespace):
    """suggest's options, which have defaults, so argparse always gives them."""

    sample: float
    idle: float

    def __init__(self, *, sample: float, idle: float, **parsed: object) -> None:
        super().__init__(**parsed)
        self.sample = sample
        self.idle = idle


def register(subparsers: cli.Subparsers) -> None:
    parser = subparsers.add_command(
        "suggest",
        "list what's worth stopping, why, and the command that stops it",
        _DESCRIPTION,
        _Arguments,
        lambda args: suggest(args.sample, args.idle, platforms.current()),
    )
    options.add_sample(parser)
    options.add_idle(parser)


def suggest(sample: float, idle: float, platform: Platform) -> NothingToDo:
    found = survey.take(sample, platform)
    ranked = suggestions(found, Locator(survey.projects_root()), time.time(), idle)
    if not ranked:
        return NothingToDo(f"Nothing worth stopping. {headroom.summary(found.headroom)}")
    colour = Style.for_stream()
    for suggestion in ranked:
        item = suggestion.item
        title = f"{suggestion.confidence:<6} {item.app} · {item.name}"
        print(f"{colour(BOLD, f'{title:<48}')} {size(item.memory):>7}  {suggestion.reason}")
        if item.in_vm:
            print(colour(GREY, "       frees memory inside the VM, not for the host"))
        if item.stop:
            print(f"       {item.stop}")
        if item.note:
            print(colour(GREY, f"       {item.note}"))
    kills = [
        s.item.stop
        for s in ranked
        if s.confidence == LIKELY and s.item.kind == "claude" and s.item.stop is not None
    ]
    if len(kills) > 1:
        pids = " ".join(stop.removeprefix("kill ") for stop in kills)
        print(f"\nEvery likely Claude session at once:\n       kill {pids}")
    print()
    host = sum(s.item.memory for s in ranked if not s.item.in_vm)
    return NothingToDo(
        f"{len(ranked)} suggestion{'s' if len(ranked) != 1 else ''}, freeing up to"
        + f" {size(host)} for the host. {headroom.summary(found.headroom)}"
    )
