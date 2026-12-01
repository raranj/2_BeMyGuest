from math import ceil
from statistics import median
from time import perf_counter

from django.urls import reverse


def normalize_allergen(name):
    name = " ".join(name.casefold().split())
    aliases = {
        "eggs": "egg",
        "peanuts": "peanut",
        "soybeans": "soy",
        "tree nut": "tree nuts",
        "crustaceans": "crustacean shellfish",
    }
    return aliases.get(name, name)


def measure_search(client, query, filters, relevant_ids):
    start = perf_counter()
    response = client.get(reverse("posts"), {"q": query, "filters": "advanced", **filters})
    elapsed = (perf_counter() - start) * 1000
    top_id = None
    status = f"http_{response.status_code}"
    if response.status_code == 200:
        context = response.context
        first = next(iter(context["gatherings"]), None)
        top_id = first.pk if first else None
        status = "fallback" if context["keyword_fallback"] else "ok" if first else "empty"
    return {
        "query": query,
        "filters": filters,
        "relevant_ids": sorted(relevant_ids),
        "top_id": top_id,
        "status": status,
        "correct": status == "ok" and top_id in relevant_ids,
        "elapsed_ms": elapsed,
    }


def measure_recipe(client, ingredients, expected_tag, expected_allergens):
    start = perf_counter()
    response = client.post(reverse("recipe_suggestions"), {"ingredients_text": "\n".join(ingredients)})
    elapsed = (perf_counter() - start) * 1000
    ok = response.status_code == 200
    prediction = response.json() if ok else {}
    tag = prediction.get("dietary_tag")
    allergens = {normalize_allergen(item["name"]) for item in prediction.get("allergens", [])}
    tag_matches = ok and tag == expected_tag
    allergens_match = ok and allergens == expected_allergens
    return {
        "ingredients": ingredients,
        "expected_tag": expected_tag,
        "expected_allergens": sorted(expected_allergens),
        "dietary_tag": tag,
        "allergens": sorted(allergens),
        "status": "ok" if ok else f"http_{response.status_code}",
        "correct": tag_matches and allergens_match,
        "tag_matches": tag_matches,
        "allergens_match": allergens_match,
        "elapsed_ms": elapsed,
    }


def summarize(label, model, revision, cases):
    times = sorted(case["elapsed_ms"] for case in cases if case["status"] == "ok")
    correct = sum(case["correct"] for case in cases)
    result = {
        "label": label,
        "model": model,
        "revision": revision,
        "cases": cases,
        "total": len(cases),
        "correct": correct,
        "accuracy": 100 * correct / len(cases),
        "samples": len(times),
        "fallbacks": sum(case["status"] == "fallback" for case in cases),
        "failures": len(cases) - len(times),
        "median_ms": median(times) if times else None,
        "p95_ms": times[ceil(0.95 * len(times)) - 1] if times else None,
    }
    if "tag_matches" in cases[0]:
        result.update(
            tag_matches=sum(case["tag_matches"] for case in cases),
            allergens_match=sum(case["allergens_match"] for case in cases),
        )
    return result
