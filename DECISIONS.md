# Decisions

## Architecture Overview

This project is a Django REST API around a bounded codebase research agent. A client posts a repository source and question to `/api/research-sessions/`; the API creates a `ResearchSession`, materializes the repository, runs a multi-step tool loop, persists findings/tool calls as it goes, and returns the final answer. GitHub URLs are shallow-cloned into `.repo_cache`; local paths are resolved directly. The implementation is synchronous because the task asks for a small weekend-sized system, but the agent boundary is isolated enough to move into Celery later.

The agent has two tool groups. Code exploration tools are `list_files`, `search_code`, `read_file`, `read_around`, and `get_file_summary`. Database tools are `save_finding`, `get_previous_findings`, and `list_past_sessions`. `ToolRunner` is the single gateway for tool calls, so every call is counted, timed, and persisted to `ToolCallLog`. That gives the reviewer an audit trail and also prevents unbounded loops through `MAX_TOOL_ITERATIONS`.

## Database Schema Rationale

`Repository` is unique by normalized source because the same repo can have many questions over time. It stores source type, display name, cache path, branch, metadata, and `last_analyzed_at`. `ResearchSession` stores the question, status, answer, token/metadata payload, timestamps, and errors. `Finding` stores the durable evidence: file path, optional symbol, line range, note, evidence snippet, and relevance score. `ToolCallLog` stores the operational trace: tool name, arguments, compact result preview, success flag, and duration.

I separated `Finding` and `ToolCallLog` because they have different jobs. Tool logs are exhaustive observability; findings are curated evidence that should remain useful in future sessions. The agent reads previous findings before exploring, which makes persistence part of the workflow instead of a final logging step.

## LLM Choice and Trade-Offs

The app supports an OpenAI-compatible chat completion endpoint through `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL`. I chose that interface because it keeps provider choice flexible and avoids coupling the project to a single SDK. To keep the repo runnable for reviewers without paid keys, the default path is a deterministic local extractive synthesizer. The local synthesizer is not as capable as a real LLM, but it proves the tool loop, persistence model, API, and line-referenced evidence path. With an LLM configured, only the final synthesis changes; repository exploration and DB interaction remain deterministic and auditable.

## Context, Cost, and Latency

The agent does not dump an entire repository into context. It lists files, extracts search terms from the question, runs targeted searches, ranks files, reads bounded windows around relevant lines, and passes only saved findings to the synthesizer. Settings cap file count, file size, evidence length, and total tool calls. This keeps latency predictable and prevents the common failure mode where a codebase agent spends tokens on irrelevant files.

## What I Built Well vs. Left Rough

I prioritized the backend contract: schema, migrations, REST endpoints, tool-call persistence, deterministic tests, and a seed command that creates real sample records. I intentionally did not add authentication, frontend, async queueing, vector search, or comprehensive language-aware parsing. Python summaries use `ast`, while other languages rely on text search. GitHub cloning is shallow and simple; production would add cache invalidation, branch/commit selection, sandboxing, and request-level timeouts around the full agent run.

## AI-Assisted Workflow

I used Codex/ChatGPT as an implementation pair for scaffolding, review, and iteration. The AI-generated portions were treated as drafts: I checked the assignment PDF, chose the architecture, inspected generated code paths, ran migrations/tests, seeded sample data, and tightened the local answer quality after seeing the first output. AI helped most with Django boilerplate and keeping the deliverables organized. The manual engineering work was in deciding scope, making persistence first-class, bounding the agent loop, and verifying behavior through tests and a live seed run. The main AI failure mode was producing an answer that initially listed references but did not explain enough; I corrected that by improving the local synthesizer.

## Known Limitations

The current API blocks until research completes. A production version should enqueue the run, return a pending session, and stream or poll status. The search ranker is lexical, so it can miss semantically related code when names differ from the question. The optional LLM is used for synthesis, not for deciding each tool call; for larger repositories I would add a planner that can request additional searches based on intermediate evidence, while preserving the same tool logging and stop conditions.
