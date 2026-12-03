"""Minimal metadata-only SQLite audit trail for the NOVA API bridge."""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def record_api_event(
    task: str,
    request_id: str,
    client_ip: str,
    outcome: str,
    http_status: int,
    elapsed_ms: int,
) -> bool:
    """Persist request metadata only; never store payloads, tokens or agent seeds."""
    db_path = Path(os.getenv("NOVA_AUDIT_DB_PATH", "data/nova_audit.sqlite3"))
    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(db_path, timeout=5) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS api_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    task TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    client_ip TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    http_status INTEGER NOT NULL,
                    elapsed_ms INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                """
                INSERT INTO api_events
                (occurred_at, task, request_id, client_ip, outcome, http_status, elapsed_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    task[:40], request_id[:120], client_ip[:64],
                    outcome[:60], int(http_status), max(0, int(elapsed_ms)),
                ),
            )
        return True
    except (OSError, sqlite3.Error):
        return False
