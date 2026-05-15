from __future__ import annotations

import json
import time
from typing import Any, Callable

from django.conf import settings

from research.models import Finding, ResearchSession, ToolCallLog


def compact(value: Any, max_chars: int = 2500) -> str:
    try:
        text = json.dumps(value, ensure_ascii=False, default=str, indent=2)
    except TypeError:
        text = str(value)
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}\n...<truncated>"


class DatabaseTools:
    def __init__(self, session: ResearchSession):
        self.session = session

    def save_finding(
        self,
        file_path: str,
        note: str,
        evidence: str = "",
        line_start: int | None = None,
        line_end: int | None = None,
        symbol: str = "",
        relevance_score: float = 0.0,
    ) -> dict:
        finding = Finding.objects.create(
            session=self.session,
            file_path=file_path,
            note=note,
            evidence=evidence[: settings.MAX_EVIDENCE_CHARS],
            line_start=line_start,
            line_end=line_end,
            symbol=symbol,
            relevance_score=relevance_score,
        )
        return {
            "id": finding.id,
            "file_path": finding.file_path,
            "line_start": finding.line_start,
            "line_end": finding.line_end,
            "note": finding.note,
            "relevance_score": finding.relevance_score,
        }

    def get_previous_findings(self, repo_source: str, question: str = "", limit: int = 8) -> dict:
        terms = {term.lower() for term in question.split() if len(term) > 3}
        queryset = (
            Finding.objects.filter(session__repository__source=repo_source)
            .exclude(session_id=self.session.id)
            .select_related("session")
            .order_by("-created_at")
        )
        results = []
        for finding in queryset[: limit * 4]:
            haystack = f"{finding.note} {finding.file_path} {finding.evidence}".lower()
            score = sum(1 for term in terms if term in haystack)
            if terms and score == 0:
                continue
            results.append(
                {
                    "session_id": finding.session_id,
                    "file_path": finding.file_path,
                    "line_start": finding.line_start,
                    "line_end": finding.line_end,
                    "note": finding.note,
                    "score": score or finding.relevance_score,
                }
            )
            if len(results) >= limit:
                break
        return {"repo_source": repo_source, "findings": results}

    def list_past_sessions(self, repo_source: str, limit: int = 5) -> dict:
        sessions = (
            ResearchSession.objects.filter(repository__source=repo_source)
            .exclude(id=self.session.id)
            .order_by("-started_at")[:limit]
        )
        return {
            "repo_source": repo_source,
            "sessions": [
                {
                    "id": item.id,
                    "question": item.question,
                    "status": item.status,
                    "started_at": item.started_at.isoformat(),
                    "finding_count": item.findings.count(),
                }
                for item in sessions
            ],
        }


class ToolRunner:
    def __init__(self, session: ResearchSession, tools: dict[str, Callable[..., Any]], max_calls: int):
        self.session = session
        self.tools = tools
        self.max_calls = max_calls
        self.call_count = 0

    def call(self, tool_name: str, **kwargs):
        if tool_name not in self.tools:
            raise KeyError(f"Unknown tool: {tool_name}")
        if self.call_count >= self.max_calls:
            raise RuntimeError(f"Agent stopped after reaching max tool calls ({self.max_calls}).")

        self.call_count += 1
        started = time.perf_counter()
        success = True
        result = None
        try:
            result = self.tools[tool_name](**kwargs)
            return result
        except Exception as exc:
            success = False
            result = {"error": str(exc)}
            raise
        finally:
            duration_ms = int((time.perf_counter() - started) * 1000)
            ToolCallLog.objects.create(
                session=self.session,
                tool_name=tool_name,
                arguments=kwargs,
                result_preview=compact(result),
                success=success,
                duration_ms=duration_ms,
            )
