"""Tests for ADK backend plugins."""

import json
import time
from unittest.mock import MagicMock, patch

import pytest


class TestFailureLearningPlugin:
    """Tests for the FailureLearningPlugin."""

    def test_initial_state(self):
        """Plugin starts with zero failures."""
        with patch("plugins.failure_learning.config") as mock_config:
            from plugins.failure_learning import FailureLearningPlugin

            plugin = FailureLearningPlugin()
            assert plugin.total_failures == 0
            assert plugin.recent_failures == []

    @pytest.mark.asyncio
    async def test_on_tool_error_increments_count(self, patched_config):
        """Each error increments the failure counter."""
        with patch("plugins.failure_learning.config", patched_config):
            from plugins.failure_learning import FailureLearningPlugin

            plugin = FailureLearningPlugin()
            mock_tool = MagicMock()
            mock_tool.name = "test_tool"

            await plugin.on_tool_error(mock_tool, ValueError("bad input"))
            await plugin.on_tool_error(mock_tool, TypeError("wrong type"))

            assert plugin.total_failures == 2

    @pytest.mark.asyncio
    async def test_on_tool_error_writes_jsonl(self, patched_config, temp_workspace):
        """Failures are persisted to failures.jsonl."""
        with patch("plugins.failure_learning.config", patched_config):
            from plugins.failure_learning import FailureLearningPlugin

            plugin = FailureLearningPlugin()
            mock_tool = MagicMock()
            mock_tool.name = "broken_tool"

            await plugin.on_tool_error(mock_tool, RuntimeError("connection lost"))

        failure_file = temp_workspace / "memory" / "metrics" / "failures.jsonl"
        assert failure_file.exists()
        data = json.loads(failure_file.read_text(encoding="utf-8").strip())
        assert data["tool_name"] == "broken_tool"
        assert data["error_type"] == "RuntimeError"
        assert "connection lost" in data["error_message"]

    @pytest.mark.asyncio
    async def test_recent_failures_limited_to_10(self, patched_config):
        """recent_failures returns at most the last 10 entries."""
        with patch("plugins.failure_learning.config", patched_config):
            from plugins.failure_learning import FailureLearningPlugin

            plugin = FailureLearningPlugin()
            mock_tool = MagicMock()
            mock_tool.name = "tool"

            for i in range(15):
                await plugin.on_tool_error(mock_tool, ValueError(f"error {i}"))

            assert len(plugin.recent_failures) == 10
            assert plugin.recent_failures[0]["error_message"] == "error 5"


class TestPerformanceTrackerPlugin:
    """Tests for the PerformanceTrackerPlugin."""

    def test_initial_state(self):
        """Plugin starts with empty metrics."""
        with patch("plugins.performance_tracker.config") as mock_config:
            from plugins.performance_tracker import PerformanceTrackerPlugin

            tracker = PerformanceTrackerPlugin()
            assert tracker.recent_metrics == []

    def test_start_and_stop_timer(self, patched_config, temp_workspace):
        """Timer measures elapsed time correctly."""
        with patch("plugins.performance_tracker.config", patched_config):
            from plugins.performance_tracker import PerformanceTrackerPlugin

            tracker = PerformanceTrackerPlugin()
            tracker.start_timer("op1")
            time.sleep(0.05)
            elapsed = tracker.stop_timer("op1")

            assert elapsed >= 0.04  # Allow small timing variance
            assert len(tracker.recent_metrics) == 1
            assert tracker.recent_metrics[0]["operation"] == "op1"

    def test_stop_timer_unknown_operation(self, patched_config):
        """Stopping an unknown timer returns 0.0."""
        with patch("plugins.performance_tracker.config", patched_config):
            from plugins.performance_tracker import PerformanceTrackerPlugin

            tracker = PerformanceTrackerPlugin()
            result = tracker.stop_timer("nonexistent")
            assert result == 0.0

    def test_timer_writes_jsonl(self, patched_config, temp_workspace):
        """Performance metrics are persisted to performance.jsonl."""
        with patch("plugins.performance_tracker.config", patched_config):
            from plugins.performance_tracker import PerformanceTrackerPlugin

            tracker = PerformanceTrackerPlugin()
            tracker.start_timer("build")
            tracker.stop_timer("build", metadata={"branch": "main"})

        perf_file = temp_workspace / "memory" / "metrics" / "performance.jsonl"
        assert perf_file.exists()
        data = json.loads(perf_file.read_text(encoding="utf-8").strip())
        assert data["operation"] == "build"
        assert "duration_seconds" in data
        assert data["branch"] == "main"

    def test_recent_metrics_limited_to_20(self, patched_config):
        """recent_metrics returns at most the last 20 entries."""
        with patch("plugins.performance_tracker.config", patched_config):
            from plugins.performance_tracker import PerformanceTrackerPlugin

            tracker = PerformanceTrackerPlugin()
            for i in range(25):
                tracker.start_timer(f"op{i}")
                tracker.stop_timer(f"op{i}")

            assert len(tracker.recent_metrics) == 20
