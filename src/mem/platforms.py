"""The operating systems mem reads memory and processes on, which it reads in different ways."""

import platform
from enum import Enum


class Platform(Enum):
    MAC = "macOS"
    LINUX = "Linux"


def current() -> Platform:
    """The system mem is running on. mem reads every system but macOS as it reads Linux."""
    return Platform.MAC if platform.system() == "Darwin" else Platform.LINUX
