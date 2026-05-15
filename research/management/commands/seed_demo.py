from pathlib import Path

from django.core.management.base import BaseCommand

from research.services.agent import ResearchAgent


class Command(BaseCommand):
    help = "Create sample research records by running the agent against the bundled sample repo."

    def add_arguments(self, parser):
        parser.add_argument(
            "--question",
            default="Where is retry backoff implemented and what strategies are supported?",
            help="Question to ask the sample repository.",
        )

    def handle(self, *args, **options):
        repo_path = Path(__file__).resolve().parents[3] / "sample_repos" / "task_service"
        session = ResearchAgent().run(repository_source=str(repo_path), question=options["question"])
        self.stdout.write(self.style.SUCCESS(f"Created research session #{session.id} with status {session.status}"))
        self.stdout.write(session.final_answer)
