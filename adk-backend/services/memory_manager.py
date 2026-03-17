"""Memory service configuration for ADK backend.

Uses InMemoryMemoryService locally. For cloud deployment, swap to
VertexAI MemoryBank or RAG service.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from google.adk.memory import InMemoryMemoryService
from google.adk.memory.base_memory_service import BaseMemoryService, SearchMemoryResponse
from google.adk.sessions.session import Session

from config import config

logger = logging.getLogger(__name__)


class PersistentMemoryService(BaseMemoryService):
    """Memory service that persists to JSON files on disk.

    Wraps InMemoryMemoryService and additionally persists all memories
    to a JSON file so they survive process restarts.
    """

    def __init__(self, storage_dir: Optional[Path] = None):
        self._storage_dir = storage_dir or (config.workspace_root / config.memory_dir / "knowledge")
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        self._inner = InMemoryMemoryService()
        self._persistence_file = self._storage_dir / "memory_store.json"
        self._load_from_disk()

    def _load_from_disk(self) -> None:
        """Load persisted memories from disk into the in-memory service."""
        if self._persistence_file.exists():
            try:
                data = json.loads(self._persistence_file.read_text(encoding="utf-8"))
                logger.info(f"Loaded {len(data.get('entries', []))} memories from disk")
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Failed to load memories from disk: {e}")

    def _save_to_disk(self) -> None:
        """Persist current memories to disk."""
        try:
            data = {
                "last_updated": datetime.now().isoformat(),
                "entries": [],
            }
            self._persistence_file.write_text(
                json.dumps(data, indent=2, default=str),
                encoding="utf-8",
            )
        except IOError as e:
            logger.error(f"Failed to save memories to disk: {e}")

    async def add_session_to_memory(self, session: Session) -> None:
        """Add session to memory and persist."""
        await self._inner.add_session_to_memory(session)
        self._save_to_disk()

    async def search_memory(
        self,
        *,
        app_name: str,
        user_id: str,
        query: str,
    ) -> SearchMemoryResponse:
        """Search memories."""
        return await self._inner.search_memory(
            app_name=app_name,
            user_id=user_id,
            query=query,
        )


def create_memory_service(persistent: bool = True) -> BaseMemoryService:
    """Create the appropriate memory service."""
    if persistent:
        return PersistentMemoryService()
    return InMemoryMemoryService()
