import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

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
        return BytesIO(json.dumps({"message": {"content": json.dumps(result)}}).encode())

    @patch("features.recipes.suggestions.urlopen")
    def test_plant_based_recipe_preserves_ingredient_sections(self, urlopen):
        text = (
            "For the Pepper-Tomato Base Sauce\n1 tbsp olive oil\n"
            "400 g crushed tomatoes (1 standard 14-oz can)\n"
            "For the Layered Vegetables & Herb Oil\n"
            "1 medium Japanese or globe eggplant (sliced into 3 mm / 1/8-inch rounds)\n"
            "Fresh basil leaves (for garnish)"
        )
        urlopen.return_value = self.model_response({"dietary_tag": "vegan", "allergens": []})
        response = self.client.post(self.url, {"ingredients_text": text})
        self.assertEqual(response.json(), {"dietary_tag": "vegan", "allergens": []})
        self.assertFalse(Recipe.objects.exists())
        payload = json.loads(urlopen.call_args.args[0].data)
        self.assertIn(text, payload["messages"][1]["content"])
        self.assertEqual(
            payload["format"]["properties"]["dietary_tag"]["enum"],
            [*DietaryPreference.values, None],
        )

    @patch("features.recipes.suggestions.urlopen")
    def test_allergens_resolve_to_original_ingredient_lines(self, urlopen):
        urlopen.return_value = self.model_response({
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

    @patch("features.recipes.suggestions.urlopen")
    def test_uncertain_packaged_ingredient_can_return_no_suggestion(self, urlopen):
        urlopen.return_value = self.model_response({"dietary_tag": None, "allergens": []})
        response = self.client.post(self.url, {"ingredients_text": "1 package premade sauce"})
        self.assertEqual(response.json(), {"dietary_tag": None, "allergens": []})

    @patch("features.recipes.suggestions.urlopen")
    def test_invalid_model_output_and_unavailable_service(self, urlopen):
        for result in (
            {"dietary_tag": "gluten-free", "allergens": []},
            {"dietary_tag": None, "allergens": [{"name": "Milk", "line": "1 cup milk"}]},
        ):
            with self.subTest(result=result):
                urlopen.return_value = self.model_response(result)
                self.assertEqual(self.client.post(self.url, {"ingredients_text": "Butter"}).status_code, 503)
        urlopen.side_effect = URLError("offline")
        self.assertEqual(self.client.post(self.url, {"ingredients_text": "Butter"}).status_code, 503)

    @patch("features.recipes.suggestions.urlopen")
    def test_requires_authentication_post_and_csrf(self, urlopen):
        self.assertEqual(Client().post(self.url).status_code, 302)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        secured_client = Client(enforce_csrf_checks=True)
        secured_client.force_login(self.author)
        self.assertEqual(secured_client.post(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, {"ingredients_text": "  "}).status_code, 400)
        urlopen.assert_not_called()

    @patch("features.recipes.suggestions.urlopen")
    def test_publish_saves_authors_final_values_and_displays_dietary_label(self, urlopen):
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
        urlopen.assert_not_called()
