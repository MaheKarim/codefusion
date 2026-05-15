from __future__ import annotations

from rest_framework import serializers

from research.models import Finding, Repository, ResearchSession, ToolCallLog
from research.services.agent import ResearchAgent


class RepositorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Repository
        fields = [
            "id",
            "source",
            "source_type",
            "name",
            "default_branch",
            "local_path",
            "last_analyzed_at",
            "created_at",
            "updated_at",
        ]


class FindingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Finding
        fields = [
            "id",
            "file_path",
            "symbol",
            "line_start",
            "line_end",
            "note",
            "evidence",
            "relevance_score",
            "created_at",
        ]


class ToolCallLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ToolCallLog
        fields = [
            "id",
            "tool_name",
            "arguments",
            "result_preview",
            "success",
            "duration_ms",
            "created_at",
        ]


class ResearchSessionSerializer(serializers.ModelSerializer):
    repository = RepositorySerializer(read_only=True)
    findings = FindingSerializer(many=True, read_only=True)
    tool_calls = ToolCallLogSerializer(many=True, read_only=True)

    class Meta:
        model = ResearchSession
        fields = [
            "id",
            "repository",
            "question",
            "final_answer",
            "status",
            "error_message",
            "tool_iterations",
            "token_usage",
            "started_at",
            "completed_at",
            "updated_at",
            "findings",
            "tool_calls",
        ]


class ResearchSessionListSerializer(serializers.ModelSerializer):
    repository = RepositorySerializer(read_only=True)
    finding_count = serializers.IntegerField(read_only=True)
    tool_call_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ResearchSession
        fields = [
            "id",
            "repository",
            "question",
            "status",
            "started_at",
            "completed_at",
            "finding_count",
            "tool_call_count",
        ]


class CreateResearchSessionSerializer(serializers.Serializer):
    repository = serializers.CharField(required=False, allow_blank=False)
    repo_url = serializers.CharField(required=False, allow_blank=False)
    local_path = serializers.CharField(required=False, allow_blank=False)
    question = serializers.CharField()

    def validate(self, attrs):
        sources = [attrs.get("repository"), attrs.get("repo_url"), attrs.get("local_path")]
        provided = [source for source in sources if source]
        if len(provided) != 1:
            raise serializers.ValidationError("Provide exactly one of repository, repo_url, or local_path.")
        attrs["repository_source"] = provided[0]
        return attrs

    def create(self, validated_data):
        return ResearchAgent().run(
            repository_source=validated_data["repository_source"],
            question=validated_data["question"],
        )
