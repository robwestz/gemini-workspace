"""Tests for custom tools (memory_tools and metrics_tools)."""

import json
from datetime import datetime
from unittest.mock import patch

import pytest


class TestSaveLesson:
    """Tests for save_lesson tool function."""

    @pytest.mark.asyncio
    async def test_save_lesson_to_existing_category(self, patched_config, temp_workspace):
        """Lesson is appended under the correct category section."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import save_lesson

            result = await save_lesson(
                category="Architecture",
                lesson="SQLite is sufficient for local dev",
            )

        assert "saved" in result.lower()
        content = (temp_workspace / "memory" / "lessons.md").read_text(encoding="utf-8")
        assert "SQLite is sufficient for local dev" in content
        assert "## Architecture" in content

    @pytest.mark.asyncio
    async def test_save_lesson_creates_new_category(self, patched_config, temp_workspace):
        """New category section is created if it doesn't exist."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import save_lesson

            result = await save_lesson(
                category="Security",
                lesson="Always validate API keys before use",
            )

        content = (temp_workspace / "memory" / "lessons.md").read_text(encoding="utf-8")
        assert "## Security" in content
        assert "Always validate API keys before use" in content

    @pytest.mark.asyncio
    async def test_save_lesson_with_context(self, patched_config, temp_workspace):
        """Context info is appended to the lesson entry."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import save_lesson

            await save_lesson(
                category="Errors",
                lesson="Handle TimeoutError in API calls",
                context_info="Discovered during load testing",
            )

        content = (temp_workspace / "memory" / "lessons.md").read_text(encoding="utf-8")
        assert "Discovered during load testing" in content

    @pytest.mark.asyncio
    async def test_save_lesson_includes_timestamp(self, patched_config, temp_workspace):
        """Each lesson entry has a timestamp."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import save_lesson

            await save_lesson(category="Architecture", lesson="Test timestamp")

        content = (temp_workspace / "memory" / "lessons.md").read_text(encoding="utf-8")
        today = datetime.now().strftime("%Y-%m-%d")
        assert today in content


class TestSaveDecision:
    """Tests for save_decision tool function."""

    @pytest.mark.asyncio
    async def test_creates_decision_file(self, patched_config, temp_workspace):
        """Decision file is created in memory/decisions/ with correct format."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import save_decision

            result = await save_decision(
                title="Use SQLite for sessions",
                decision="We will use SQLite for local session storage",
                alternatives="PostgreSQL, Redis, in-memory",
                rationale="Simple, no extra deps, sufficient for local dev",
            )

        assert "recorded" in result.lower()
        decisions_dir = temp_workspace / "memory" / "decisions"
        files = list(decisions_dir.glob("*.md"))
        assert len(files) == 1

        content = files[0].read_text(encoding="utf-8")
        assert "# Use SQLite for sessions" in content
        assert "SQLite for local session storage" in content
        assert "PostgreSQL, Redis, in-memory" in content
        assert "Simple, no extra deps" in content

    @pytest.mark.asyncio
    async def test_decision_slug_in_filename(self, patched_config, temp_workspace):
        """Filename uses date + slugified title."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import save_decision

            await save_decision(
                title="Choose FastAPI Over Flask",
                decision="FastAPI",
                alternatives="Flask, Django",
                rationale="Async support",
            )

        decisions_dir = temp_workspace / "memory" / "decisions"
        files = list(decisions_dir.glob("*.md"))
        assert any("choose-fastapi-over-flask" in f.name for f in files)

    @pytest.mark.asyncio
    async def test_decision_with_constraints_and_reversibility(
        self, patched_config, temp_workspace
    ):
        """Optional fields are included when provided."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import save_decision

            await save_decision(
                title="Model selection",
                decision="Use Pro for planning",
                alternatives="Flash for everything",
                rationale="Better reasoning",
                constraints="Token budget: 1M/day",
                reversibility="If Flash quality improves sufficiently",
            )

        decisions_dir = temp_workspace / "memory" / "decisions"
        content = list(decisions_dir.glob("*.md"))[0].read_text(encoding="utf-8")
        assert "Token budget: 1M/day" in content
        assert "If Flash quality improves sufficiently" in content


class TestLogActivity:
    """Tests for log_session_activity tool function."""

    @pytest.mark.asyncio
    async def test_log_appends_entry(self, patched_config, temp_workspace):
        """Activity is appended to log.md."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import log_session_activity

            result = await log_session_activity(activity="Started ADK backend")

        assert "logged" in result.lower()
        content = (temp_workspace / "memory" / "log.md").read_text(encoding="utf-8")
        assert "Started ADK backend" in content

    @pytest.mark.asyncio
    async def test_log_with_tags(self, patched_config, temp_workspace):
        """Tags are formatted as @tag in the log entry."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import log_session_activity

            await log_session_activity(
                activity="Deployed v1.0", tags="deploy, production"
            )

        content = (temp_workspace / "memory" / "log.md").read_text(encoding="utf-8")
        assert "@deploy" in content
        assert "@production" in content

    @pytest.mark.asyncio
    async def test_multiple_log_entries(self, patched_config, temp_workspace):
        """Multiple entries accumulate in the log."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import log_session_activity

            await log_session_activity(activity="Step 1")
            await log_session_activity(activity="Step 2")
            await log_session_activity(activity="Step 3")

        content = (temp_workspace / "memory" / "log.md").read_text(encoding="utf-8")
        assert "Step 1" in content
        assert "Step 2" in content
        assert "Step 3" in content


