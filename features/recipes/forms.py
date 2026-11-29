from django import forms
from features.users.forms import CommaSeparatedListField
from features.users.models import DietaryPreference
from .models import Recipe


MAX_INGREDIENT_CHARS = 12000


def ingredient_lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


class RecipeForm(forms.ModelForm):
    # Use clean TextAreas so users can enter items on new lines instead of raw JSON
    ingredients_text = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 10, 'placeholder': 'For the sauce\n1 tbsp olive oil\n400 g crushed tomatoes'}),
        label='Ingredients',
        help_text='Enter one ingredient or section heading per line.',
        max_length=MAX_INGREDIENT_CHARS,
        required=True
    )
    instructions_text = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 5,
                                     'placeholder': 'Preheat oven to 356°F\nMix wet and dry ingredients\nBake for 40 minutes'}),
        label='Instructions (one step per line)',
        required=True
    )
    dietary_tag = forms.ChoiceField(
        choices=[('', 'Select a dietary tag'), *DietaryPreference.choices],
        label='Dietary Tag',
        required=False
    )
    allergens_text = CommaSeparatedListField(
        label='Allergens',
        help_text='Type an allergen and press Enter to add it. Check ingredient labels and preparation before publishing.',
        required=False
    )

    class Meta:
        model = Recipe
        fields = [
            'recipe_name',
            'description',
            'preparation_time',
            'cooking_time',
            'servings',
            'difficulty',
            'image',
        ]

    def clean(self):
        cleaned_data = super().clean()

        # Convert newline-separated text into JSON lists
        ing_text = cleaned_data.get('ingredients_text', '')
        cleaned_data['ingredients'] = ingredient_lines(ing_text)

        inst_text = cleaned_data.get('instructions_text', '')
        cleaned_data['instructions'] = [step.strip() for step in inst_text.splitlines() if step.strip()]

        tag = cleaned_data.get('dietary_tag')
        cleaned_data['dietary_tags'] = [tag] if tag else []

        cleaned_data['allergens'] = cleaned_data.get('allergens_text', [])

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.ingredients = self.cleaned_data['ingredients']
        instance.instructions = self.cleaned_data['instructions']
        instance.dietary_tags = self.cleaned_data['dietary_tags']
        instance.allergens = self.cleaned_data['allergens']
        if commit:
            instance.save()
        return instance
