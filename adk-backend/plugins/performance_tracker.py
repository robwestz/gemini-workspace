"""Plugin that tracks execution performance metrics."""

import json
import logging
import time
from datetime import datetime
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


class PerformanceTrackerPlugin:
    """Tracks timing and performance metrics for agent executions."""

    def __init__(self):
        self._start_times: dict[str, float] = {}
        self._metrics: list[dict] = []

    def start_timer(self, operation_id: str) -> None:
        """Start timing an operation."""
        self._start_times[operation_id] = time.monotonic()

    def stop_timer(self, operation_id: str, metadata: Optional[dict] = None) -> float:
        """Stop timing and record the metric. Returns elapsed seconds."""
        if operation_id not in self._start_times:
            return 0.0

        elapsed = time.monotonic() - self._start_times.pop(operation_id)
        metric = {
            "timestamp": datetime.now().isoformat(),
            "operation": operation_id,
            "duration_seconds": round(elapsed, 3),
            **(metadata or {}),
        }
        self._metrics.append(metric)

        metrics_file = config.workspace_root / "memory" / "metrics" / "performance.jsonl"
        metrics_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(metrics_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(metric) + "\n")
        except IOError:
            pass

        return elapsed

    @property
    def recent_metrics(self) -> list[dict]:
        return self._metrics[-20:]
