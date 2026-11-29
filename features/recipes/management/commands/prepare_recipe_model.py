from django.core.management.base import BaseCommand, CommandError

from ...recipe_model import MODEL_ID, MODEL_REVISION, model_directory


class Command(BaseCommand):
    help = "Download and cache the local recipe suggestion model."

    def handle(self, *args, **options):
        from huggingface_hub import snapshot_download

        try:
            directory = snapshot_download(
                repo_id=MODEL_ID,
                revision=MODEL_REVISION,
                local_dir=model_directory(),
                allow_patterns=[
                    "*.safetensors", "*.json", "merges.txt", "LICENSE",
                ],
                max_workers=2,
            )
        except (OSError, RuntimeError, ValueError) as exc:
            raise CommandError(f"Could not prepare {MODEL_ID}: {exc}") from exc
        self.stdout.write(self.style.SUCCESS(f"Recipe model is ready in {directory}."))
