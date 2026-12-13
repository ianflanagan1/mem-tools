from collections.abc import Callable
from pathlib import Path

import pytest

from mem.model import Proc


@pytest.fixture
def proc() -> Callable[..., Proc]:
    """Makes a Proc, with defaults for whatever a test doesn't care about."""

    def make(
        pid: int,
        ppid: int = 1,
        name: str = "",
        exe: str = "",
        *,
        cmdline: list[str] | None = None,
        cwd: Path | None = None,
        memory: int = 0,
        cpu: float = 0.0,
        container: str | None = None,
    ) -> Proc:
        name = name or Path(exe).name or f"proc{pid}"
        return Proc(
            pid=pid,
            ppid=ppid,
            name=name,
            exe=exe,
            cmdline=[exe or name] if cmdline is None else cmdline,
            cwd=cwd,
            memory=memory,
            started=0.0,
            cpu=cpu,
            container=container,
        )

    return make
