"""LLM client for analysis. Calls OpenAI Chat Completions (gpt-4o-mini) with user prompt + cached issues."""

import os
from typing import Any

from openai import OpenAI, APIError, APIConnectionError, RateLimitError

DEFAULT_MODEL = "gpt-4o-mini"
MAX_ISSUES = 20

# Sentinel prefixes for main to map to friendly user messages
ERROR_MISSING_KEY = "Error: OPENAI_API_KEY is not set."
ERROR_QUOTA = "Error: QUOTA_EXCEEDED"
ERROR_NETWORK = "Error: NETWORK_ERROR"
ERROR_API = "Error: API_ERROR"


def _format_issues(issues: list[Any]) -> str:
    """Format up to MAX_ISSUES issues as title + body text."""
    lines = []
    for i, issue in enumerate(issues[:MAX_ISSUES]):
        if isinstance(issue, dict):
            title = issue.get("title") or "(no title)"
            body = issue.get("body") or "(no body)"
        else:
            title = getattr(issue, "title", "(no title)") or "(no title)"
            body = getattr(issue, "body", None) or "(no body)"
        lines.append(f"--- Issue {i + 1} ---\nTitle: {title}\n\nBody:\n{body}\n")
    return "\n".join(lines) if lines else "(no issues provided)"


def analyze_issues(prompt: str, issues: list[Any]) -> str:
    """
    Send the user prompt and up to 20 issues (title + body) to OpenAI chat completion.
    Returns the assistant reply text, or a sentinel/readable error string on failure.
    """
    if not prompt or not prompt.strip():
        return "Error: Prompt cannot be empty."

    if not (os.environ.get("OPENAI_API_KEY") or "").strip():
        return ERROR_MISSING_KEY

    issues_text = _format_issues(issues)
    user_content = f"{prompt.strip()}\n\n--- Issues ---\n\n{issues_text}"

    try:
        client = OpenAI()
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[
                {"role": "user", "content": user_content},
            ],
        )
    except RateLimitError as e:
        msg = (getattr(e, "message", None) or str(e) or "").lower()
        if "quota" in msg or "429" in msg or "insufficient" in msg:
            return ERROR_QUOTA
        return f"Error: OpenAI rate limit exceeded. {getattr(e, 'message', None) or str(e) or 'Please try again later.'}"
    except APIConnectionError as e:
        return ERROR_NETWORK
    except APIError as e:
        msg = (getattr(e, "message", None) or str(e) or "").lower()
        if "quota" in msg or "429" in msg or "insufficient" in msg:
            return ERROR_QUOTA
        return f"{ERROR_API} {getattr(e, 'message', None) or str(e)}"
    except Exception as e:
        return f"Error: {type(e).__name__}: {str(e)}"

    choice = response.choices[0] if response.choices else None
    if not choice or not getattr(choice.message, "content", None):
        return "Error: No response content from the model."

    return (choice.message.content or "").strip()
