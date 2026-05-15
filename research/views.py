from __future__ import annotations

from django.db.models import Count
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from research.models import Repository, ResearchSession
from research.serializers import (
    CreateResearchSessionSerializer,
    RepositorySerializer,
    ResearchSessionListSerializer,
    ResearchSessionSerializer,
)


class ResearchSessionViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = (
        ResearchSession.objects.select_related("repository")
        .prefetch_related("findings", "tool_calls")
        .annotate(finding_count=Count("findings", distinct=True), tool_call_count=Count("tool_calls", distinct=True))
        .order_by("-started_at")
    )

    def get_serializer_class(self):
        if self.action == "create":
            return CreateResearchSessionSerializer
        if self.action == "list":
            return ResearchSessionListSerializer
        return ResearchSessionSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        repo = self.request.query_params.get("repo") or self.request.query_params.get("repo_url")
        if repo:
            queryset = queryset.filter(repository__source=repo.rstrip("/"))
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = serializer.save()
        output = ResearchSessionSerializer(session, context=self.get_serializer_context())
        return Response(output.data, status=status.HTTP_201_CREATED)


class RepositoryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Repository.objects.all().order_by("name")
    serializer_class = RepositorySerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        source = self.request.query_params.get("source") or self.request.query_params.get("repo_url")
        if source:
            queryset = queryset.filter(source=source.rstrip("/"))
        return queryset

    @action(detail=True, methods=["get"])
    def sessions(self, request, pk=None):
        repository = self.get_object()
        sessions = (
            repository.sessions.select_related("repository")
            .annotate(finding_count=Count("findings", distinct=True), tool_call_count=Count("tool_calls", distinct=True))
            .order_by("-started_at")
        )
        serializer = ResearchSessionListSerializer(sessions, many=True, context=self.get_serializer_context())
        return Response(serializer.data)
