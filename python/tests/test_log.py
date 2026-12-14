"""Scenario G-*: logging never leaks credentials and stays off stdout."""

from __future__ import annotations

import logging

import pytest

from mcp_multiauth.log import _Throttle, configure, redact_url

LOGGER = "mcp-multiauth"


@pytest.fixture(autouse=True)
def _restore_logger():
    logger = logging.getLogger(LOGGER)
    old_handlers = list(logger.handlers)
    old_level = logger.level
    old_propagate = logger.propagate
    yield
    for handler in logger.handlers:
        handler.close()
    logger.handlers[:] = old_handlers
    logger.setLevel(old_level)
    logger.propagate = old_propagate


def _record(message: str, level: int = logging.INFO) -> logging.LogRecord:
    return logging.LogRecord(LOGGER, level, __file__, 1, message, None, None)


def test_g01_redacts_user_and_password():
    url = "https://user:pass@example.com:8443/mcp?x=1"
    assert redact_url(url) == "https://***@example.com:8443/mcp?x=1"


def test_g02_redacts_username_only_token():
    assert redact_url("https://token@example.com/sse") == "https://***@example.com/sse"


def test_g03_leaves_credential_free_url_untouched():
    url = "http://127.0.0.1:8080/mcp?key=value"
    assert redact_url(url) == url


def test_g04_configure_defaults_to_stderr_not_stdout(capsys):
    logger = configure("INFO")
    logger.info("stderr-only-marker")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "stderr-only-marker" in captured.err
    assert "mcp-multiauth" in captured.err


def test_g05_configure_level_and_file(tmp_path):
    path = tmp_path / "proxy.log"
    logger = configure("DEBUG", str(path))
    assert logger.level == logging.DEBUG
    logger.debug("file-marker %s", "value")
    for handler in logger.handlers:
        handler.flush()
    text = path.read_text()
    assert "DEBUG" in text
    assert "file-marker value" in text


def test_g06_unknown_level_falls_back_to_info(tmp_path):
    logger = configure("NOT-A-LEVEL", str(tmp_path / "x.log"))
    assert logger.level == logging.INFO


def test_g07_throttle_drops_duplicate_records():
    throttle = _Throttle(window=60.0)
    assert throttle.filter(_record("same")) is True
    assert throttle.filter(_record("same")) is False
    assert throttle.filter(_record("other")) is True
    assert throttle.filter(_record("same")) is False
    assert throttle.filter(_record("same", logging.WARNING)) is True


def test_g08_throttle_allows_again_after_window(monkeypatch):
    throttle = _Throttle(window=0.01)
    assert throttle.filter(_record("repeat")) is True
    assert throttle.filter(_record("repeat")) is False
    monkeypatch.setattr("mcp_multiauth.log.time.time", lambda: 10**12)
    assert throttle.filter(_record("repeat")) is True
