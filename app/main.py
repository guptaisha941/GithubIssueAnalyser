"""FastAPI application entry point. Defines routes: /, /health, POST /scan, POST /analyze."""

from fastapi import FastAPI, HTTPException

from app.github_client import fetch_open_issues
from app.llm_client import (
    ERROR_MISSING_KEY,
    ERROR_NETWORK,
    ERROR_QUOTA,
    analyze_issues,
)
from app.models import AnalyzeRequest, ScanRequest
from app.storage import get_issues, init_db, repo_exists, save_issues


def _friendly_llm_error(error_text: str) -> str:
    """Map LLM error response to a user-friendly message (200 body, not 502)."""
    if error_text == ERROR_MISSING_KEY or "OPENAI_API_KEY" in error_text:
        return "LLM analysis unavailable. Set OPENAI_API_KEY in your environment."
    if error_text == ERROR_QUOTA or "QUOTA" in error_text:
        return "LLM analysis unavailable due to API quota limits."
    if error_text == ERROR_NETWORK or "NETWORK" in error_text:
        return "LLM analysis unavailable due to network or connectivity issues."
    if error_text.strip().startswith("Error:"):
        return "LLM analysis unavailable due to an API error. Please try again later."
    return error_text

app = FastAPI(title="GithubIssueAnalyser")


@app.on_event("startup")
def startup():
    """Initialize database on startup."""
    init_db()


@app.get("/")
def root():
    """Placeholder root endpoint."""
    return {"message": "GithubIssueAnalyser API"}


@app.get("/health")
def health():
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/scan")
def scan(request: ScanRequest):
    """
    Fetch open issues from GitHub for the given repo and cache them in SQLite.
    """
    repo = (request.repo or "").strip()
    if not repo or "/" not in repo or repo.count("/") != 1:
        raise HTTPException(status_code=400, detail="Invalid repo: use owner/name format")

    try:
        issues = fetch_open_issues(repo)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail="Failed to fetch issues from GitHub")

    try:
        save_issues(repo, issues)
        cached_successfully = True
    except Exception:
        cached_successfully = False

    return {
        "repo": repo,
        "issues_fetched": len(issues),
        "cached_successfully": cached_successfully,
    }


@app.post("/analyze")
def analyze(request: AnalyzeRequest):
    """
    Analyze cached issues for the given repo using the provided prompt.
    Run POST /scan first to cache issues.
    """
    repo = (request.repo or "").strip()
    if not repo or "/" not in repo or repo.count("/") != 1:
        raise HTTPException(status_code=400, detail="Invalid repo: use owner/name format")

    if not repo_exists(repo):
        raise HTTPException(
            status_code=404,
            detail="Repo not scanned. Run POST /scan first to fetch and cache issues.",
        )

    issues = get_issues(repo)
    if not issues:
        raise HTTPException(
            status_code=404,
            detail="No issues found for this repo.",
        )

    analysis = analyze_issues(request.prompt or "", issues)
    if analysis.strip().startswith("Error:"):
        return {"analysis": _friendly_llm_error(analysis.strip())}

    return {"analysis": analysis}
