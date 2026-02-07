"""SQLite storage layer. Persists issues in issues.db (project root); init_db, save_issues, get_issues, repo_exists."""

import sqlite3
from pathlib import Path
from typing import Any

# Database file in project root
_DB_PATH = Path(__file__).resolve().parent.parent / "issues.db"


def _get_connection() -> sqlite3.Connection:
    """Return a connection to the database."""
    return sqlite3.connect(_DB_PATH)


def init_db() -> None:
    """Create the issues table if it does not exist."""
    with _get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS issues (
                repo TEXT NOT NULL,
                id INTEGER NOT NULL,
                title TEXT NOT NULL,
                body TEXT,
                html_url TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (repo, id)
            )
            """
        )
        conn.commit()


def _row_to_issue(row: tuple) -> dict[str, Any]:
    """Convert a database row to an issue dict."""
    return {
        "id": row[1],
        "title": row[2],
        "body": row[3],
        "html_url": row[4],
        "created_at": row[5],
    }


def _normalize_issue(issue: Any) -> tuple[Any, str, Any, str, str]:
    """Extract (id, title, body, html_url, created_at) from an issue object or dict."""
    if isinstance(issue, dict):
        raw_id = issue.get("id")
        title = issue.get("title") or ""
        body = issue.get("body")
        html_url = issue.get("html_url") or ""
        created = issue.get("created_at")
    else:
        raw_id = getattr(issue, "id", None)
        title = getattr(issue, "title", "") or ""
        body = getattr(issue, "body", None)
        html_url = str(getattr(issue, "html_url", "") or "")
        created = getattr(issue, "created_at", None)
    created_at_text = created.isoformat() if hasattr(created, "isoformat") else (str(created) if created else "")
    return (raw_id, title, body or "", html_url, created_at_text)


def save_issues(repo: str, issues: list) -> None:
    """
    Save issues for a repo. Replaces any existing issues for that repo.
    Each issue must have: id, title, body, html_url, created_at (object or dict).
    """
    with _get_connection() as conn:
        conn.execute("DELETE FROM issues WHERE repo = ?", (repo,))
        for issue in issues:
            raw_id, title, body, html_url, created_at = _normalize_issue(issue)
            conn.execute(
                """
                INSERT INTO issues (repo, id, title, body, html_url, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (repo, raw_id, title, body, html_url, created_at),
            )
        conn.commit()


def get_issues(repo: str) -> list[dict[str, Any]]:
    """Return all stored issues for the given repo (as list of dicts)."""
    with _get_connection() as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT repo, id, title, body, html_url, created_at FROM issues WHERE repo = ? ORDER BY id",
            (repo,),
        )
        rows = cur.fetchall()
    return [_row_to_issue(tuple(r)) for r in rows]


def repo_exists(repo: str) -> bool:
    """Return True if any issues are stored for the given repo."""
    with _get_connection() as conn:
        cur = conn.execute(
            "SELECT 1 FROM issues WHERE repo = ? LIMIT 1",
            (repo,),
        )
        return cur.fetchone() is not None
