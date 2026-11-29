from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django import forms
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from features.users.models import DietaryPreference
from features.users.forms import get_allergy_terms
from .models import Recipe
from .forms import MAX_INGREDIENT_CHARS, RecipeForm, ingredient_lines
from .suggestions import SuggestionsUnavailable, suggest_recipe_labels


def recipe_list(request):
    recipes = Recipe.objects.all().order_by('-created_at')
    return render(request, 'recipes.html', {'recipes': recipes})


@login_required
def my_recipes(request):
    recipes = Recipe.objects.filter(creator=request.user).order_by("-created_at")
    return render(request, "recipes.html", {"recipes": recipes, "mine": True})


@login_required
@require_http_methods(["GET", "POST"])
def recipe_delete(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk, creator=request.user)
    if request.method == "POST" and request.POST.get("confirm") == "yes":
        recipe.delete()
        messages.success(request, "Recipe deleted.")
        return redirect("my_recipes")
    return render(request, "confirm_delete.html", {
        "item_name": recipe.recipe_name,
        "cancel_url": "my_recipes",
    })


def recipe_detail(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    labels = dict(DietaryPreference.choices)
    return render(request, 'recipe_detail.html', {
        'recipe': recipe,
        'dietary_tags': [labels.get(tag, tag) for tag in recipe.dietary_tags],
    })


@login_required
@require_POST
def recipe_suggestions(request):
    field = forms.CharField(max_length=MAX_INGREDIENT_CHARS)
    try:
        lines = ingredient_lines(field.clean(request.POST.get("ingredients_text")))
    except forms.ValidationError as exc:
        return JsonResponse({"error": exc.messages[0]}, status=400)
    try:
        return JsonResponse(suggest_recipe_labels(lines))
    except SuggestionsUnavailable as exc:
        return JsonResponse({"error": str(exc)}, status=503)


@login_required
def recipe_create(request):
    if request.method == 'POST':
        form = RecipeForm(request.POST, request.FILES)
        if form.is_valid():
            recipe = form.save(commit=False)
            recipe.creator = request.user
            with transaction.atomic():
                recipe.save()
                get_allergy_terms(recipe.allergens)
            return redirect('recipe_detail', pk=recipe.pk)
    else:
        form = RecipeForm()

    return render(request, 'recipe_form.html', {'form': form})
