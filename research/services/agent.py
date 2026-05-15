from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from research.models import ResearchSession
from research.services.explorer import CodeExplorer
from research.services.llm import AnswerSynthesizer
from research.services.repository import RepositoryMaterializer, get_or_create_repository
from research.services.tools import DatabaseTools, ToolRunner


STOPWORDS = {
    "about",
    "after",
    "against",
    "between",
    "code",
    "codebase",
    "does",
    "find",
    "from",
    "handle",
    "implemented",
    "internally",
    "into",
    "logic",
    "please",
    "repository",
    "show",
    "that",
    "their",
    "there",
    "this",
    "what",
    "when",
    "where",
    "which",
    "with",
}

DOMAIN_EXPANSIONS = {
    "dependency": ["dependency", "dependencies", "dependant", "depends", "inject", "solve_dependencies"],
    "injection": ["inject", "dependency", "depends"],
    "retry": ["retry", "retries", "backoff", "autoretry", "countdown"],
    "auth": ["auth", "authentication", "permission", "token", "jwt"],
    "cache": ["cache", "redis", "ttl", "memo"],
    "queue": ["queue", "celery", "task", "worker"],
    "database": ["database", "db", "model", "queryset", "migration"],
}


class ResearchAgent:
    def __init__(self, materializer: RepositoryMaterializer | None = None, synthesizer: AnswerSynthesizer | None = None):
        self.materializer = materializer or RepositoryMaterializer()
        self.synthesizer = synthesizer or AnswerSynthesizer()

    def run(self, repository_source: str, question: str) -> ResearchSession:
        repository = get_or_create_repository(repository_source)
        session = ResearchSession.objects.create(
            repository=repository,
            question=question,
            status=ResearchSession.Status.RUNNING,
        )

        try:
            root = self.materializer.prepare(repository)
            explorer = CodeExplorer(root)
            db_tools = DatabaseTools(session)
            runner = ToolRunner(
                session=session,
                max_calls=settings.MAX_TOOL_ITERATIONS,
                tools={
                    "list_files": explorer.list_files,
                    "search_code": explorer.search_code,
                    "read_file": explorer.read_file,
                    "read_around": explorer.read_around,
                    "get_file_summary": explorer.get_file_summary,
                    "save_finding": db_tools.save_finding,
                    "get_previous_findings": db_tools.get_previous_findings,
                    "list_past_sessions": db_tools.list_past_sessions,
                },
            )

            session = self._research(session, repository.source, repository.name, question, runner)
            repository.last_analyzed_at = timezone.now()
            repository.save(update_fields=["last_analyzed_at", "updated_at"])
            return session
        except Exception as exc:
            session.status = ResearchSession.Status.FAILED
            session.error_message = str(exc)
            session.final_answer = f"Research failed: {exc}"
            session.completed_at = timezone.now()
            session.save(update_fields=["status", "error_message", "final_answer", "completed_at", "updated_at"])
            return session

    def _research(
        self,
        session: ResearchSession,
        repo_source: str,
        repo_name: str,
        question: str,
        runner: ToolRunner,
    ) -> ResearchSession:
        prior_sessions = runner.call("list_past_sessions", repo_source=repo_source, limit=5)
        prior = runner.call("get_previous_findings", repo_source=repo_source, question=question, limit=5)
        runner.call("list_files", limit=settings.MAX_FILES_TO_LIST)

        ranked = self._rank_files(question, runner)
        saved_findings: list[dict] = []
        for candidate in ranked[:5]:
            if runner.call_count >= settings.MAX_TOOL_ITERATIONS - 2:
                break
            summary = runner.call("get_file_summary", path=candidate["file_path"])
            first_line = candidate.get("line_number") or self._best_symbol_line(summary)
            snippet = runner.call("read_around", path=candidate["file_path"], line_number=first_line, radius=35)
            note = self._build_note(question, candidate, summary)
            saved = runner.call(
                "save_finding",
                file_path=candidate["file_path"],
                symbol=self._best_symbol_name(summary, first_line),
                line_start=snippet["start_line"],
                line_end=snippet["end_line"],
                note=note,
                evidence=snippet["content"],
                relevance_score=candidate["score"],
            )
            saved_findings.append({**saved, "evidence": snippet["content"]})

        synthesized = self.synthesizer.synthesize(
            question=question,
            repo_name=repo_name,
            findings=saved_findings,
            prior_findings=prior.get("findings", []),
        )

        with transaction.atomic():
            session.refresh_from_db()
            session.final_answer = synthesized.answer
            session.status = ResearchSession.Status.COMPLETED
            session.completed_at = timezone.now()
            session.tool_iterations = runner.call_count
            session.token_usage = {
                **synthesized.metadata,
                "prior_session_count": len(prior_sessions.get("sessions", [])),
            }
            session.save(
                update_fields=[
                    "final_answer",
                    "status",
                    "completed_at",
                    "tool_iterations",
                    "token_usage",
                    "updated_at",
                ]
            )
        return session

    def _rank_files(self, question: str, runner: ToolRunner) -> list[dict]:
        queries = extract_queries(question)
        scored: dict[str, dict] = {}
        file_scores = defaultdict(float)

        for query in queries[:8]:
            if runner.call_count >= settings.MAX_TOOL_ITERATIONS - 8:
                break
            result = runner.call("search_code", query=query, limit=40)
            for match in result.get("matches", []):
                file_path = match["file_path"]
                score = float(match.get("score", 0.0)) + self._path_bonus(file_path, queries)
                file_scores[file_path] += score
                current = scored.get(file_path)
                if not current or score > current["score"]:
                    scored[file_path] = {
                        "file_path": file_path,
                        "line_number": match["line_number"],
                        "line": match["line"],
                        "score": file_scores[file_path],
                        "query": query,
                    }

        for file_path, score in file_scores.items():
            if file_path in scored:
                scored[file_path]["score"] = score

        ranked = sorted(scored.values(), key=lambda item: (-item["score"], item["file_path"]))
        return ranked[:10]

    @staticmethod
    def _path_bonus(file_path: str, queries: list[str]) -> float:
        lower_path = file_path.lower()
        return sum(0.35 for query in queries if query.lower() in lower_path)

    @staticmethod
    def _best_symbol_line(summary: dict) -> int:
        symbols = summary.get("symbols") or []
        return int(symbols[0]["line"]) if symbols else 1

    @staticmethod
    def _best_symbol_name(summary: dict, line_number: int) -> str:
        selected = ""
        for symbol in summary.get("symbols") or []:
            if symbol["line"] <= line_number:
                selected = symbol["name"]
            else:
                break
        return selected

    @staticmethod
    def _build_note(question: str, candidate: dict, summary: dict) -> str:
        symbols = ", ".join(symbol["name"] for symbol in summary.get("symbols", [])[:5])
        matched = candidate.get("line", "")
        note = f"Relevant to '{question}' because search query `{candidate.get('query')}` matched near: {matched[:220]}"
        if symbols:
            note += f". Notable symbols in the file: {symbols}"
        return note


def extract_queries(question: str) -> list[str]:
    raw_terms = [term.lower() for term in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", question)]
    terms: list[str] = []
    for term in raw_terms:
        if term in STOPWORDS or term in terms:
            continue
        terms.append(term)
        terms.extend(item for item in DOMAIN_EXPANSIONS.get(term, []) if item not in terms)

    phrase_terms = []
    for left, right in zip(raw_terms, raw_terms[1:]):
        if left not in STOPWORDS and right not in STOPWORDS:
            phrase_terms.append(f"{left} {right}")

    queries = []
    for item in [*phrase_terms, *terms]:
        if item not in queries:
            queries.append(item)
    return queries or [question]
