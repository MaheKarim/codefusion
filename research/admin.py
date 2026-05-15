from django.contrib import admin

from .models import Finding, Repository, ResearchSession, ToolCallLog


@admin.register(Repository)
class RepositoryAdmin(admin.ModelAdmin):
    list_display = ("name", "source_type", "source", "last_analyzed_at")
    search_fields = ("name", "source")


class FindingInline(admin.TabularInline):
    model = Finding
    extra = 0
    fields = ("file_path", "line_start", "line_end", "relevance_score", "note")
    readonly_fields = fields


class ToolCallInline(admin.TabularInline):
    model = ToolCallLog
    extra = 0
    fields = ("tool_name", "success", "duration_ms", "created_at")
    readonly_fields = fields


@admin.register(ResearchSession)
class ResearchSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "repository", "status", "question", "started_at", "completed_at")
    list_filter = ("status", "repository")
    search_fields = ("question", "final_answer", "repository__source")
    inlines = [FindingInline, ToolCallInline]


@admin.register(Finding)
class FindingAdmin(admin.ModelAdmin):
    list_display = ("file_path", "line_start", "line_end", "relevance_score", "session")
    search_fields = ("file_path", "note", "evidence")


@admin.register(ToolCallLog)
class ToolCallLogAdmin(admin.ModelAdmin):
    list_display = ("tool_name", "success", "duration_ms", "session", "created_at")
    list_filter = ("success", "tool_name")
