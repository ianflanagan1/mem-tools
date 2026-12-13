"""Claude Code sessions: which process is which session, where it works and when it was last used.

Claude Code writes ~/.claude/sessions/<pid>.json for each running session, with its id, working
directory, name and status. That isn't a documented format, so each field is read only if it's
there, and the last activity is also taken from the session's transcript under
~/.claude/projects, which is written on every message.
"""

import os
from dataclasses import dataclass
from pathlib import Path

import msgspec

from mem.model import Proc


@dataclass
class Session:
    pid: int
    session_id: str | None
    cwd: Path | None
    name: str | None
    busy: bool
    last_active: float | None
    entrypoint: str | None


def config_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def sessions(config: Path) -> dict[int, Session]:
    """The sessions recorded under config, by pid. A record that can't be read is skipped."""
    found: dict[int, Session] = {}
    for path in (config / "sessions").glob("*.json"):
        try:
            record = msgspec.json.decode(path.read_bytes(), type=dict[str, object])
        except (OSError, msgspec.DecodeError):
            continue
        pid = _pid(record.get("pid"))
        if pid is None:
            continue
        session_id = _text(record.get("sessionId"))
        updated = record.get("updatedAt")
        times = [updated / 1000] if isinstance(updated, int | float) else []
        if session_id and (transcript := _transcript(config, session_id)):
            times.append(transcript.stat().st_mtime)
        cwd = _text(record.get("cwd"))
        found[pid] = Session(
            pid=pid,
            session_id=session_id,
            cwd=Path(cwd) if cwd else None,
            name=_text(record.get("name")),
            busy=record.get("status") == "busy",
            last_active=max(times) if times else None,
            entrypoint=_text(record.get("entrypoint")),
        )
    return found


def _pid(value: object) -> int | None:
    """A record's pid, written as a number or as a string of digits; None when it's neither."""
    if isinstance(value, int | float):
        return int(value)
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _text(value: object) -> str | None:
    """A field that should be a string, or None when it's missing or isn't one."""
    return value if isinstance(value, str) else None


def _transcript(config: Path, session_id: str) -> Path | None:
    return next((config / "projects").glob(f"*/{session_id}.jsonl"), None)


def is_claude(proc: Proc) -> bool:
    """Whether a process is Claude Code, whether its native binary or its npm package."""
    if Path(proc.exe).name == "claude" or proc.name == "claude":
        return True
    return any("@anthropic-ai/claude-code" in arg for arg in proc.cmdline[:2])
