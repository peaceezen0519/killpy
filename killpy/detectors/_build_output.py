"""Tell Python build output apart from other folders named ``build`` or ``dist``.

JavaScript, Java and many other projects also use these two names, and some
projects keep source files in them.  Deleting those would lose work, so a
``build``/``dist`` folder only counts as an artifact when all of this is true:

* it is next to a Python project file (``pyproject.toml``, ``setup.py`` …);
* it is not a Python package itself (it has no ``__init__.py``);
* git does not track any file in it.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterable
from pathlib import Path

#: Folder names that are only build output in some projects.
BUILD_DIR_NAMES: frozenset[str] = frozenset({"dist", "build"})

_PROJECT_FILES = frozenset({"pyproject.toml", "setup.py", "setup.cfg"})
_GIT_TIMEOUT_SECONDS = 10


def has_project_file(filenames: Iterable[str]) -> bool:
    """Return True when *filenames* contains a Python project file."""
    return not _PROJECT_FILES.isdisjoint(filenames)


def _has_tracked_files(path: Path) -> bool:
    """Return True when git tracks at least one file inside *path*."""
    if not any((parent / ".git").exists() for parent in path.resolve().parents):
        return False
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "ls-files", "--", "."],
            capture_output=True,
            check=False,
            timeout=_GIT_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        return False  # git is not installed
    except (OSError, subprocess.SubprocessError):
        return True  # cannot tell: keep the folder
    return bool(result.stdout.strip())


def is_build_output(path: Path, siblings: Iterable[str]) -> bool:
    """Return True when the ``build``/``dist`` folder *path* can be rebuilt.

    *siblings* are the names of the files next to the folder.
    """
    return (
        has_project_file(siblings)
        and not (path / "__init__.py").exists()
        and not _has_tracked_files(path)
    )
