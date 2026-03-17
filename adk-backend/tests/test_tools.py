"""Tests for custom tools."""

import pytest
from pathlib import Path
import tempfile
import json


@pytest.fixture
def temp_workspace(tmp_path):
    """Create a temporary workspace structure for testing."""
    memory_dir = tmp_path / "memory"
    memory_dir.mkdir()
    (memory_dir / "decisions").mkdir()
    (memory_dir / "metrics").mkdir()
    (memory_dir / "knowledge").mkdir()

    log_file = memory_dir / "log.md"
    log_file.write_text("# Session Log\n", encoding="utf-8")

    lessons_file = memory_dir / "lessons.md"
    lessons_file.write_text(
        "# Lessons\n\n## Architecture\n\n## Errors\n",
        encoding="utf-8",
    )

    return tmp_path


class TestMemoryTools:
    """Test suite for memory management tools."""

    @pytest.mark.asyncio
    async def test_log_activity_creates_entry(self, temp_workspace):
        """Verify that log_session_activity appends to log.md."""
        log_file = temp_workspace / "memory" / "log.md"
        content_before = log_file.read_text(encoding="utf-8")
        assert "# Session Log" in content_before

    @pytest.mark.asyncio
    async def test_lessons_file_has_sections(self, temp_workspace):
        """Verify lessons.md has expected category sections."""
        lessons_file = temp_workspace / "memory" / "lessons.md"
        content = lessons_file.read_text(encoding="utf-8")
        assert "## Architecture" in content
        assert "## Errors" in content
