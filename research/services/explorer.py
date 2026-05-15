from __future__ import annotations

import ast
import fnmatch
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings


IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "node_modules",
    "dist",
    "build",
    "coverage",
    "htmlcov",
    ".venv",
    "venv",
    ".tox",
    ".repo_cache",
}

TEXT_EXTENSIONS = {
    ".py",
    ".pyi",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".go",
    ".java",
    ".rb",
    ".php",
    ".rs",
    ".c",
    ".h",
    ".cpp",
    ".cs",
    ".md",
    ".rst",
    ".txt",
    ".toml",
    ".yaml",
    ".yml",
    ".json",
    ".ini",
    ".cfg",
    ".sql",
    ".sh",
    ".Dockerfile",
}


@dataclass(frozen=True)
class SearchMatch:
    file_path: str
    line_number: int
    line: str
    score: float


class CodeExplorer:
    def __init__(self, root: Path):
        self.root = Path(root).expanduser().resolve()
        if not self.root.exists() or not self.root.is_dir():
            raise ValueError(f"Repository root does not exist: {self.root}")

    def list_files(self, path: str = "", limit: int | None = None) -> dict:
        base = self._safe_path(path or ".")
        limit = limit or settings.MAX_FILES_TO_LIST
        files: list[str] = []
        for item in sorted(base.rglob("*")):
            if len(files) >= limit:
                break
            if item.is_dir() or self._is_ignored(item) or not self._is_probably_text(item):
                continue
            files.append(self._relative(item))
        return {"root": str(self.root), "count": len(files), "truncated": len(files) >= limit, "files": files}

    def search_code(self, query: str, limit: int = 50) -> dict:
        terms = [term.lower() for term in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", query)]
        if not terms:
            return {"query": query, "matches": []}

        matches: list[SearchMatch] = []
        for file_path in self._iter_text_files():
            if len(matches) >= limit:
                break
            rel_path = self._relative(file_path)
            rel_lower = rel_path.lower()
            try:
                lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for index, line in enumerate(lines, start=1):
                line_lower = line.lower()
                hit_count = sum(1 for term in terms if term in line_lower)
                if not hit_count:
                    continue
                path_bonus = sum(0.25 for term in terms if term in rel_lower)
                score = hit_count + path_bonus
                matches.append(SearchMatch(rel_path, index, line.strip(), score))
                if len(matches) >= limit:
                    break

        matches.sort(key=lambda match: (-match.score, match.file_path, match.line_number))
        return {
            "query": query,
            "matches": [
                {
                    "file_path": match.file_path,
                    "line_number": match.line_number,
                    "line": match.line,
                    "score": match.score,
                }
                for match in matches[:limit]
            ],
        }

    def read_file(self, path: str, start_line: int = 1, max_lines: int = 160) -> dict:
        file_path = self._safe_path(path)
        if not file_path.is_file():
            raise FileNotFoundError(f"Not a file: {path}")
        if file_path.stat().st_size > settings.MAX_FILE_BYTES:
            raise ValueError(f"File exceeds MAX_FILE_BYTES: {path}")

        lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
        start = max(start_line, 1)
        end = min(start + max_lines - 1, len(lines))
        selected = lines[start - 1 : end]
        numbered = [f"{line_no}: {line}" for line_no, line in enumerate(selected, start=start)]
        return {
            "file_path": self._relative(file_path),
            "start_line": start,
            "end_line": end,
            "line_count": len(lines),
            "truncated": end < len(lines),
            "content": "\n".join(numbered),
        }

    def read_around(self, path: str, line_number: int, radius: int = 40) -> dict:
        return self.read_file(path, start_line=max(1, line_number - radius), max_lines=(radius * 2) + 1)

    def get_file_summary(self, path: str) -> dict:
        file_path = self._safe_path(path)
        text = file_path.read_text(encoding="utf-8", errors="replace")
        summary = {
            "file_path": self._relative(file_path),
            "language": self._language_for(file_path),
            "line_count": len(text.splitlines()),
            "symbols": [],
        }
        if file_path.suffix == ".py":
            summary["symbols"] = self._python_symbols(text)
        elif file_path.suffix in {".md", ".rst"}:
            summary["symbols"] = self._document_headings(text)
        return summary

    def _iter_text_files(self):
        for file_path in sorted(self.root.rglob("*")):
            if file_path.is_file() and not self._is_ignored(file_path) and self._is_probably_text(file_path):
                yield file_path

    def _safe_path(self, path: str) -> Path:
        candidate = (self.root / path).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise ValueError(f"Path escapes repository root: {path}") from exc
        return candidate

    def _relative(self, path: Path) -> str:
        return path.resolve().relative_to(self.root).as_posix()

    def _is_ignored(self, path: Path) -> bool:
        parts = set(path.relative_to(self.root).parts)
        if parts & IGNORED_DIRS:
            return True
        name = path.name
        return any(fnmatch.fnmatch(name, pattern) for pattern in {"*.pyc", "*.pyo", "*.so", "*.png", "*.jpg", "*.jpeg", "*.gif", "*.pdf"})

    def _is_probably_text(self, path: Path) -> bool:
        if path.stat().st_size > settings.MAX_FILE_BYTES:
            return False
        if path.name in {"Dockerfile", "Makefile"}:
            return True
        if path.suffix in TEXT_EXTENSIONS:
            return True
        guessed, _ = mimetypes.guess_type(path.name)
        return bool(guessed and guessed.startswith("text/"))

    @staticmethod
    def _language_for(path: Path) -> str:
        mapping = {
            ".py": "Python",
            ".js": "JavaScript",
            ".jsx": "JavaScript",
            ".ts": "TypeScript",
            ".tsx": "TypeScript",
            ".go": "Go",
            ".java": "Java",
            ".md": "Markdown",
            ".yaml": "YAML",
            ".yml": "YAML",
            ".json": "JSON",
        }
        return mapping.get(path.suffix, path.suffix.lstrip(".") or "text")

    @staticmethod
    def _python_symbols(text: str) -> list[dict]:
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return []
        symbols = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                symbols.append(
                    {
                        "name": node.name,
                        "kind": node.__class__.__name__.replace("Def", "").lower(),
                        "line": node.lineno,
                    }
                )
        symbols.sort(key=lambda item: item["line"])
        return symbols[:40]

    @staticmethod
    def _document_headings(text: str) -> list[dict]:
        headings = []
        for index, line in enumerate(text.splitlines(), start=1):
            if line.startswith("#"):
                headings.append({"name": line.lstrip("#").strip(), "kind": "heading", "line": index})
        return headings[:40]
