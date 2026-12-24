"""Folder names such as ``[old] app`` must not be read as rich markup."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner
from textual.widgets import DataTable, Label

from killpy.__main__ import cli
from killpy.cli import TableApp
from killpy.scanner import Scanner

# rich drops "[old]" from the text and stops with an error at "[/x]".
NAMES = ["[old] app", "a[/x]"]


@pytest.fixture(params=NAMES)
def project(request, tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setenv("COLUMNS", "500")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    venv = tmp_path / request.param / ".venv"
    site_packages = venv / "lib" / "python3.12" / "site-packages"
    (site_packages / "requests-2.0.dist-info").mkdir(parents=True)
    (site_packages / "requests-2.0.dist-info" / "METADATA").write_text(
        "Name: requests\nVersion: 2.0\n"
    )
    (venv / "pyvenv.cfg").write_text("home = /usr/bin\n")
    return tmp_path / request.param


@pytest.mark.parametrize(
    "args",
    [
        ["list", "--type", "venv"],
        ["doctor"],
        ["doctor", "--all"],
        ["find", "requests", "--type", "venv"],
        ["delete", "--type", "venv", "--dry-run"],
        ["delete", "--type", "venv", "--yes"],
    ],
    ids=" ".join,
)
def test_commands_print_the_real_path(project: Path, args: list[str]) -> None:
    result = CliRunner().invoke(cli, [*args, "--path", str(project)])
    assert result.exit_code == 0, result.output
    assert str(project / ".venv") in result.output


def test_delete_all_prints_the_real_path(project: Path) -> None:
    envs = Scanner(types={"venv"}).scan(project)
    envs[0].is_system_critical = True
    with patch("killpy.__main__.Scanner") as scanner:
        scanner.return_value.scan.return_value = envs
        skipped = CliRunner().invoke(cli, ["--path", str(project), "-D", "-y"])
        listed = CliRunner().invoke(cli, ["--path", str(project), "-D"], input="n\n")
        envs[0].is_system_critical = False
        listed = CliRunner().invoke(cli, ["--path", str(project), "-D"], input="n\n")
    for result in (skipped, listed):
        assert result.exit_code == 0, result.output
        assert str(project / ".venv") in result.output


def test_terminal_ui_shows_the_real_path(project: Path) -> None:
    env = Scanner(types={"venv"}).scan(project)[0]

    async def run() -> tuple[str, str]:
        with patch.object(TableApp, "on_mount"):
            app = TableApp(root_dir=project)
        async with app.run_test(size=(300, 40)) as pilot:
            table = app.query_one("#venv-table", DataTable)
            app.add_venv_environment(env)
            await pilot.pause()
            table.move_cursor(row=0)
            await pilot.pause()
            cell = table.get_cell_at((0, 0))
            label = app.query_one("#selected-path-label", Label)
            return str(cell), str(label.render())

    cell, label = asyncio.run(run())
    assert cell == f".../{project.name}/.venv"
    assert label == f"Selected: {env.path}"


def test_dry_run_is_marked(project: Path) -> None:
    result = CliRunner().invoke(
        cli, ["delete", "--path", str(project), "--type", "venv", "--dry-run"]
    )
    assert "[dry-run]" in result.output
