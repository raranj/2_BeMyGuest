from django.core.management.base import BaseCommand, CommandError

from ...models import MealGathering
from ...search import EmbeddingUnavailable, current_embedding, embedding_source, encode, store_embedding


class Command(BaseCommand):
    help = "Generate MiniLM embeddings for gatherings with missing or stale vectors."

    def handle(self, *args, **options):
        gatherings = MealGathering.objects.select_related("embedding").order_by("pk")
        last_pk = 0
        updated = 0
        while batch := list(gatherings.filter(pk__gt=last_pk)[:32]):
            last_pk = batch[-1].pk
            pending = []
            for gathering in batch:
                text, source_hash = embedding_source(gathering)
                if current_embedding(gathering, source_hash) is None:
                    pending.append((gathering.pk, text, source_hash))
            if not pending:
                continue
            try:
                vectors = encode([text for _, text, _ in pending])
            except EmbeddingUnavailable as exc:
                raise CommandError(str(exc)) from exc
            for (gathering_id, _, source_hash), vector in zip(pending, vectors):
                updated += store_embedding(gathering_id, source_hash, vector)
        self.stdout.write(self.style.SUCCESS(f"Updated {updated} gathering embeddings."))
