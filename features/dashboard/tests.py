from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .evaluation import measure_recipe, measure_search, summarize
from .results import save_results


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.member = users.create_user(username="member")
        cls.staff = users.create_user(username="staff", is_staff=True)
        cls.inactive = users.create_superuser(username="inactive", is_active=False)
        cls.superuser = users.create_superuser(username="superuser")

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.enterContext(self.settings(DASHBOARD_RESULTS=Path(directory.name) / "latest.json"))

    def test_access(self):
        for url in (reverse("dashboard"), reverse("dashboard_chart", args=["accuracy"])):
            with self.subTest(url=url):
                self.client.logout()
                self.assertRedirects(self.client.get(url), f"{reverse('admin:login')}?next={url}")
                for user in (self.member, self.staff):
                    self.client.force_login(user)
                    self.assertEqual(self.client.get(url).status_code, 403)
                self.client.force_login(self.inactive)
                self.assertRedirects(self.client.get(url), f"{reverse('admin:login')}?next={url}")

    def test_admin_link(self):
        for user, visible in ((self.staff, False), (self.superuser, True)):
            self.client.force_login(user)
            page = self.client.get(reverse("admin:index"))
            (self.assertContains if visible else self.assertNotContains)(page, reverse("dashboard"))

    def test_empty_state_and_results(self):
        self.client.force_login(self.superuser)
        url = reverse("dashboard")
        chart_url = reverse("dashboard_chart", args=["accuracy"])
        self.assertContains(self.client.get(url), "No benchmark results")
        self.assertEqual(self.client.get(chart_url).status_code, 404)
        search = summarize("Community Posts search", "MiniLM", "abc", [
            {"status": "ok", "correct": True, "elapsed_ms": 11},
        ])
        recipe = summarize("Recipe suggestions", "Qwen", "def", [
            {"status": "http_503", "correct": False, "elapsed_ms": 2,
             "tag_matches": False, "allergens_match": False},
        ])
        save_results({"generated_at": "2026-11-30", "hardware": "CPU", "software": "local",
                      "features": [search, recipe]})
        page = self.client.get(url)
        self.assertContains(page, "1/1 (100.0%)")
        self.assertContains(page, "Unavailable")
        self.assertIn("no-store", page.headers["Cache-Control"])
        for metric in ("accuracy", "latency"):
            response = self.client.get(reverse("dashboard_chart", args=[metric]))
            self.assertEqual(response.headers["Content-Type"], "image/png")
            self.assertTrue(response.content.startswith(b"\x89PNG\r\n\x1a\n"))


class EvaluationTests(SimpleTestCase):
    def test_command_rejects_persistent_database(self):
        with patch("features.dashboard.management.commands.evaluate_ai.call_command") as migrate:
            with self.assertRaisesMessage(CommandError, "database isolation"):
                call_command("evaluate_ai")
            migrate.assert_not_called()

    def test_search_scores_the_first_result_and_excludes_fallback(self):
        with patch("features.dashboard.evaluation.perf_counter", side_effect=[0, 0.025] * 2):
            with patch("django.test.Client.get") as get:
                response = get.return_value
                response.status_code = 200
                response.context = {"gatherings": [type("Result", (), {"pk": 5})()],
                                    "keyword_fallback": False}
                wrong = measure_search(self.client, "query", {}, {9})
                response.context["keyword_fallback"] = True
                fallback = measure_search(self.client, "query", {}, {5})
        summary = summarize("Search", "model", "revision", [wrong, fallback])
        self.assertEqual(summary["accuracy"], 0)
        self.assertEqual(summary["samples"], 1)
        self.assertEqual(summary["fallbacks"], 1)
        self.assertEqual(summary["median_ms"], 25)
        self.assertEqual(summary["p95_ms"], 25)

    def test_recipe_matches_full_normalized_set(self):
        with patch("django.test.Client.post") as post:
            response = post.return_value
            response.status_code = 200
            response.json.return_value = {
                "dietary_tag": "vegetarian", "allergens": [{"name": " Eggs "}, {"name": "Milk"}],
            }
            self.assertTrue(measure_recipe(self.client, ["egg", "milk"], "vegetarian", {"egg", "milk"})["correct"])
            self.assertFalse(measure_recipe(self.client, ["egg"], "vegetarian", {"egg"})["correct"])
            response.status_code = 503
            self.assertFalse(measure_recipe(self.client, ["carrot"], None, set())["allergens_match"])
