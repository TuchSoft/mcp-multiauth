"""Scenario CL-*: CLI parsing, exit codes and module entry point wiring."""

from __future__ import annotations

import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

from mcp_multiauth import __version__
from mcp_multiauth.cli import _parse_args, main


def test_cl01_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as exc:
        _parse_args(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "usage: mcp-multiauth" in out
    assert "--config" in out
    assert "account parameter" in out


def test_cl02_version_flag_reports_package_version(capsys):
    with pytest.raises(SystemExit) as exc:
        _parse_args(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"mcp-multiauth {__version__}"


def test_cl03_missing_config_is_usage_error(monkeypatch, capsys):
    monkeypatch.delenv("MCP_MULTIAUTH_CONFIG", raising=False)
    assert main([]) == 2
    err = capsys.readouterr().err
    assert err.startswith("error: no config file given")
    assert "MCP_MULTIAUTH_CONFIG" in err


def test_cl04_missing_config_file_is_reported(tmp_path, capsys):
    missing = tmp_path / "does-not-exist.json"
    assert main(["--config", str(missing)]) == 2
    err = capsys.readouterr().err
    assert "cannot read config file" in err
    assert str(missing) in err


def test_cl05_invalid_json_is_reported(tmp_path, capsys):
    path = tmp_path / "config.json"
    path.write_text("{ this is not json")
    assert main(["--config", str(path)]) == 2
    err = capsys.readouterr().err
    assert "is not valid JSON" in err
    assert str(path) in err


def test_cl06_config_env_var_is_honoured(monkeypatch, tmp_path, capsys):
    missing = tmp_path / "from-env.json"
    monkeypatch.setenv("MCP_MULTIAUTH_CONFIG", str(missing))
    assert main([]) == 2
    err = capsys.readouterr().err
    assert str(missing) in err


def test_cl07_module_entry_point_help():
    proc = subprocess.run(
        [sys.executable, "-m", "mcp_multiauth", "--help"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0
    assert "usage: mcp-multiauth" in proc.stdout
    assert proc.stderr == ""


def test_cl08_module_entry_point_propagates_exit_code(monkeypatch):
    monkeypatch.delenv("MCP_MULTIAUTH_CONFIG", raising=False)
    proc = subprocess.run(
        [sys.executable, "-m", "mcp_multiauth"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 2
    assert "no config file given" in proc.stderr


def test_cl09_version_matches_installed_metadata():
    try:
        dist_version = version("mcp-multiauth")
    except PackageNotFoundError:  # source tree without an installed dist
        pytest.skip("mcp-multiauth distribution metadata is not installed")
    from mcp_multiauth.proxy import VERSION

    assert __version__ == dist_version
    assert VERSION == __version__
