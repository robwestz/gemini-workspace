"""Shared test fixtures for ADK backend tests."""

import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest


@pytest.fixture
def temp_workspace(tmp_path):
    """Create a temporary workspace structure mirroring production layout."""
    memory_dir = tmp_path / "memory"
    memory_dir.mkdir()
    (memory_dir / "decisions").mkdir()
    (memory_dir / "metrics").mkdir()
    (memory_dir / "knowledge").mkdir()

    log_file = memory_dir / "log.md"
    log_file.write_text("# Session Log\n", encoding="utf-8")

    lessons_file = memory_dir / "lessons.md"
    lessons_file.write_text(
        "# Lessons\n\n## Architecture\n\n## Errors\n\n## Performance\n",
        encoding="utf-8",
    )

    data_dir = tmp_path / "data"
    data_dir.mkdir()

    return tmp_path


@pytest.fixture
def patched_config(temp_workspace):
    """Patch the global config to use the temp workspace."""
    with patch("config.config") as mock_config:
        mock_config.workspace_root = temp_workspace
        mock_config.data_dir = temp_workspace / "data"
        mock_config.memory_dir = temp_workspace / "memory"
        mock_config.session_db_path = "data/sessions.db"
        mock_config.google_api_key = "test-key"
        mock_config.host = "127.0.0.1"
        mock_config.port = 8000
        mock_config.planning_model = "gemini-2.5-pro"
        mock_config.implementation_model = "gemini-2.5-flash"
        mock_config.fast_model = "gemini-2.5-flash-lite"
        mock_config.sentry_dsn = ""
        mock_config.datadog_api_key = ""
        mock_config.session_db_url = f"sqlite:///{temp_workspace / 'data' / 'sessions.db'}"
        yield mock_config
