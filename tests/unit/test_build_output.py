"""``build``/``dist`` folders are only artifacts of a Python project."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from killpy.detectors._shared_walk import walk_environments
from killpy.detectors.artifacts import ArtifactsDetector


def _found(root: Path) -> set[str]:
    """Scan *root* in both ways killpy knows; they must agree."""
    walked = {e.path.relative_to(root).as_posix() for e in _walk(root)}
    detected = {
        e.path.relative_to(root).as_posix() for e in ArtifactsDetector().detect(root)
    }
    assert walked == detected
    return walked


def _walk(root: Path):
    return walk_environments(root, {"artifacts"})


def _file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


@pytest.mark.parametrize("project_file", ["pyproject.toml", "setup.py", "setup.cfg"])
def test_build_output_of_a_python_project(tmp_path: Path, project_file: str) -> None:
    _file(tmp_path / "app" / project_file)
    _file(tmp_path / "app" / "build" / "lib" / "app.py")
    _file(tmp_path / "app" / "dist" / "app-1.0.tar.gz")
    assert _found(tmp_path) == {"app/build", "app/dist"}


@pytest.mark.parametrize("project_file", ["package.json", "pom.xml", "build.gradle"])
def test_other_projects_keep_their_folders(tmp_path: Path, project_file: str) -> None:
    _file(tmp_path / "web" / project_file)
    _file(tmp_path / "web" / "build" / "index.html")
    _file(tmp_path / "web" / "dist" / "app.js")
    assert _found(tmp_path) == set()


def test_package_named_build_is_kept(tmp_path: Path) -> None:
    _file(tmp_path / "pyproject.toml")
    _file(tmp_path / "build" / "__init__.py")
    assert _found(tmp_path) == set()


def test_folder_with_tracked_files_is_kept(tmp_path: Path) -> None:
    _file(tmp_path / "pyproject.toml")
    _file(tmp_path / "build" / "make_release.sh")
    _file(tmp_path / "dist" / "app-1.0.tar.gz")
    _git(tmp_path, "init")
    _git(tmp_path, "add", "pyproject.toml", "build")
    assert _found(tmp_path) == {"dist"}


def test_folder_is_kept_when_git_gives_no_answer(tmp_path: Path) -> None:
    _file(tmp_path / "pyproject.toml")
    _file(tmp_path / "build" / "out.bin")
    _git(tmp_path, "init")
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("git", 10)):
        assert _found(tmp_path) == set()


def test_works_without_git(tmp_path: Path) -> None:
    _file(tmp_path / "pyproject.toml")
    _file(tmp_path / "build" / "out.bin")
    _git(tmp_path, "init")
    with patch("subprocess.run", side_effect=FileNotFoundError("git")):
        assert _found(tmp_path) == {"build"}


def test_artifacts_inside_a_kept_folder_are_still_found(tmp_path: Path) -> None:
    _file(tmp_path / "build" / "tool" / "setup.py")
    _file(tmp_path / "build" / "tool" / "tool.egg-info" / "PKG-INFO")
    assert _found(tmp_path) == {"build/tool/tool.egg-info"}
