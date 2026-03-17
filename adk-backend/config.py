"""Configuration management for the ADK backend."""

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


class Config(BaseModel):
    """Application configuration loaded from environment."""

    # API Keys
    google_api_key: str = Field(default_factory=lambda: os.getenv("GOOGLE_API_KEY", ""))

    # Server
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000)

    # Paths
    workspace_root: Path = Field(
        default_factory=lambda: Path(
            os.getenv("WORKSPACE_ROOT", "C:/Users/robin/workspace/gemini-workspace")
        )
    )
    data_dir: Path = Field(default_factory=lambda: Path("data"))
    memory_dir: Path = Field(default_factory=lambda: Path("memory"))

    # Database
    session_db_path: str = Field(default="data/sessions.db")
    metrics_db_path: str = Field(default="data/metrics.db")

    # Models
    planning_model: str = Field(default="gemini-2.5-pro")
    implementation_model: str = Field(default="gemini-2.5-flash")
    fast_model: str = Field(default="gemini-2.5-flash-lite")

    # Monitoring (optional)
    sentry_dsn: str = Field(default_factory=lambda: os.getenv("SENTRY_DSN", ""))
    datadog_api_key: str = Field(default_factory=lambda: os.getenv("DD_API_KEY", ""))

    @property
    def session_db_url(self) -> str:
        return f"sqlite:///{self.workspace_root / self.session_db_path}"


config = Config()
