import hashlib
import logging
from functools import lru_cache

from django.db import DatabaseError, transaction

from .models import GatheringEmbedding, MealGathering

logger = logging.getLogger(__name__)
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


class EmbeddingUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def get_encoder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION, device="cpu")


def encode(texts):
    try:
        return get_encoder().encode(texts, normalize_embeddings=True).tolist()
    except Exception as exc:
        raise EmbeddingUnavailable("MiniLM could not generate search embeddings.") from exc


def embedding_source(gathering):
    text = "\n".join((
        gathering.title,
        gathering.meal_name,
        gathering.cuisine_type,
        gathering.meal_description,
        gathering.description,
    ))
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest()


def current_embedding(gathering, source_hash):
    embedding = getattr(gathering, "embedding", None)
    if (
        embedding
        and embedding.model_revision == MODEL_REVISION
        and embedding.source_hash == source_hash
    ):
        return embedding
    return None


def store_embedding(gathering_id, source_hash, vector):
    with transaction.atomic():
        gathering = MealGathering.objects.select_for_update().filter(pk=gathering_id).first()
        if gathering is None or embedding_source(gathering)[1] != source_hash:
            return False
        GatheringEmbedding.objects.update_or_create(
            gathering=gathering,
            defaults={
                "model_revision": MODEL_REVISION,
                "source_hash": source_hash,
                "vector": vector,
            },
        )
    return True


def refresh_embedding(gathering):
    text, source_hash = embedding_source(gathering)
    if current_embedding(gathering, source_hash):
        return
    try:
        store_embedding(gathering.pk, source_hash, encode([text])[0])
    except (EmbeddingUnavailable, DatabaseError):
        logger.warning("Could not refresh embedding for gathering %s", gathering.pk, exc_info=True)


def rank_gatherings(gatherings, query):
    candidates = []
    for gathering in gatherings.select_related("embedding").iterator(chunk_size=100):
        _, source_hash = embedding_source(gathering)
        embedding = current_embedding(gathering, source_hash)
        if embedding:
            candidates.append((gathering, embedding.vector))
    if not candidates:
        return []

    query_vector = encode([query])[0]

    def sort_key(candidate):
        gathering, vector = candidate
        # The dot product of normalized vectors is their cosine similarity.
        similarity = sum(query_value * value for query_value, value in zip(query_vector, vector))
        return -similarity, gathering.date_time, gathering.pk

    candidates.sort(key=sort_key)
    return [gathering for gathering, _ in candidates]
