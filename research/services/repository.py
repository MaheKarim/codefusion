from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

from research.models import Repository


class RepositoryError(RuntimeError):
    pass


def normalize_source(source: str) -> tuple[str, Repository.SourceType, str]:
    source = source.strip()
    if not source:
        raise RepositoryError("Repository source cannot be empty.")

    parsed = urlparse(source)
    if parsed.scheme in {"http", "https", "git", "ssh"}:
        normalized = source.rstrip("/")
        if normalized.endswith(".git"):
            display_name = Path(normalized[:-4]).name
        else:
            display_name = Path(parsed.path.rstrip("/")).name
        source_type = Repository.SourceType.GITHUB if "github.com" in parsed.netloc.lower() else Repository.SourceType.GIT
        return normalized, source_type, display_name or parsed.netloc

    path = Path(source).expanduser().resolve()
    return str(path), Repository.SourceType.LOCAL, path.name


def get_or_create_repository(source: str) -> Repository:
    normalized, source_type, name = normalize_source(source)
    repository, created = Repository.objects.get_or_create(
        source=normalized,
        defaults={"source_type": source_type, "name": name},
    )
    if not created and (repository.name != name or repository.source_type != source_type):
        repository.name = name
        repository.source_type = source_type
        repository.save(update_fields=["name", "source_type", "updated_at"])
    return repository


class RepositoryMaterializer:
    def __init__(self, cache_dir: Path | None = None):
        self.cache_dir = Path(cache_dir or settings.REPO_CACHE_DIR).expanduser().resolve()

    def prepare(self, repository: Repository) -> Path:
        if repository.source_type == Repository.SourceType.LOCAL:
            path = Path(repository.source).expanduser().resolve()
            if not path.exists() or not path.is_dir():
                raise RepositoryError(f"Local repository path does not exist: {path}")
            repository.local_path = str(path)
            repository.save(update_fields=["local_path", "updated_at"])
            return path

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        target = self.cache_dir / self._cache_key(repository.source)
        if (target / ".git").exists():
            self._run_git(["git", "-C", str(target), "fetch", "--depth=1", "origin"])
            self._run_git(["git", "-C", str(target), "reset", "--hard", "FETCH_HEAD"])
        else:
            self._run_git(["git", "clone", "--depth=1", repository.source, str(target)])

        default_branch = self._detect_branch(target)
        repository.local_path = str(target)
        repository.default_branch = default_branch
        repository.save(update_fields=["local_path", "default_branch", "updated_at"])
        return target

    @staticmethod
    def _cache_key(source: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", source).strip("-").lower()
        digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:10]
        return f"{slug[:70]}-{digest}"

    @staticmethod
    def _run_git(command: list[str]) -> None:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=90, check=False)
        if completed.returncode != 0:
            stderr = completed.stderr.strip() or completed.stdout.strip()
            raise RepositoryError(f"Git command failed: {stderr}")

    @staticmethod
    def _detect_branch(path: Path) -> str:
        completed = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return completed.stdout.strip() if completed.returncode == 0 else ""
