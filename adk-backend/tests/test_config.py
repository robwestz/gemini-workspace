"""Tests for configuration management."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest


class TestConfig:
    """Tests for the Config model."""

    def test_default_values(self):
        """Config has sensible defaults."""
        with patch.dict(os.environ, {}, clear=False):
            from config import Config

            cfg = Config()
            assert cfg.host == "127.0.0.1"
            assert cfg.port == 8000
            assert cfg.planning_model == "gemini-2.5-pro"
            assert cfg.implementation_model == "gemini-2.5-flash"
            assert cfg.fast_model == "gemini-2.5-flash-lite"

    def test_workspace_root_from_env(self):
        """WORKSPACE_ROOT env var overrides default."""
        with patch.dict(os.environ, {"WORKSPACE_ROOT": "/tmp/test-ws"}):
            from config import Config

            cfg = Config()
            assert cfg.workspace_root == Path("/tmp/test-ws")

    def test_session_db_url_property(self):
        """session_db_url combines workspace_root and session_db_path."""
        from config import Config

        cfg = Config(workspace_root=Path("/app"))
        assert "sqlite:///" in cfg.session_db_url
        assert "sessions.db" in cfg.session_db_url

    def test_google_api_key_from_env(self):
        """GOOGLE_API_KEY is loaded from environment."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key-123"}):
            from config import Config

            cfg = Config()
            assert cfg.google_api_key == "test-key-123"

    def test_monitoring_dsns_default_empty(self):
        """Monitoring DSNs default to empty strings."""
        with patch.dict(os.environ, {"SENTRY_DSN": "", "DD_API_KEY": ""}, clear=False):
            from config import Config

            cfg = Config()
            assert cfg.sentry_dsn == ""
            assert cfg.datadog_api_key == ""
