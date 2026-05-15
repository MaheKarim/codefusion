# Generated manually for the take-home project.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Repository",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source", models.CharField(max_length=1024, unique=True)),
                (
                    "source_type",
                    models.CharField(
                        choices=[("github", "GitHub URL"), ("local", "Local path"), ("git", "Git URL")],
                        max_length=16,
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("default_branch", models.CharField(blank=True, max_length=255)),
                ("local_path", models.CharField(blank=True, max_length=1024)),
                ("last_analyzed_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="ResearchSession",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("question", models.TextField()),
                ("final_answer", models.TextField(blank=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("running", "Running"),
                            ("completed", "Completed"),
                            ("failed", "Failed"),
                        ],
                        default="pending",
                        max_length=16,
                    ),
                ),
                ("error_message", models.TextField(blank=True)),
                ("tool_iterations", models.PositiveSmallIntegerField(default=0)),
                ("token_usage", models.JSONField(blank=True, default=dict)),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "repository",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sessions", to="research.repository"),
                ),
            ],
            options={
                "ordering": ["-started_at"],
                "indexes": [
                    models.Index(fields=["repository", "-started_at"], name="research_re_reposit_ec1318_idx"),
                    models.Index(fields=["status"], name="research_re_status_8cb78e_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="Finding",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("file_path", models.CharField(max_length=1024)),
                ("symbol", models.CharField(blank=True, max_length=255)),
                ("line_start", models.PositiveIntegerField(blank=True, null=True)),
                ("line_end", models.PositiveIntegerField(blank=True, null=True)),
                ("note", models.TextField()),
                ("evidence", models.TextField(blank=True)),
                ("relevance_score", models.FloatField(default=0.0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "session",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="findings", to="research.researchsession"),
                ),
            ],
            options={
                "ordering": ["-relevance_score", "file_path", "line_start"],
                "indexes": [
                    models.Index(fields=["file_path"], name="research_fi_file_pa_f2297f_idx"),
                    models.Index(fields=["session", "-relevance_score"], name="research_fi_session_b0081e_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="ToolCallLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("tool_name", models.CharField(max_length=128)),
                ("arguments", models.JSONField(blank=True, default=dict)),
                ("result_preview", models.TextField(blank=True)),
                ("success", models.BooleanField(default=True)),
                ("duration_ms", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "session",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tool_calls", to="research.researchsession"),
                ),
            ],
            options={
                "ordering": ["created_at", "id"],
                "indexes": [
                    models.Index(fields=["session", "tool_name"], name="research_to_session_b18a83_idx"),
                    models.Index(fields=["success"], name="research_to_success_0ac40d_idx"),
                ],
            },
        ),
    ]
