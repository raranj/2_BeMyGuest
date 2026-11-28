from datetime import timedelta
from io import BytesIO, StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from features.recipes.models import Recipe
from features.users.models import Allergy, User

from .models import GatheringEmbedding, MealGathering
from .search import EmbeddingUnavailable, embedding_source, store_embedding


class GatheringSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.host = get_user_model().objects.create_user(username="host")
        cls.peanut = Allergy.objects.create(name="peanut")
        cls.milk = Allergy.objects.create(name="milk")

    def make_gathering(self, title, vector=None, **fields):
        defaults = {
            "host": self.host,
            "cuisine_type": "Home cooking",
            "date_time": timezone.now() + timedelta(days=1),
            "location": "Urbana",
            "max_guests": 4,
        }
        gathering = MealGathering.objects.create(title=title, **(defaults | fields))
        if vector is not None:
            store_embedding(gathering.pk, embedding_source(gathering)[1], vector)
        return gathering

    @patch("features.posts.search.encode", return_value=[[1, 0]])
    def test_rank_only_upcoming_open_gatherings_that_meet_all_filters(self, encode):
        second = self.make_gathering("Cooking meetup", [0, 1], dietary_tags={"vegan": True})
        first = self.make_gathering("Quiet lentil supper", [1, 0], dietary_tags={"vegan": True})
        second.may_contain_allergens.add(Allergy.objects.create(name="sesame"))
        conflict = self.make_gathering("Soup night", [1, 0], dietary_tags={"vegan": True})
        conflict.may_contain_allergens.add(self.milk)
        for fields in (
            {"status": "cancelled"},
            {"location": "Champaign"},
            {"date_time": timezone.now() - timedelta(days=1)},
        ):
            self.make_gathering("Cozy soup", [1, 0], dietary_tags={"vegan": True}, **fields)
        query = "Want to destress with a soup or stew"
        response = self.client.get(reverse("posts"), {
            "filters": "advanced", "q": query, "location": "urbana", "dietary": ["vegan"],
            "allergens": [self.peanut.pk, self.milk.pk],
        })
        self.assertEqual(response.context["gatherings"], [first, second])
        self.assertNotContains(response, "Taco Tuesday Night")
        encode.assert_called_once_with([query])

    @patch("features.posts.search.encode", return_value=[[1, 0]])
    def test_baking_query_ranks_activity_and_ignores_stale_vectors(self, encode):
        tasting = self.make_gathering("Cinnamon roll tasting", [0, 1])
        baking = self.make_gathering("Learn to bake cinnamon rolls", [1, 0])
        stale = self.make_gathering("An old baking post", [1, 0])
        MealGathering.objects.filter(pk=stale.pk).update(title="Board games")

        query = "Looking to make friends and bake cinnamon rolls"
        response = self.client.get(reverse("posts"), {"q": query})
        self.assertEqual(response.context["gatherings"], [baking, tasting])
        encode.assert_called_once_with([query])

    @patch("features.posts.search.encode", side_effect=EmbeddingUnavailable)
    def test_keyword_fallback_keeps_filters(self, encode):
        match = self.make_gathering("Soup night", [1, 0])
        self.make_gathering("Soup elsewhere", [1, 0], location="Champaign")
        conflict = self.make_gathering("Peanut soup", [1, 0])
        conflict.may_contain_allergens.add(self.peanut)
        response = self.client.get(reverse("posts"), {
            "filters": "advanced", "q": "soup", "location": "Urbana",
            "allergens": [self.peanut.pk],
        })
        self.assertEqual(list(response.context["gatherings"]), [match])
        self.assertContains(response, "Showing keyword results")

    @patch("features.posts.search.encode")
    def test_filter_only_and_invalid_filters_do_not_encode(self, encode):
        match = self.make_gathering("Urbana dinner")
        self.make_gathering("Champaign dinner", location="Champaign")
        response = self.client.get(reverse("posts"), {"filters": "advanced", "location": "Urbana"})
        self.assertEqual(list(response.context["gatherings"]), [match])
        self.assertNotContains(response, "Taco Tuesday Night")
        response = self.client.get(reverse("posts"), {"filters": "advanced", "dietary": "invalid"})
        self.assertTrue(response.context["search_form"].errors)
        self.assertFalse(response.context["gatherings"])
        self.assertContains(response, "<legend>Advanced filters</legend>", html=True)
        encode.assert_not_called()

    def sign_in_with_saved_preferences(self):
        profile = User.objects.create(
            account=self.host, name="Host", email="host@example.com", dietary_preferences="vegan"
        )
        profile.allergies.add(self.peanut)
        self.client.force_login(self.host)
        return profile

    @patch("features.posts.search.encode", return_value=[[1, 0]])
    def test_default_browse_shows_all_and_semantic_search_applies_saved_filters(self, encode):
        self.sign_in_with_saved_preferences()
        match = self.make_gathering("Quiet soup", [0, 1], dietary_tags={"vegan": True})
        conflict = self.make_gathering("Peanut soup", [1, 0], dietary_tags={"vegan": True})
        conflict.may_contain_allergens.add(self.peanut)
        other = self.make_gathering("Chicken soup", [1, 0])

        response = self.client.get(reverse("posts"))
        self.assertEqual(list(response.context["gatherings"]), [match, conflict, other])
        self.assertNotContains(response, 'name="allergens_text"')
        self.assertNotContains(response, "Using your saved dietary preferences and allergies.")
        response = self.client.get(reverse("posts"), {"q": "  "})
        self.assertEqual(list(response.context["gatherings"]), [match, conflict, other])
        encode.assert_not_called()

        response = self.client.get(reverse("posts"), {"q": "cozy dinner"})
        self.assertEqual(response.context["gatherings"], [match])
        self.assertContains(response, "Using your saved dietary preferences and allergies.")
        encode.assert_called_once_with(["cozy dinner"])

    def test_advanced_filters_can_override_and_restore_profile_defaults(self):
        profile = self.sign_in_with_saved_preferences()
        match = self.make_gathering("Soup night", dietary_tags={"vegan": True})
        other = self.make_gathering("Soup elsewhere", location="Champaign")

        response = self.client.get(reverse("posts"), {"filters": "open"})
        self.assertEqual(list(response.context["gatherings"]), [match, other])
        self.assertEqual(response.context["search_form"]["allergens_text"].value(), "peanut")
        response = self.client.get(reverse("posts"), {
            "filters": "advanced", "dietary": ["vegan"], "allergens": [self.peanut.pk],
        })
        self.assertEqual(list(response.context["gatherings"]), [match])

        response = self.client.get(reverse("posts"), {"filters": "open", "q": "soup"})
        form = response.context["search_form"]
        self.assertContains(response, 'name="allergens_text"')
        self.assertContains(response, "data-suggestions-url")
        self.assertEqual(form["q"].value(), "soup")
        self.assertEqual(form["dietary"].value(), ["vegan"])
        self.assertEqual(form["allergens_text"].value(), "peanut")

        response = self.client.get(reverse("posts"), {
            "filters": "advanced", "q": "soup", "location": "Champaign",
        })
        self.assertEqual(list(response.context["gatherings"]), [other])
        self.assertTrue(response.context["keyword_fallback"])
        self.assertEqual(response.context["search_form"]["location"].value(), "Champaign")
        self.assertContains(response, "Use saved preferences")
        profile.refresh_from_db()
        self.assertEqual(profile.dietary_preferences, "vegan")
        self.assertEqual(list(profile.allergies.all()), [self.peanut])

        response = self.client.get(reverse("posts"), {
            "filters": ["advanced", "default"], "q": "soup", "location": "Champaign",
        })
        self.assertTrue(response.context["keyword_fallback"])
        self.assertEqual(list(response.context["gatherings"]), [match])
        self.assertNotContains(response, 'name="allergens_text"')

    def test_visitors_and_accounts_without_profiles_can_use_advanced_filters(self):
        match = self.make_gathering("Dinner")
        for signed_in in (False, True):
            if signed_in:
                self.client.force_login(self.host)
            response = self.client.get(reverse("posts"))
            self.assertEqual(list(response.context["gatherings"]), [match])
            self.assertNotContains(response, "Using your saved dietary preferences")
            response = self.client.get(reverse("posts"), {"filters": "open"})
            self.assertContains(response, "Clear filters")
            self.assertEqual(response.context["search_form"]["allergens_text"].value(), "")
            self.assertContains(response, "data-suggestions-url", count=int(signed_in))

    def test_typed_allergens_normalize_and_filter_without_creating_terms(self):
        match = self.make_gathering("Soup night")
        conflict = self.make_gathering("Peanut soup")
        conflict.may_contain_allergens.add(self.peanut)
        response = self.client.get(reverse("posts"), {
            "filters": "advanced",
            "allergens_text": " PEANUT,  unknown   term, peanut ",
        })
        self.assertEqual(list(response.context["gatherings"]), [match])
        self.assertEqual(response.context["search_form"]["allergens_text"].value(), "peanut, unknown term")
        self.assertContains(response, 'value="peanut, unknown term"')
        self.assertFalse(Allergy.objects.filter(name="unknown term").exists())

    def test_legacy_allergen_link_filters_and_displays_names(self):
        match = self.make_gathering("Soup night")
        conflict = self.make_gathering("Milk soup")
        conflict.may_contain_allergens.add(self.milk)
        response = self.client.get(reverse("posts"), {
            "filters": "advanced", "allergens": [self.milk.pk],
        })
        self.assertEqual(list(response.context["gatherings"]), [match])
        self.assertEqual(response.context["search_form"]["allergens_text"].value(), "milk")

    @patch(
        "features.posts.management.commands.backfill_gathering_embeddings.encode",
        return_value=[[1, 0]],
    )
    def test_backfill_updates_missing_and_stale_vectors_and_skips_current(self, encode):
        gathering = self.make_gathering("Old gathering")
        call_command("backfill_gathering_embeddings", stdout=StringIO())
        vector = GatheringEmbedding.objects.get(gathering=gathering)
        call_command("backfill_gathering_embeddings", stdout=StringIO())
        self.assertEqual(encode.call_count, 1)
        gathering.title = "Updated gathering"
        gathering.save(update_fields=["title"])
        call_command("backfill_gathering_embeddings", stdout=StringIO())
        self.assertEqual(encode.call_count, 2)
        self.assertNotEqual(
            GatheringEmbedding.objects.get(gathering=gathering).source_hash, vector.source_hash
        )

    @patch("features.posts.search.encode", return_value=[[1, 0]])
    def test_host_create_and_edit_persist_declarations_and_refresh_embedding(self, encode):
        User.objects.create(account=self.host, name="Host", email="host@example.com")
        self.client.force_login(self.host)
        data = {
            "title": "Soup night",
            "cuisine_type": "Home cooking",
            "date_time": timezone.localtime(timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            "location": "Urbana",
            "max_guests": 4,
            "dietary_tags": ["vegan"],
            "may_contain_allergens": "PEANUT,  Tree   Nut, peanut",
        }
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("gathering_create"), data)
        self.assertEqual(response.status_code, 302)
        gathering = MealGathering.objects.get()
        self.assertEqual(gathering.dietary_tags, {"vegan": True})
        self.assertEqual(
            list(gathering.may_contain_allergens.all().values_list("name", flat=True)),
            ["peanut", "tree nut"],
        )
        edit_url = reverse("gathering_edit", args=[gathering.pk])
        self.assertEqual(self.client.get(edit_url).context["form"]["dietary_tags"].value(), ["vegan"])
        self.assertEqual(
            self.client.get(edit_url).context["form"]["may_contain_allergens"].value(), "peanut, tree nut"
        )
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(edit_url, data | {"title": "Stew night"})
        self.assertEqual(response.status_code, 302)
        gathering.refresh_from_db()
        self.assertEqual(gathering.embedding.source_hash, embedding_source(gathering)[1])
        self.assertEqual(encode.call_count, 2)

    def test_recipe_defaults_are_owner_only_and_saved_meal_values_are_independent(self):
        self.sign_in_with_saved_preferences()
        page = reverse("gathering_create")
        outsider = get_user_model().objects.create_user(username="other")
        private_recipe = Recipe.objects.create(creator=outsider, recipe_name="Other meal")

        def upload(color):
            image = BytesIO()
            Image.new("RGB", (2, 2), color).save(image, "PNG")
            return SimpleUploadedFile("meal.png", image.getvalue(), content_type="image/png")

        with TemporaryDirectory() as media, self.settings(MEDIA_ROOT=media):
            recipe = Recipe.objects.create(
                creator=self.host, recipe_name="Tart", description="Recipe description",
                dietary_tags=["Vegetarian"], allergens=["MILK", "milk"], image=upload("red"),
            )
            response = self.client.get(page)
            form = response.context["form"]
            self.assertLess(list(form.fields).index("recipe"), list(form.fields).index("meal_name"))
            self.assertEqual(form.recipe_defaults(), {
                recipe.pk: {
                    "name": "Tart", "description": "Recipe description", "image": recipe.image.url,
                    "dietary": ["vegetarian"], "allergens": ["milk"],
                },
            })
            data = {
                "title": "Tart night", "cuisine_type": "Home cooking", "location": "Urbana",
                "date_time": timezone.localtime(timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
                "max_guests": 4, "use_recipe_image": "on", "meal_name": "Host's tart",
                "meal_description": "Host's changes", "dietary_tags": ["vegetarian"],
                "may_contain_allergens": "Milk, Egg",
            }
            response = self.client.post(page, data | {"recipe": private_recipe.pk})
            self.assertIn("recipe", response.context["form"].errors)
            self.assertEqual(response.context["form"]["meal_name"].value(), "Host's tart")
            self.assertFalse(MealGathering.objects.exists())

            self.assertEqual(self.client.post(page, data | {"recipe": recipe.pk}).status_code, 302)
            gathering = MealGathering.objects.get()
            self.assertEqual(gathering.meal_name, "Host's tart")
            self.assertEqual(gathering.meal_description, "Host's changes")
            self.assertEqual(gathering.dietary_tags, {"vegetarian": True})
            self.assertEqual(
                list(gathering.may_contain_allergens.values_list("name", flat=True)), ["egg", "milk"]
            )
            self.assertTrue(gathering.meal_image.name.startswith("meal_gatherings/"))
            with recipe.image.open("rb") as original, gathering.meal_image.open("rb") as copied:
                self.assertEqual(copied.read(), original.read())

            recipe.image.delete()
            edit_url = reverse("gathering_edit", args=[gathering.pk])
            response = self.client.get(edit_url)
            self.assertEqual(response.context["form"]["meal_name"].value(), "Host's tart")
            self.assertTrue(gathering.meal_image.storage.exists(gathering.meal_image.name))
            replacement = upload("blue")
            response = self.client.post(edit_url, data | {"recipe": recipe.pk, "meal_image": replacement})
            self.assertEqual(response.status_code, 302)
            gathering.refresh_from_db()
            with gathering.meal_image.open("rb") as saved:
                self.assertEqual(Image.open(saved).getpixel((0, 0)), (0, 0, 255))

    def test_owner_can_confirm_delete_gathering_and_embedding(self):
        gathering = self.make_gathering("Soup night", [1, 0])
        cancelled = self.make_gathering("Cancelled dinner", status="cancelled")
        other_host = get_user_model().objects.create_user(username="other-host")
        other = self.make_gathering("Other dinner", host=other_host)
        self.client.force_login(self.host)
        mine = reverse("my_gatherings")
        delete = reverse("gathering_delete", args=[gathering.pk])
        denied = reverse("gathering_delete", args=[other.pk])
        response = self.client.get(mine)
        self.assertCountEqual(response.context["gatherings"], [gathering, cancelled])
        self.assertContains(response, delete)
        response = self.client.get(delete)
        self.assertContains(response, "Are you sure you want to delete it?")
        self.assertContains(response, f'href="{mine}"')
        self.client.get(mine)
        self.client.post(delete)
        self.assertTrue(MealGathering.objects.filter(pk=gathering.pk).exists())
        self.assertEqual(self.client.get(denied).status_code, 404)
        self.assertEqual(self.client.post(denied, {"confirm": "yes"}).status_code, 404)
        self.assertRedirects(self.client.post(delete, {"confirm": "yes"}), mine)
        self.assertFalse(MealGathering.objects.filter(pk=gathering.pk).exists())
        self.assertFalse(GatheringEmbedding.objects.filter(gathering_id=gathering.pk).exists())
        self.assertNotContains(self.client.get(reverse("posts"), {"q": "soup"}), "Soup night")
