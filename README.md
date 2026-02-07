# GithubIssueAnalyser

A FastAPI backend that scans a GitHub repo’s open issues, caches them locally, and runs LLM-based analysis on demand—no frontend; API only.

---

## Project structure (what each file does)

| File | Purpose |
|------|--------|
| `app/main.py` | FastAPI app and routes: `GET /`, `GET /health`, `POST /scan`, `POST /analyze`. |
| `app/github_client.py` | Fetches open issues (excludes PRs) from GitHub REST API v3 with pagination. |
| `app/storage.py` | SQLite persistence: `issues.db` in project root; `init_db`, `save_issues`, `get_issues`, `repo_exists`. |
| `app/llm_client.py` | OpenAI Chat Completions (gpt-4o-mini): formats issues + user prompt and returns analysis or error message. |
| `app/models.py` | Pydantic models: `ScanRequest`, `AnalyzeRequest`, `Issue`. |

---

## How to run the server (Windows)

**Prerequisites:** Python 3.10+ (e.g. from [python.org](https://www.python.org/downloads/)). For `/analyze`, an OpenAI API key is required.

```powershell
# From the project root (folder containing app/)
cd path\to\GithubIssueAnalyser

# Optional: use a virtual environment
py -m venv .venv
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set OpenAI API key (required for POST /analyze)
$env:OPENAI_API_KEY = "your-key-here"

# Start the server
py -m uvicorn app.main:app --reload
```

Server: **http://127.0.0.1:8000**. Interactive API docs (Swagger UI): **http://127.0.0.1:8000/docs**.

---

## Testing with Swagger UI

1. Open **http://127.0.0.1:8000/docs** in your browser.
2. **POST /scan** — Try it out → body: `{"repo": "owner/repo"}` (e.g. `"microsoft/vscode"`) → Execute. This fetches open issues and caches them.
3. **POST /analyze** — Try it out → body: `{"repo": "owner/repo", "prompt": "Summarize the main themes."}` (use the same `repo` as in step 2) → Execute. You get `{"analysis": "..."}` with the LLM output or a friendly error message.

If the repo has no open issues, `/scan` still returns success with `issues_fetched: 0`; `/analyze` then returns 404 with “No issues found for this repo.”

---

## API endpoints (quick reference)

- **GET /** — Welcome message.
- **GET /health** — Health check (`{"status": "ok"}`).
- **POST /scan** — Body: `{"repo": "owner/repo"}`. Fetches open issues from GitHub and caches them in SQLite.
- **POST /analyze** — Body: `{"repo": "owner/repo", "prompt": "..."}`. Analyzes cached issues with the LLM. Call `/scan` first. On LLM errors (missing key, quota, network), returns **200** with `{"analysis": "<friendly error message>"}` instead of 5xx.

---

## Why local SQLite storage?

- **Zero setup:** Single file (`issues.db`) in the project root; no separate database server or credentials.
- **Portable:** Same behaviour on any OS; the DB travels with the project.
- **Enough for this app:** Scan-and-analyze usage fits SQLite’s concurrency and size limits.
- **Simple:** Stdlib `sqlite3` and one table keyed by `(repo, id)`.

For high concurrency or multi-process scaling, a client–server DB (e.g. PostgreSQL) would be a better fit.

---

## OpenAI and quota limits

Analysis uses **OpenAI’s gpt-4o-mini** via the Chat Completions API. If `OPENAI_API_KEY` is missing, or the account hits **rate or quota limits** (e.g. 429 / insufficient_quota), the `/analyze` endpoint still returns **200** with a body like:

```json
{"analysis": "LLM analysis unavailable due to API quota limits."}
```

So clients always get a consistent JSON shape; check the `analysis` text for success vs. a friendly error. Ensure your OpenAI account has available quota and that the key is set in the environment when running the server.

---

## AI prompts used

The app does **not** hardcode analysis prompts. The only prompt sent to the LLM is the **user-supplied `prompt`** in `POST /analyze`; the backend appends the cached issues (title + body, up to 20) and sends that as the user message.

**Example prompts used during development and testing:**

- *"Summarize the main themes and suggest priorities."*
- *"List potential bugs vs feature requests."*
- *"What are the top three issues to address first and why?"*

All analysis behaviour is driven by the caller’s prompt.
