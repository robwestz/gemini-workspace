"""SandboxRunner — hypothesis testing via benchmarking and A/B comparison."""

import logging
import statistics
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from config import config

logger = logging.getLogger(__name__)


@dataclass
class BenchmarkResult:
    command: str
    iterations: int
    times_seconds: list[float]
    mean: float
    median: float
    std_dev: float
    exit_codes: list[int]
    success_rate: float


@dataclass
class ComparisonPlan:
    branch_a: str
    branch_b: str
    measurements: list[str]
    description: str


@dataclass
class ComparisonReport:
    baseline: BenchmarkResult
    candidate: BenchmarkResult
    speedup_ratio: float  # >1 means candidate is faster
    regression: bool  # True if candidate is >10% slower
    recommendation: str


class SandboxRunner:
    """Orchestrates benchmark commands and collects timing data for comparison."""

    def __init__(self, working_dir: Optional[Path] = None):
        self._working_dir = working_dir or config.workspace_root

    def prepare_comparison(
        self, branch_a: str, branch_b: str
    ) -> ComparisonPlan:
        """Define what to measure when comparing two branches.

        Args:
            branch_a: Baseline branch name.
            branch_b: Candidate branch name.

        Returns:
            ComparisonPlan describing the measurements to take.
        """
        measurements = [
            "execution_time",
            "exit_code",
            "success_rate",
            "time_variance",
        ]

        return ComparisonPlan(
            branch_a=branch_a,
            branch_b=branch_b,
            measurements=measurements,
            description=(
                f"A/B comparison between '{branch_a}' (baseline) and "
                f"'{branch_b}' (candidate). Each branch will be benchmarked "
                f"with the same command, and results compared on: "
                f"{', '.join(measurements)}."
            ),
        )

    def run_benchmark(
        self, command: str, iterations: int = 3, timeout: int = 300
    ) -> BenchmarkResult:
        """Run a command multiple times and collect timing statistics.

        Args:
            command: Shell command to execute.
            iterations: Number of times to run (default: 3).
            timeout: Timeout per iteration in seconds (default: 300).

        Returns:
            BenchmarkResult with timing stats and success rates.
        """
        times: list[float] = []
        exit_codes: list[int] = []

        for i in range(iterations):
            logger.info(f"Benchmark iteration {i + 1}/{iterations}: {command}")
            start = time.monotonic()
            try:
                result = subprocess.run(
                    command,
                    shell=True,
                    cwd=str(self._working_dir),
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
                elapsed = time.monotonic() - start
                times.append(round(elapsed, 4))
                exit_codes.append(result.returncode)
            except subprocess.TimeoutExpired:
                elapsed = time.monotonic() - start
                times.append(round(elapsed, 4))
                exit_codes.append(-1)
                logger.warning(
                    f"Iteration {i + 1} timed out after {timeout}s."
                )
            except Exception as e:
                elapsed = time.monotonic() - start
                times.append(round(elapsed, 4))
                exit_codes.append(-2)
                logger.error(f"Iteration {i + 1} failed: {e}")

        successes = sum(1 for c in exit_codes if c == 0)
        mean_time = statistics.mean(times) if times else 0.0
        median_time = statistics.median(times) if times else 0.0
        std_dev = statistics.stdev(times) if len(times) >= 2 else 0.0

        return BenchmarkResult(
            command=command,
            iterations=iterations,
            times_seconds=times,
            mean=round(mean_time, 4),
            median=round(median_time, 4),
            std_dev=round(std_dev, 4),
            exit_codes=exit_codes,
            success_rate=round(successes / max(len(exit_codes), 1), 3),
        )

    def compare_results(
        self, baseline: BenchmarkResult, candidate: BenchmarkResult
    ) -> ComparisonReport:
        """Produce a statistical comparison between baseline and candidate.

        Args:
            baseline: BenchmarkResult for the baseline run.
            candidate: BenchmarkResult for the candidate run.

        Returns:
            ComparisonReport with speedup ratio and recommendation.
        """
        if baseline.mean == 0:
            speedup = 1.0
        else:
            speedup = round(baseline.mean / max(candidate.mean, 0.0001), 3)

        regression = speedup < 0.9  # candidate is >10% slower

        # Build recommendation
        if candidate.success_rate < baseline.success_rate:
            recommendation = (
                f"REJECT: Candidate has lower success rate "
                f"({candidate.success_rate:.0%} vs {baseline.success_rate:.0%})."
            )
        elif regression:
            slowdown_pct = round((1 - speedup) * 100, 1)
            recommendation = (
                f"CAUTION: Candidate is {slowdown_pct}% slower than baseline "
                f"(mean {candidate.mean:.3f}s vs {baseline.mean:.3f}s). "
                f"Consider profiling for performance regressions."
            )
        elif speedup > 1.1:
            improvement_pct = round((speedup - 1) * 100, 1)
            recommendation = (
                f"ACCEPT: Candidate is {improvement_pct}% faster than baseline "
                f"(mean {candidate.mean:.3f}s vs {baseline.mean:.3f}s)."
            )
        else:
            recommendation = (
                f"NEUTRAL: Performance is comparable "
                f"(speedup ratio: {speedup:.2f}x). "
                f"No significant difference detected."
            )

        return ComparisonReport(
            baseline=baseline,
            candidate=candidate,
            speedup_ratio=speedup,
            regression=regression,
            recommendation=recommendation,
        )
