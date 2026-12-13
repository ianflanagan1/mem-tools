"""`mem <command> ...`: how close the machine is to running out of memory, what's using it, and
what's safe to stop. With no command, `mem status`."""

import sys

from cli_kit import cli

from mem.commands import apps, projects, status, suggest


def main() -> int:
    """Runs the command named on the command line, or status when none is, and returns its exit
    status."""
    return cli.run(
        "mem",
        "How close this machine is to running out of memory, what's using it, and what's safe"
        + " to stop.",
        [status, apps, projects, suggest],
        sys.argv[1:] or ["status"],
    )


if __name__ == "__main__":
    sys.exit(main())
