"""The one version: `[project].version` of pyproject.toml, read by the program from the installed package."""

from __future__ import annotations

import logging
import tomllib
from pathlib import Path

import pytest

from tts_suite import __version__
from tts_suite.service import cli

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"


def test_the_version_is_the_one_of_pyproject() -> None:
    assert __version__ == tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"]


def test_the_cli_prints_the_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.parser().parse_args(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"tts-suite {__version__}"


def test_the_start_names_the_version_in_the_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(cli.uvicorn, "run", lambda app, **options: None)
    (tmp_path / "token").write_text("a-token", encoding="utf-8")
    arguments = cli.parser().parse_args(
        ["serve", "--config", str(tmp_path / "config.json"), "--token-file", str(tmp_path / "token")]
    )
    with caplog.at_level(logging.INFO, logger="tts_suite"):
        cli.serve(arguments)
    assert f"TTS-Suite {__version__}" in caplog.text
