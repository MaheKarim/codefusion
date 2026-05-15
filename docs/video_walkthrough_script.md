# Video Walkthrough Script

Target length: 5-10 minutes. Record in English with Loom, YouTube unlisted, or a similar tool.

## 1. Quick Setup Context

- Explain that this is a Django REST API for researching codebases.
- Point out the core deliverables: `README.md`, `DECISIONS.md`, migrations, tests, and sample repo.
- Mention that SQLite is the default and an OpenAI-compatible LLM can be configured, but the demo runs offline.

## 2. Live API Demo

Start the server:

```bash
python manage.py runserver
```

Create a research session:

```bash
curl -X POST http://127.0.0.1:8000/api/research-sessions/ \
  -H "Content-Type: application/json" \
  -d '{
    "local_path": "sample_repos/task_service",
    "question": "Where is retry backoff implemented and what strategies are supported?"
  }'
```

Show that the response includes:

- `status: completed`
- `final_answer`
- `findings` with file paths and line ranges
- `tool_calls` showing `list_past_sessions`, `get_previous_findings`, `search_code`, `read_around`, and `save_finding`

Retrieve it again:

```bash
curl http://127.0.0.1:8000/api/research-sessions/1/
```

## 3. Database Records

Show one of these:

```bash
python manage.py seed_demo
```

or open Django admin after creating a superuser. Walk through:

- `Repository`
- `ResearchSession`
- `Finding`
- `ToolCallLog`

Explain that findings are reusable evidence, while tool logs are the audit trail.

## 4. Code Walkthrough

Suggested files to open:

- `research/models.py`: schema and relationships
- `research/services/agent.py`: bounded agent loop
- `research/services/explorer.py`: repository tools
- `research/services/tools.py`: database tools and tool logging
- `research/services/llm.py`: optional LLM synthesis and local fallback
- `research/views.py`: REST API entry points

## 5. Most Interesting Design Decision

Suggested explanation:

The key decision was to make all tool calls go through `ToolRunner`. This keeps the agent inspectable: every file search, file read, DB lookup, and saved finding is persisted with arguments, duration, and result preview. It also gives one central place to enforce `MAX_TOOL_ITERATIONS`, which prevents runaway agent loops.

## 6. AI Tool Usage

Be transparent:

- Explain that Codex/ChatGPT helped scaffold and iterate.
- Mention which parts were AI-assisted: Django boilerplate, service structure, docs.
- Mention what was manually reviewed: schema choices, stop conditions, tests, answer quality, and seed output.
- Explain one correction: the first local answer was too reference-heavy, so it was revised to include concrete evidence highlights.
