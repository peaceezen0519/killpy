"""``--type`` and ``--older-than`` do what they say, or explain why not."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from killpy.__main__ import cli


@pytest.fixture
def project(tmp_path: Path) -> Path:
    for name in (".venv", "env"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "pyvenv.cfg").touch()
    for name in ("__pycache__", ".mypy_cache"):
        (tmp_path / name).mkdir()
    return tmp_path


def _list(project: Path, *args: str) -> set[str]:
    result = CliRunner().invoke(
        cli, ["list", "--path", str(project), "--quiet", "--json", *args]
    )
    assert result.exit_code == 0, result.output
    root = str(project.resolve())
    found = (e["absolute_path"] for e in json.loads(result.stdout))
    return {Path(p).name for p in found if p.startswith(root)}


@pytest.mark.parametrize(
    ("env_type", "expected"),
    [
        ("venv", {".venv", "env"}),
        ("VENV", {".venv", "env"}),
        (".venv", {".venv"}),
        ("pyvenv.cfg", {"env"}),
        ("cache", {"__pycache__", ".mypy_cache"}),
        ("__pycache__", {"__pycache__"}),
    ],
)
def test_list_accepts_the_types_it_prints(
    project: Path, env_type: str, expected: set[str]
) -> None:
    assert _list(project, "--type", env_type) == expected


def test_types_can_be_combined(project: Path) -> None:
    found = _list(project, "--type", ".venv", "--type", ".mypy_cache")
    assert found == {".venv", ".mypy_cache"}


def test_delete_accepts_the_types_list_prints(project: Path) -> None:
    result = CliRunner().invoke(
        cli, ["delete", "--path", str(project), "--type", ".venv", "--yes"]
    )
    assert result.exit_code == 0, result.output
    assert not (project / ".venv").exists()
    assert (project / "env").exists()


@pytest.mark.parametrize("command", [["list"], ["delete"], ["find", "requests"]])
def test_unknown_type_is_an_error(project: Path, command: list[str]) -> None:
    result = CliRunner().invoke(
        cli, [*command, "--path", str(project), "--type", "vevn"]
    )
    assert result.exit_code == 2
    assert "unknown type 'vevn'" in result.output
    assert "Did you mean 'venv'?" in result.output


@pytest.mark.parametrize("command", ["list", "delete"])
@pytest.mark.parametrize("days", ["-5", "9999999999"])
def test_impossible_number_of_days_is_an_error(
    project: Path, command: str, days: str
) -> None:
    result = CliRunner().invoke(
        cli, [command, "--path", str(project), "--older-than", days]
    )
    assert result.exit_code == 2
    assert "--older-than" in result.output
