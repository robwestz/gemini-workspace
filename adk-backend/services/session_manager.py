"""Session service configuration for ADK backend."""

from google.adk.sessions import InMemorySessionService

from config import config


def create_session_service(use_sqlite: bool = True):
    """Create the appropriate session service.

    Args:
        use_sqlite: If True, use SQLite for persistence. If False, use in-memory.

    Returns:
        A session service instance.
    """
    if use_sqlite:
        try:
            from google.adk.sessions.sqlite_session_service import SqliteSessionService

            db_path = str(config.workspace_root / config.session_db_path)
            return SqliteSessionService(db_url=f"sqlite:///{db_path}")
        except ImportError:
            pass
    return InMemorySessionService()
