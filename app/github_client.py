"""GitHub API client. Fetches open issues (no PRs) from GitHub REST API v3 with pagination."""

import re
from typing import Any

import requests

GITHUB_API_BASE = "https://api.github.com"


def _parse_link_header(link: str | None) -> str | None:
    """Extract next page URL from Link header, or None if no next page."""
    if not link:
        return None
    for part in link.split(","):
        part = part.strip()
        if 'rel="next"' in part:
            match = re.search(r"<([^>]+)>", part)
            return match.group(1) if match else None
    return None


def _issue_from_api(item: dict[str, Any]) -> dict[str, Any]:
    """Map GitHub API issue object to our issue shape (id, title, body, html_url, created_at)."""
    return {
        "id": item["id"],
        "title": item.get("title") or "",
        "body": item.get("body"),
        "html_url": item.get("html_url") or "",
        "created_at": item.get("created_at") or "",
    }


def fetch_open_issues(repo: str) -> list[dict[str, Any]]:
    """
    Fetch all open issues for a repository via GitHub REST API v3.
    Pull requests are excluded. Paginates with per_page=100.
    Returns list of dicts with keys: id, title, body, html_url, created_at.
    Raises on unrecoverable errors; returns empty list on 404/empty repo.
    """
    if not repo or "/" not in repo:
        return []

    url = f"{GITHUB_API_BASE}/repos/{repo}/issues"
    params = {"state": "open", "per_page": 100}
    headers = {"Accept": "application/vnd.github.v3+json"}

    all_issues: list[dict[str, Any]] = []

    while url:
        try:
            resp = requests.get(url, params=params if GITHUB_API_BASE in url else None, headers=headers, timeout=30)
        except requests.RequestException:
            raise

        if resp.status_code == 404:
            return []
        if resp.status_code == 403:
            msg = (resp.json() or {}).get("message", resp.text)
            if "rate limit" in msg.lower():
                raise RuntimeError("GitHub API rate limit exceeded")
            raise RuntimeError(f"GitHub API error: {msg}")
        if resp.status_code != 200:
            raise RuntimeError(f"GitHub API error: {resp.status_code} - {resp.text[:200]}")

        data = resp.json()
        if not isinstance(data, list):
            return all_issues

        for item in data:
            if "pull_request" in item and item["pull_request"] is not None:
                continue
            all_issues.append(_issue_from_api(item))

        url = _parse_link_header(resp.headers.get("Link"))
        params = None

    return all_issues
