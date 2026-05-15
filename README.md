# Codebase Research Agent

A small Django REST API that researches a GitHub repository URL or local path and answers technical questions with file and line references.

The project was built for the CodeFusion AI senior backend take-home task. It focuses on a bounded tool-using agent, durable database records, and clear API behavior rather than UI polish.

## What It Does

- Accepts a public GitHub repository URL or a local repository path.
- Creates a persisted `ResearchSession` for the question.
- Uses repository tools (`list_files`, `search_code`, `read_file`, `get_file_summary`) and database tools (`save_finding`, `get_previous_findings`, `list_past_sessions`).
- Writes tool calls and findings while the session is running.
- Reads previous sessions/findings before re-exploring the repo.
- Returns a final answer with references to files and line ranges.
- Runs offline with a deterministic local synthesizer, and can optionally use an OpenAI-compatible chat completion endpoint for final answer synthesis.

## Tech Stack

- Python
- Django
- Django REST Framework
- SQLite by default
- Optional PostgreSQL via `DATABASE_URL`
- Optional OpenAI-compatible LLM via environment variables

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
```

Optional LLM configuration in `.env`:

```bash
LLM_API_KEY=your-key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=your-chat-model
```

If `LLM_API_KEY` or `LLM_MODEL` is empty, the app uses the local extractive synthesizer so the demo and tests remain runnable without external services.

## Generate Sample Records

The repo includes a small sample codebase at `sample_repos/task_service`.

```bash
python manage.py seed_demo
```

This runs the agent against the bundled sample repo and creates persisted `Repository`, `ResearchSession`, `Finding`, and `ToolCallLog` records.

## Run the API

```bash
python manage.py runserver
```

Create a research session against the bundled local repo:

```bash
curl -X POST http://127.0.0.1:8000/api/research-sessions/ \
  -H "Content-Type: application/json" \
  -d '{
    "local_path": "sample_repos/task_service",
    "question": "Where is retry backoff implemented and what strategies are supported?"
  }'
```

Create a research session against a GitHub repo:

```bash
curl -X POST http://127.0.0.1:8000/api/research-sessions/ \
  -H "Content-Type: application/json" \
  -d '{
    "repo_url": "https://github.com/tiangolo/fastapi",
    "question": "How does FastAPI handle dependency injection internally?"
  }'
```

Retrieve a session:

```bash
curl http://127.0.0.1:8000/api/research-sessions/1/
```

List sessions for a repository:

```bash
curl "http://127.0.0.1:8000/api/research-sessions/?repo=/absolute/path/to/sample_repos/task_service"
```

List repositories:

```bash
curl http://127.0.0.1:8000/api/repositories/
```

List past sessions through a repository record:

```bash
curl http://127.0.0.1:8000/api/repositories/1/sessions/
```

## API Summary

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/research-sessions/` | Start and complete a research session |
| `GET` | `/api/research-sessions/` | List sessions, optionally filtered by `repo` |
| `GET` | `/api/research-sessions/{id}/` | Retrieve answer, findings, and tool-call log |
| `GET` | `/api/repositories/` | List researched repositories |
| `GET` | `/api/repositories/{id}/sessions/` | List past sessions for one repository |

## Run Tests

```bash
python manage.py test
```

## Architecture Notes

The agent is intentionally synchronous for simplicity: the API request runs the bounded research loop and returns the completed session. A production version would move the agent run to Celery or a durable queue and return `202 Accepted` with polling.

The current repository exploration strategy is lightweight: it searches text files, ranks matching files, reads relevant ranges, stores findings, and synthesizes an answer from evidence. Large codebases are controlled by file-size, file-count, and tool-call limits in settings.

## Submission Notes

- `DECISIONS.md` explains the architecture, schema, trade-offs, and AI-assisted workflow.
- `docs/video_walkthrough_script.md` gives a 5-10 minute walkthrough outline for the required English video.
- `docs/project_overview_bn.pdf` is the Bangla project-understanding document.
