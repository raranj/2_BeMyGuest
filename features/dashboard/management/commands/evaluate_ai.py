import os
import platform
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError, call_command
from django.test import Client
from django.test.utils import setup_test_environment, teardown_test_environment
from django.utils import timezone

from features.dashboard.cases import GATHERINGS, RECIPE_CASES, SEARCH_CASES
from features.dashboard.evaluation import measure_recipe, measure_search, summarize
from features.dashboard.poster import export_poster
from features.dashboard.results import save_results
from features.posts import search
from features.posts.models import GatheringEmbedding, MealGathering
from features.recipes import recipe_model
from features.users.models import Allergy


def seed_gatherings(host):
    gatherings = {}
    for index, (slug, title, cuisine, description, location, tags, allergens) in enumerate(GATHERINGS):
        gathering = MealGathering.objects.create(
            host=host,
            title=title,
            cuisine_type=cuisine,
            description=description,
            location=location,
            dietary_tags=dict.fromkeys(tags, True),
            date_time=timezone.now() + timedelta(days=30, hours=index),
            max_guests=8,
        )
        for name in allergens:
            term, _ = Allergy.objects.get_or_create(name=name)
            gathering.may_contain_allergens.add(term)
        gatherings[slug] = gathering

    sources = [search.embedding_source(gathering) for gathering in gatherings.values()]
    try:
        vectors = search.encode([text for text, _ in sources])
    except search.EmbeddingUnavailable:
        return {slug: gathering.pk for slug, gathering in gatherings.items()}
    GatheringEmbedding.objects.bulk_create(
        GatheringEmbedding(
            gathering=gathering, model_revision=search.MODEL_REVISION,
            source_hash=source_hash, vector=vector,
        )
        for gathering, (_, source_hash), vector in zip(gatherings.values(), sources, vectors, strict=True)
    )
    return {slug: gathering.pk for slug, gathering in gatherings.items()}


class Command(BaseCommand):
    help = "Evaluate both AI features on curated cases in an isolated database."

    def add_arguments(self, parser):
        parser.add_argument("--poster-dir", type=str, help="Export two PNG charts and a Markdown summary.")

    def handle(self, *args, **options):
        database = settings.DATABASES["default"]
        if database["ENGINE"] != "django.db.backends.sqlite3" or database["NAME"] != ":memory:":
            raise CommandError("Use --settings=bemyguest.settings.benchmark for database isolation.")
        call_command("migrate", interactive=False, verbosity=0)
        setup_test_environment()
        try:
            report = self.evaluate()
        finally:
            teardown_test_environment()
        save_results(report)
        if options["poster_dir"]:
            export_poster(report, options["poster_dir"])
        self.stdout.write(self.style.SUCCESS(f"Saved {settings.DASHBOARD_RESULTS}"))

    def evaluate(self):
        user = get_user_model().objects.create_user(username="benchmark")
        client = Client(HTTP_HOST="localhost")
        client.force_login(user)
        self.stdout.write("Preparing gathering embeddings.")
        gathering_ids = seed_gatherings(user)
        measure_search(client, "A dinner with friends", {}, set())
        search_results = []
        for query, filters, relevant in SEARCH_CASES:
            result = measure_search(client, query, filters, {gathering_ids[slug] for slug in relevant})
            search_results.append(result)
            self.stdout.write(f"Search {len(search_results)}/{len(SEARCH_CASES)}: {result['status']}")

        self.stdout.write("Warming the local recipe model.")
        measure_recipe(client, ["olive oil", "garlic", "salt"], "vegan", set())
        recipe_results = []
        for ingredients, tag, allergens in RECIPE_CASES:
            result = measure_recipe(client, ingredients, tag, allergens)
            recipe_results.append(result)
            self.stdout.write(f"Recipe {len(recipe_results)}/{len(RECIPE_CASES)}: {result['status']}")

        return {
            "generated_at": timezone.now().isoformat(timespec="seconds"),
            "hardware": f"{(os.environ.get('BENCHMARK_CPU') or platform.processor() or platform.machine()).strip()} "
                        f"({os.cpu_count()} logical CPUs)",
            "software": f"{platform.system()} · Python {platform.python_version()} · "
                        f"CPU inference · OMP threads {os.environ.get('OMP_NUM_THREADS', 'default')}",
            "features": [
                summarize("Community Posts search", search.MODEL_NAME, search.MODEL_REVISION, search_results),
                summarize("Recipe suggestions", recipe_model.MODEL_ID, recipe_model.MODEL_REVISION, recipe_results),
            ],
        }
