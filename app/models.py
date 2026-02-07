"""Pydantic request/response models: ScanRequest, AnalyzeRequest, Issue."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl, Field


class ScanRequest(BaseModel):
    """Request to scan a repository for issues."""

    repo: str = Field(..., description="Repository in owner/name format")


class AnalyzeRequest(BaseModel):
    """Request to analyze repository issues with a custom prompt."""

    repo: str = Field(..., description="Repository in owner/name format")
    prompt: str = Field(..., description="Analysis prompt for the LLM")


class Issue(BaseModel):
    """GitHub issue representation."""

    id: int = Field(..., description="GitHub issue ID")
    title: str = Field(..., description="Issue title")
    body: Optional[str] = Field(None, description="Issue body (may be empty)")
    html_url: HttpUrl = Field(..., description="URL to the issue on GitHub")
    created_at: datetime = Field(..., description="When the issue was created")
