from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django import forms
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from features.users.models import DietaryPreference
from features.users.forms import get_allergy_terms
from .models import Recipe
from .forms import MAX_INGREDIENT_CHARS, RecipeForm, ingredient_lines
from .suggestions import SuggestionsUnavailable, suggest_recipe_labels


def recipe_list(request):
    recipes = Recipe.objects.all().order_by('-created_at')
    return render(request, 'recipes.html', {'recipes': recipes})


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
    except SuggestionsUnavailable:
        return JsonResponse({
            "error": "Suggestions are temporarily unavailable. You can enter the dietary tag and allergens manually."
        }, status=503)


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
