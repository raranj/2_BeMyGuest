from django import forms
from .models import Allergy, User


class CommaSeparatedListField(forms.CharField):
    widget = forms.TextInput(attrs={"data-allergy-tags": ""})

    @staticmethod
    def normalize_terms(terms):
        return list(dict.fromkeys(
            " ".join(term.split()).casefold() for term in terms if term.strip()
        ))

    def prepare_value(self, value):
        if isinstance(value, list) and value and isinstance(value[0], Allergy):
            value = [term.name for term in value]
        return ", ".join(value) if isinstance(value, list) else value

    def clean(self, value):
        value = super().clean(value)
        terms = self.normalize_terms(value.split(","))
        if any(len(term) > 100 for term in terms):
            raise forms.ValidationError("Each allergy must be 100 characters or fewer.")
        return terms


def get_allergy_terms(names):
    return [Allergy.objects.get_or_create(name=name)[0] for name in names]


class UserForm(forms.ModelForm):
    allergies = CommaSeparatedListField(required=False, help_text="Type to find an existing allergy, then press Enter to add it or a new term. Remove a term with its × button. Without JavaScript, separate terms with commas.")

    def _save_m2m(self):
        self.instance.allergies.set(get_allergy_terms(self.cleaned_data["allergies"]))

    class Meta:
        model = User
        fields = ["name", "email", "dietary_preferences", "allergies"]
