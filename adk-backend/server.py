"""FastAPI + A2A server entry point for the ADK backend.

Start with: uvicorn server:app --host 127.0.0.1 --port 8000
"""

import logging
import os
import sys

from dotenv import load_dotenv

load_dotenv()

import structlog
from google.adk.a2a.utils.agent_to_a2a import to_a2a

from agents.root_agent import root_agent

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
)

logger = structlog.get_logger()

# Create A2A-compatible application
app = to_a2a(
    root_agent,
    port=int(os.getenv("PORT", "8000")),
)

logger.info("ADK backend started", port=os.getenv("PORT", "8000"))
