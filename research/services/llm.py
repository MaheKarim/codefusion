from __future__ import annotations

import json
import urllib.error
import urllib.request
import re
from dataclasses import dataclass
from typing import Any

from django.conf import settings


@dataclass
class SynthesizedAnswer:
    answer: str
    metadata: dict[str, Any]


class AnswerSynthesizer:
    def synthesize(self, question: str, repo_name: str, findings: list[dict], prior_findings: list[dict]) -> SynthesizedAnswer:
        if settings.LLM_API_KEY and settings.LLM_MODEL:
            try:
                return self._synthesize_with_openai_compatible(question, repo_name, findings, prior_findings)
            except Exception as exc:
                fallback = self._synthesize_locally(question, repo_name, findings, prior_findings)
                fallback.metadata["llm_error"] = str(exc)
                return fallback
        return self._synthesize_locally(question, repo_name, findings, prior_findings)

    def _synthesize_with_openai_compatible(
        self, question: str, repo_name: str, findings: list[dict], prior_findings: list[dict]
    ) -> SynthesizedAnswer:
        evidence = json.dumps({"findings": findings, "prior_findings": prior_findings}, ensure_ascii=False)
        payload = {
            "model": settings.LLM_MODEL,
            "temperature": 0.1,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a senior backend engineer answering codebase research questions. "
                        "Use only the supplied evidence. Cite files and line numbers. "
                        "If evidence is thin, say what is uncertain."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Repository: {repo_name}\nQuestion: {question}\nEvidence JSON:\n{evidence}",
                },
            ],
        }
        request = urllib.request.Request(
            f"{settings.LLM_BASE_URL}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {settings.LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=settings.LLM_TIMEOUT_SECONDS) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"LLM request failed ({exc.code}): {body}") from exc

        content = data["choices"][0]["message"]["content"]
        return SynthesizedAnswer(answer=content, metadata={"mode": "openai_compatible", "usage": data.get("usage", {})})

    def _synthesize_locally(
        self, question: str, repo_name: str, findings: list[dict], prior_findings: list[dict]
    ) -> SynthesizedAnswer:
        if not findings:
            answer = (
                f"I could not find strong code evidence in `{repo_name}` for: {question}\n\n"
                "The agent listed/search files but did not produce a confident finding. "
                "Try a narrower question or configure an LLM for deeper synthesis."
            )
            return SynthesizedAnswer(answer=answer, metadata={"mode": "local_extractive"})

        lines = [
            f"Question: {question}",
            "",
            "Short answer:",
            self._local_summary(question, findings),
            "",
            "References used:",
        ]
        for finding in findings[:8]:
            location = finding["file_path"]
            if finding.get("line_start"):
                location += f":{finding['line_start']}"
                if finding.get("line_end") and finding["line_end"] != finding["line_start"]:
                    location += f"-{finding['line_end']}"
            lines.append(f"- `{location}`: {finding['note']}")

        if prior_findings:
            lines.extend(["", "Relevant prior context from earlier sessions:"])
            for prior in prior_findings[:3]:
                prior_location = prior["file_path"]
                if prior.get("line_start"):
                    prior_location += f":{prior['line_start']}"
                lines.append(f"- Session {prior['session_id']} `{prior_location}`: {prior['note']}")

        lines.extend(
            [
                "",
                "How to verify:",
                "Open the referenced files and inspect the cited line ranges. The tool-call log for this session shows the exact searches and file reads that produced the answer.",
            ]
        )
        return SynthesizedAnswer(answer="\n".join(lines), metadata={"mode": "local_extractive"})

    def _local_summary(self, question: str, findings: list[dict]) -> str:
        top_files = []
        for finding in findings[:3]:
            if finding["file_path"] not in top_files:
                top_files.append(finding["file_path"])

        highlights = self._extract_highlights(question, findings)
        if not highlights:
            return (
                f"The most relevant implementation appears in {', '.join(f'`{path}`' for path in top_files)}. "
                "Review the cited ranges below for the exact control flow and symbols."
            )

        summary = [
            f"The most relevant implementation appears in {', '.join(f'`{path}`' for path in top_files)}.",
            "Key evidence:",
        ]
        summary.extend(f"- {item}" for item in highlights[:6])
        return "\n".join(summary)

    @staticmethod
    def _extract_highlights(question: str, findings: list[dict]) -> list[str]:
        stopwords = {"what", "where", "which", "that", "this", "with", "from", "implemented", "supported"}
        terms = {
            term.lower()
            for term in re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", question)
            if term.lower() not in stopwords
        }
        highlights: list[str] = []

        for finding in findings:
            file_path = finding["file_path"]
            evidence = finding.get("evidence") or ""
            for line in evidence.splitlines():
                lower = line.lower()
                is_symbol = bool(re.search(r"\b(class|def|elif|if)\b", lower))
                is_match = any(term in lower for term in terms)
                is_enum_value = bool(re.search(r"\b[A-Z][A-Z0-9_]+\s*=", line))
                if not (is_match or is_symbol or is_enum_value):
                    continue
                cleaned = line.strip()
                if len(cleaned) > 180:
                    cleaned = f"{cleaned[:177]}..."
                item = f"`{file_path}` {cleaned}"
                if item not in highlights:
                    highlights.append(item)
                if len(highlights) >= 8:
                    return highlights
        return highlights