class TestReadRecentLog:
    """Tests for read_recent_log tool function."""

    @pytest.mark.asyncio
    async def test_read_empty_log(self, patched_config, temp_workspace):
        """Returns appropriate message when no entries exist."""
        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import read_recent_log

            result = await read_recent_log()

        assert "no log entries" in result.lower()

    @pytest.mark.asyncio
    async def test_read_recent_entries(self, patched_config, temp_workspace):
        """Returns only the N most recent entries."""
        log_file = temp_workspace / "memory" / "log.md"
        entries = "\n".join(
            f"- [2026-03-17 {10+i}:00] Entry {i}" for i in range(15)
        )
        log_file.write_text(f"# Session Log\n{entries}\n", encoding="utf-8")

        with patch("tools.memory_tools.config", patched_config):
            from tools.memory_tools import read_recent_log

            result = await read_recent_log(num_entries=5)

        assert "Entry 14" in result
        assert "Entry 10" in result
        assert "Entry 9" not in result


class TestRecordMetric:
    """Tests for record_metric tool function."""

    @pytest.mark.asyncio
    async def test_record_creates_jsonl_entry(self, patched_config, temp_workspace):
        """Metric is written as JSONL to metrics.jsonl."""
        with patch("tools.metrics_tools.config", patched_config):
            from tools.metrics_tools import record_metric

            result = await record_metric(
                metric_name="test_pass_rate", value=95.5, unit="percent"
            )

        assert "recorded" in result.lower()
        metrics_file = temp_workspace / "memory" / "metrics" / "metrics.jsonl"
        assert metrics_file.exists()

        line = metrics_file.read_text(encoding="utf-8").strip()
        data = json.loads(line)
        assert data["name"] == "test_pass_rate"
        assert data["value"] == 95.5
        assert data["unit"] == "percent"

    @pytest.mark.asyncio
    async def test_record_with_tags(self, patched_config, temp_workspace):
        """Tags are stored as a list."""
        with patch("tools.metrics_tools.config", patched_config):
            from tools.metrics_tools import record_metric

            await record_metric(
                metric_name="build_time", value=12.3, unit="seconds", tags="ci, main"
            )

        metrics_file = temp_workspace / "memory" / "metrics" / "metrics.jsonl"
        data = json.loads(metrics_file.read_text(encoding="utf-8").strip())
        assert data["tags"] == ["ci", "main"]

    @pytest.mark.asyncio
    async def test_record_appends_multiple(self, patched_config, temp_workspace):
        """Multiple metrics are appended as separate JSONL lines."""
        with patch("tools.metrics_tools.config", patched_config):
            from tools.metrics_tools import record_metric

            await record_metric(metric_name="m1", value=1.0)
            await record_metric(metric_name="m2", value=2.0)
            await record_metric(metric_name="m1", value=3.0)

        metrics_file = temp_workspace / "memory" / "metrics" / "metrics.jsonl"
        lines = [l for l in metrics_file.read_text(encoding="utf-8").strip().split("\n") if l]
        assert len(lines) == 3


class TestGetMetricSummary:
    """Tests for get_metric_summary tool function."""

    @pytest.mark.asyncio
    async def test_summary_no_file(self, patched_config, temp_workspace):
        """Returns appropriate message when no metrics file exists."""
        with patch("tools.metrics_tools.config", patched_config):
            from tools.metrics_tools import get_metric_summary

            result = await get_metric_summary(metric_name="nonexistent")

        assert "no metrics" in result.lower()

    @pytest.mark.asyncio
    async def test_summary_no_matching_metric(self, patched_config, temp_workspace):
        """Returns appropriate message when metric name has no entries."""
        metrics_file = temp_workspace / "memory" / "metrics" / "metrics.jsonl"
        entry = json.dumps({"name": "other_metric", "value": 1.0, "unit": "count"})
        metrics_file.write_text(entry + "\n", encoding="utf-8")

        with patch("tools.metrics_tools.config", patched_config):
            from tools.metrics_tools import get_metric_summary

            result = await get_metric_summary(metric_name="missing_metric")

        assert "no entries" in result.lower()

    @pytest.mark.asyncio
    async def test_summary_calculates_stats(self, patched_config, temp_workspace):
        """Summary returns correct avg/min/max/latest."""
        metrics_file = temp_workspace / "memory" / "metrics" / "metrics.jsonl"
        entries = []
        for v in [10.0, 20.0, 30.0, 40.0, 50.0]:
            entries.append(json.dumps({
                "timestamp": "2026-03-17T12:00:00",
                "name": "build_time",
                "value": v,
                "unit": "seconds",
            }))
        metrics_file.write_text("\n".join(entries) + "\n", encoding="utf-8")

        with patch("tools.metrics_tools.config", patched_config):
            from tools.metrics_tools import get_metric_summary

            result = await get_metric_summary(metric_name="build_time")

        assert "30.00" in result  # average
        assert "10.00" in result  # min
        assert "50.00" in result  # max
        assert "seconds" in result
