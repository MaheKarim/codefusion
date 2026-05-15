from __future__ import annotations

from django.db import models


class Repository(models.Model):
    class SourceType(models.TextChoices):
        GITHUB = "github", "GitHub URL"
        LOCAL = "local", "Local path"
        GIT = "git", "Git URL"

    source = models.CharField(max_length=1024, unique=True)
    source_type = models.CharField(max_length=16, choices=SourceType.choices)
    name = models.CharField(max_length=255)
    default_branch = models.CharField(max_length=255, blank=True)
    local_path = models.CharField(max_length=1024, blank=True)
    last_analyzed_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class ResearchSession(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    repository = models.ForeignKey(Repository, related_name="sessions", on_delete=models.CASCADE)
    question = models.TextField()
    final_answer = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    error_message = models.TextField(blank=True)
    tool_iterations = models.PositiveSmallIntegerField(default=0)
    token_usage = models.JSONField(default=dict, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["repository", "-started_at"], name="research_re_reposit_ec1318_idx"),
            models.Index(fields=["status"], name="research_re_status_8cb78e_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.repository.name}: {self.question[:80]}"


class Finding(models.Model):
    session = models.ForeignKey(ResearchSession, related_name="findings", on_delete=models.CASCADE)
    file_path = models.CharField(max_length=1024)
    symbol = models.CharField(max_length=255, blank=True)
    line_start = models.PositiveIntegerField(null=True, blank=True)
    line_end = models.PositiveIntegerField(null=True, blank=True)
    note = models.TextField()
    evidence = models.TextField(blank=True)
    relevance_score = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-relevance_score", "file_path", "line_start"]
        indexes = [
            models.Index(fields=["file_path"], name="research_fi_file_pa_f2297f_idx"),
            models.Index(fields=["session", "-relevance_score"], name="research_fi_session_b0081e_idx"),
        ]

    def __str__(self) -> str:
        location = self.file_path
        if self.line_start:
            location = f"{location}:{self.line_start}"
        return location


class ToolCallLog(models.Model):
    session = models.ForeignKey(ResearchSession, related_name="tool_calls", on_delete=models.CASCADE)
    tool_name = models.CharField(max_length=128)
    arguments = models.JSONField(default=dict, blank=True)
    result_preview = models.TextField(blank=True)
    success = models.BooleanField(default=True)
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["session", "tool_name"], name="research_to_session_b18a83_idx"),
            models.Index(fields=["success"], name="research_to_success_0ac40d_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.tool_name} ({'ok' if self.success else 'failed'})"
