"""The options the views share: how long to sample CPU for, and how long idle counts."""

import argparse

from mem.units import parse_duration

DEFAULT_SAMPLE = 1.0
DEFAULT_IDLE = "1h"


def add_sample(parser: argparse.ArgumentParser) -> None:
    """Adds --sample, which every view takes."""
    _ = parser.add_argument(
        "--sample",
        type=float,
        default=DEFAULT_SAMPLE,
        metavar="seconds",
        help=f"how long to watch CPU use, to tell idle from busy (default {DEFAULT_SAMPLE:g})",
    )


def add_idle(parser: argparse.ArgumentParser) -> None:
    """Adds --idle, which a command that judges what's idle takes."""
    _ = parser.add_argument(
        "--idle",
        type=_duration,
        default=parse_duration(DEFAULT_IDLE),
        metavar="duration",
        help=f"how long unused counts as idle, such as 30m, 2h or 1d (default {DEFAULT_IDLE})",
    )


def _duration(text: str) -> float:
    try:
        return parse_duration(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None
