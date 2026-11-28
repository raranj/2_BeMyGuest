import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from features.users.models import Allergy, DietaryPreference

from .forms import RecipeForm
from .models import Recipe


class RecipeSuggestionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username="cook")

    def setUp(self):
        self.client.force_login(self.author)
        self.url = reverse("recipe_suggestions")

    def model_response(self, result):
        return json.dumps(result)

    @patch("features.recipes.suggestions.generate_suggestion_text")
    def test_plant_based_recipe_preserves_ingredient_sections(self, generate_text):
        text = (
            "For the Pepper-Tomato Base Sauce\n1 tbsp olive oil\n"
            "400 g crushed tomatoes (1 standard 14-oz can)\n"
            "For the Layered Vegetables & Herb Oil\n"
            "1 medium Japanese or globe eggplant (sliced into 3 mm / 1/8-inch rounds)\n"
            "Fresh basil leaves (for garnish)"
        )
        generate_text.return_value = self.model_response({"dietary_tag": "vegan", "allergens": []})
        response = self.client.post(self.url, {"ingredients_text": text})
        self.assertEqual(response.json(), {"dietary_tag": "vegan", "allergens": []})
        self.assertFalse(Recipe.objects.exists())
        messages = generate_text.call_args.args[0]
        self.assertIn(text, messages[1]["content"])
        self.assertIn(json.dumps(DietaryPreference.values), messages[0]["content"])

    @patch("features.recipes.suggestions.generate_suggestion_text")
    def test_allergens_resolve_to_original_ingredient_lines(self, generate_text):
        generate_text.return_value = self.model_response({
            "dietary_tag": "vegetarian",
            "allergens": [
                {"name": "Milk", "line": "2 tbsp butter"},
                {"name": "Wheat", "line": "1 cup wheat flour"},
            ],
        })
        response = self.client.post(self.url, {
            "ingredients_text": "For the crust\n2 tbsp butter\n1 cup wheat flour",
        })
        self.assertEqual(response.json()["allergens"], [
            {"name": "Milk", "ingredient": "2 tbsp butter"},
            {"name": "Wheat", "ingredient": "1 cup wheat flour"},
        ])

    @patch("features.recipes.suggestions.generate_suggestion_text")
    def test_uncertain_packaged_ingredient_can_return_no_suggestion(self, generate_text):
        generate_text.return_value = self.model_response({"dietary_tag": None, "allergens": []})
        response = self.client.post(self.url, {"ingredients_text": "1 package premade sauce"})
        self.assertEqual(response.json(), {"dietary_tag": None, "allergens": []})

    @patch("features.recipes.suggestions.generate_suggestion_text")
    def test_invalid_model_output_and_unavailable_weights(self, generate_text):
        generate_text.return_value = self.model_response({"dietary_tag": "gluten-free", "allergens": []})
        response = self.client.post(self.url, {"ingredients_text": "Butter"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("invalid suggestion", response.json()["error"])
        failures = (
            (FileNotFoundError(), "prepare_recipe_model"),
            (RuntimeError(), "local recipe model is unavailable"),
        )
        for failure, message in failures:
            with self.subTest(message=message):
                generate_text.side_effect = failure
                response = self.client.post(self.url, {"ingredients_text": "Butter"})
                self.assertEqual(response.status_code, 503)
                self.assertIn(message, response.json()["error"])

    @patch("features.recipes.suggestions.generate_suggestion_text")
    def test_evidence_accepts_punctuation_variants_and_omits_unmatched_lines(self, generate_text):
        generate_text.return_value = self.model_response({
            "dietary_tag": None,
            "allergens": [
                {"name": "Soy", "line": "1-2 tbsp   soy sauce"},
                {"name": "Milk", "line": "1 cup milk"},
            ],
        })
        response = self.client.post(self.url, {"ingredients_text": "1–2 tbsp soy sauce"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["allergens"], [
            {"name": "Soy", "ingredient": "1–2 tbsp soy sauce"},
        ])
        self.assertIn("omitted", response.json()["warning"])

    @patch("features.recipes.suggestions.generate_suggestion_text")
    def test_common_ingredient_checks_recover_missed_allergens(self, generate_text):
        recipes = (
            ("For the sauce\n1 tbsp olive oil\n1 medium eggplant (sliced)", "vegan", set()),
            ("180g cake flour\n2 eggs\n76g butter", "vegetarian", {"Wheat", "Egg", "Milk"}),
            (
                "700 g pumpkin (peeled)\n10 g unseasoned nuts (e.g., cashews, almonds, or walnuts)\n"
                "1–2 tbsp cooking oil\n200 ml whole milk",
                "vegetarian", {"Milk", "Tree nuts"},
            ),
        )
        for ingredients, tag, allergens in recipes:
            with self.subTest(ingredients=ingredients):
                generate_text.return_value = self.model_response({"dietary_tag": "omnivore", "allergens": []})
                response = self.client.post(self.url, {"ingredients_text": ingredients})
                self.assertEqual(response.json()["dietary_tag"], tag)
                self.assertEqual({item["name"] for item in response.json()["allergens"]}, allergens)

    @patch("features.recipes.suggestions.generate_suggestion_text")
    def test_requires_authentication_post_and_csrf(self, generate_text):
        self.assertEqual(Client().post(self.url).status_code, 302)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        secured_client = Client(enforce_csrf_checks=True)
        secured_client.force_login(self.author)
        self.assertEqual(secured_client.post(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, {"ingredients_text": "  "}).status_code, 400)
        generate_text.assert_not_called()

    @patch("features.recipes.suggestions.generate_suggestion_text")
    def test_publish_saves_authors_final_values_and_displays_dietary_label(self, generate_text):
        self.assertEqual(
            list(RecipeForm().fields["dietary_tag"].choices)[1:], list(DietaryPreference.choices)
        )
        response = self.client.post(reverse("recipe_create"), {
            "recipe_name": "Vegetable tart", "description": "Tart",
            "preparation_time": 10, "cooking_time": 25, "servings": 4, "difficulty": "Easy",
            "ingredients_text": "For the crust\n2 tbsp butter\n1 cup wheat flour",
            "instructions_text": "Bake.",
            "dietary_tag": "vegetarian", "allergens_text": "Milk, Wheat, Egg, milk",
        })
        recipe = Recipe.objects.get()
        self.assertRedirects(response, reverse("recipe_detail", args=[recipe.pk]))
        self.assertEqual(recipe.ingredients, ["For the crust", "2 tbsp butter", "1 cup wheat flour"])
        self.assertEqual(recipe.dietary_tags, ["vegetarian"])
        self.assertEqual(recipe.allergens, ["milk", "wheat", "egg"])
        self.assertEqual(set(Allergy.objects.values_list("name", flat=True)), {"milk", "wheat", "egg"})
        self.assertContains(self.client.get(response.url), "Vegetarian (No meat")
        recipe.dietary_tags = ["Gluten-Free"]
        recipe.save(update_fields=["dietary_tags"])
        self.assertContains(self.client.get(response.url), "Gluten-Free")
        generate_text.assert_not_called()

class RecipeOwnershipTests(TestCase):
    def test_owner_list_and_confirmed_deletion_preserve_linked_gathering(self):
        from django.utils import timezone
        from features.posts.models import MealGathering

        owner = get_user_model().objects.create_user(username="recipe-owner")
        other = get_user_model().objects.create_user(username="other-cook")
        recipe = Recipe.objects.create(creator=owner, recipe_name="Owner's tart")
        other_recipe = Recipe.objects.create(creator=other, recipe_name="Other tart")
        gathering = MealGathering.objects.create(
            host=owner, recipe=recipe, meal_name="Saved tart", title="Tart night",
            cuisine_type="Home cooking", date_time=timezone.now(), location="Urbana", max_guests=4,
        )
        mine = reverse("my_recipes")
        delete = reverse("recipe_delete", args=[recipe.pk])
        denied = reverse("recipe_delete", args=[other_recipe.pk])
        self.assertEqual(self.client.get(mine).status_code, 302)
        self.client.force_login(owner)
        self.assertEqual(list(self.client.get(mine).context["recipes"]), [recipe])
        self.assertContains(self.client.get(mine), delete)
        self.assertContains(self.client.get(delete), "Are you sure you want to delete it?")
        self.assertContains(self.client.get(delete), f'href="{mine}"')
        self.client.get(mine)
        self.client.post(delete)
        self.assertTrue(Recipe.objects.filter(pk=recipe.pk).exists())
        self.assertEqual(self.client.get(denied).status_code, 404)
        self.assertEqual(self.client.post(denied, {"confirm": "yes"}).status_code, 404)
        secured_client = Client(enforce_csrf_checks=True)
        secured_client.force_login(owner)
        self.assertEqual(secured_client.post(delete, {"confirm": "yes"}).status_code, 403)
        self.assertRedirects(self.client.post(delete, {"confirm": "yes"}), mine)
        self.assertFalse(Recipe.objects.filter(pk=recipe.pk).exists())
        gathering.refresh_from_db()
        self.assertIsNone(gathering.recipe_id)
        self.assertEqual(gathering.meal_name, "Saved tart")
