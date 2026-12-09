from pathlib import PurePosixPath

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from features.users.forms import CommaSeparatedListField, get_allergy_terms
from features.users.models import Allergy, DietaryPreference, User
from features.recipes.models import Recipe
from .models import MealGathering
from .search import EmbeddingUnavailable, rank_gatherings, refresh_embedding
import math

MEAL_DIETARY_CHOICES = [
    (value, label.split(" (", 1)[0])
    for value, label in DietaryPreference.choices
]
DIETARY_CHOICES = [(value, label) for value, label in MEAL_DIETARY_CHOICES if value != DietaryPreference.OTHERS]


class RecipePhotoUnavailable(Exception):
    pass


def haversine_miles(lat1, lon1, lat2, lon2):
    """
    Calculate the distance between two geographic coordinates in miles.
    """

    earth_radius = 3958.8

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    a = (
            math.sin(delta_lat / 2) ** 2
            + math.cos(lat1)
            * math.cos(lat2)
            * math.sin(delta_lon / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    return 2 * earth_radius * math.asin(math.sqrt(a))


def clean_radius(value):
    try:
        radius = int(value)
    except (TypeError, ValueError):
        return 10

    return radius if radius in {5, 10, 25} else 10


class GatheringSearchForm(forms.Form):
    q = forms.CharField(
        label="What would you like to eat or experience?",
        max_length=1000,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "A cozy evening with soup or stew"}),
    )
    location = forms.CharField(max_length=200, required=False)
    dietary = forms.MultipleChoiceField(
        label="Dietary requirements", choices=DIETARY_CHOICES, required=False
    )
    allergens_text = CommaSeparatedListField(
        label="Allergens",
        required=False,
        help_text="Type an allergen and press Enter to add it, or separate terms with commas. Hides meals whose hosts list any of these allergens.",
    )

    def clean_allergens_text(self):
        if "allergens_text" not in self.data and "allergens" in self.data:
            legacy_field = forms.ModelMultipleChoiceField(queryset=Allergy.objects.all())
            return [term.name for term in legacy_field.clean(self.data.getlist("allergens"))]
        return self.cleaned_data["allergens_text"]


class MealGatheringForm(forms.ModelForm):
    dietary_tags = forms.MultipleChoiceField(
        label="Dietary options this meal meets", choices=MEAL_DIETARY_CHOICES, required=False
    )
    may_contain_allergens = CommaSeparatedListField(
        label="Allergens this meal may contain",
        required=False,
        help_text="Type an allergen and press Enter to add it. Include any allergens the meal may contain.",
    )
    use_recipe_image = forms.BooleanField(
        label="Use the related recipe photo",
        required=False,
    )
    date_time = forms.DateTimeField(
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M"
        ),
        input_formats=["%Y-%m-%dT%H:%M"]
    )

    class Meta:
        model = MealGathering

        fields = [
            "title",
            "description",
            "cuisine_type",
            "date_time",
            "location",
            "latitude",
            "longitude",
            "max_guests",
            "recipe",
            "meal_name",
            "meal_description",
            "meal_image",
            "use_recipe_image",
            "dietary_tags",
            "may_contain_allergens",
        ]

        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "meal_description": forms.Textarea(attrs={"rows": 3}),
            "latitude": forms.HiddenInput(),
            "longitude": forms.HiddenInput(),
        }

        labels = {
            "max_guests": "Maximum Guests",
            "location": "Approximate Location",
            "recipe": "Related Recipe"
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["location"].help_text = (
            "Enter a public venue or approximate area. "
            "Avoid entering an exact home address. "
            "Attach your current location below to enable nearby searches."
        )
        if not self.is_bound:
            self.initial["dietary_tags"] = [
                tag for tag, declared in self.instance.dietary_tags.items() if declared
            ]

        self.fields["recipe"].queryset = (
            Recipe.objects.filter(creator=user) if user is not None else Recipe.objects.none()
        )

    def clean(self):
        cleaned_data = super().clean()

        latitude = cleaned_data.get("latitude")
        longitude = cleaned_data.get("longitude")

        if (latitude is None) != (longitude is None):
            self.add_error(
                "latitude",
                "Please select a complete location on the map."
            )
            self.add_error(
                "longitude",
                "Please select a complete location on the map."
            )

        return cleaned_data

    def clean_dietary_tags(self):
        return dict.fromkeys(self.cleaned_data["dietary_tags"], True)

    def recipe_defaults(self):
        dietary_codes = {value: value for value, _ in MEAL_DIETARY_CHOICES}
        dietary_codes.update({label.casefold(): value for value, label in MEAL_DIETARY_CHOICES})
        return {
            recipe.pk: {
                "name": recipe.recipe_name,
                "description": recipe.description,
                "image": recipe.image.url if recipe.image else "",
                "dietary": [
                    dietary_codes[tag.strip().casefold()]
                    for tag in recipe.dietary_tags
                    if isinstance(tag, str) and tag.strip().casefold() in dietary_codes
                ],
                "allergens": CommaSeparatedListField.normalize_terms(recipe.allergens),
            }
            for recipe in self.fields["recipe"].queryset
        }

    def save(self, commit=True):
        gathering = super().save(commit=False)
        recipe = self.cleaned_data["recipe"]
        if self.cleaned_data["use_recipe_image"] and recipe and recipe.image:
            upload = self.cleaned_data["meal_image"]
            if "meal_image" not in self.files and upload is not False:
                try:
                    with recipe.image.open("rb") as source:
                        name = PurePosixPath(recipe.image.name).name
                        gathering.meal_image.save(name, source, save=False)
                except FileNotFoundError as exc:
                    self.add_error("use_recipe_image",
                                   "The recipe photo is unavailable. Uncheck this option or upload another photo.")
                    raise RecipePhotoUnavailable from exc
        if commit:
            gathering.save()
            self._save_m2m()
        return gathering

    def _save_m2m(self):
        self.instance.may_contain_allergens.set(
            get_allergy_terms(self.cleaned_data["may_contain_allergens"])
        )

    def clean_date_time(self):
        date_time = self.cleaned_data["date_time"]

        if date_time <= timezone.now():
            raise forms.ValidationError(
                "Please choose a future date and time."
            )

        return date_time


def save_gathering(form):
    if not form.is_valid():
        return None
    try:
        with transaction.atomic():
            gathering = form.save()
            transaction.on_commit(lambda: refresh_embedding(gathering))
    except RecipePhotoUnavailable:
        return None
    return gathering


def gathering_list(request):
    # Handle location-related actions
    if request.method == "POST":

        action = request.POST.get("action")
        if action == "search":

            search_data = request.POST.copy()

            if search_data.get("filters") == "default":
                radius = "0"
            else:
                radius = search_data.get("radius", "0")

            if radius == "0":

                request.session.pop("nearby_location", None)
                request.session.pop("nearby_radius", None)

            else:

                try:
                    latitude = float(request.POST.get("latitude"))
                    longitude = float(request.POST.get("longitude"))

                    if (
                            not math.isfinite(latitude)
                            or not math.isfinite(longitude)
                            or not -90 <= latitude <= 90
                            or not -180 <= longitude <= 180
                    ):
                        raise ValueError

                    request.session["nearby_location"] = {
                        "latitude": latitude,
                        "longitude": longitude
                    }

                    request.session["nearby_radius"] = clean_radius(radius)

                except (TypeError, ValueError):

                    request.session.pop("nearby_location", None)
                    request.session.pop("nearby_radius", None)

                    messages.error(
                        request,
                        "Unable to determine your location."
                    )

            for field in [
                "csrfmiddlewaretoken",
                "action",
                "latitude",
                "longitude",
                "radius"
            ]:
                search_data.pop(field, None)

            from django.urls import reverse

            return redirect(
                reverse("posts") + "?" + search_data.urlencode()
            )

        if action == "set_location":

            try:
                latitude = float(request.POST.get("latitude"))
                longitude = float(request.POST.get("longitude"))

                if (
                        not math.isfinite(latitude)
                        or not math.isfinite(longitude)
                        or not -90 <= latitude <= 90
                        or not -180 <= longitude <= 180
                ):
                    raise ValueError

                request.session["nearby_location"] = {
                    "latitude": latitude,
                    "longitude": longitude
                }

                request.session["nearby_radius"] = clean_radius(
                    request.POST.get("radius")
                )

                messages.success(
                    request,
                    "Nearby gathering search enabled!"
                )

            except (TypeError, ValueError):
                messages.error(
                    request,
                    "Unable to retrieve your location. Please try again."
                )

        elif action == "update_radius":

            if request.session.get("nearby_location"):
                request.session["nearby_radius"] = clean_radius(
                    request.POST.get("radius")
                )

        elif action == "clear_location":

            request.session.pop("nearby_location", None)
            request.session.pop("nearby_radius", None)

            messages.success(
                request,
                "Nearby location filter cleared."
            )

        return redirect("posts")

    # Retrieve saved browser location from session
    nearby_location = request.session.get("nearby_location")

    nearby_active = False
    nearby_latitude = None
    nearby_longitude = None

    nearby_radius = clean_radius(
        request.session.get("nearby_radius", 10)
    )

    if nearby_location:

        try:
            nearby_latitude = float(
                nearby_location["latitude"]
            )

            nearby_longitude = float(
                nearby_location["longitude"]
            )

            nearby_active = (
                    math.isfinite(nearby_latitude)
                    and math.isfinite(nearby_longitude)
                    and -90 <= nearby_latitude <= 90
                    and -180 <= nearby_longitude <= 180
            )

        except (KeyError, TypeError, ValueError):
            nearby_active = False

        if not nearby_active:
            request.session.pop("nearby_location", None)
            request.session.pop("nearby_radius", None)

    # Get upcoming open gatherings
    gatherings = MealGathering.objects.filter(
        status="open",
        date_time__gt=timezone.now()
    )

    gatherings = gatherings.order_by("date_time", "pk")

    # Existing search and dietary filters
    filter_mode = request.GET.get("filters")
    advanced_filters = filter_mode in {"open", "advanced"}

    profile = (
        getattr(request.user, "meal_profile", None)
        if request.user.is_authenticated
        else None
    )

    search_data = request.GET.copy()

    if filter_mode != "advanced":

        dietary = []
        allergens = []

        if profile:

            if profile.dietary_preferences not in {
                DietaryPreference.OMNIVORE,
                DietaryPreference.OTHERS
            }:
                dietary = [profile.dietary_preferences]

            allergens = list(
                profile.allergies.values_list("name", flat=True)
            )

        search_data["location"] = ""
        search_data.setlist("dietary", dietary)
        search_data["allergens_text"] = ", ".join(allergens)

    search_form = GatheringSearchForm(search_data)

    search_active = False
    using_saved_filters = False
    allergen_filters_active = False
    keyword_fallback = False

    if search_form.is_valid():

        filters = search_form.cleaned_data

        search = filters["q"]
        location = filters["location"]
        dietary = filters["dietary"]
        allergens = filters["allergens_text"]

        normalized_allergens = ", ".join(allergens)

        if search_data.get("allergens_text", "") != normalized_allergens:
            search_data = search_data.copy()
            search_data["allergens_text"] = normalized_allergens

            search_form = GatheringSearchForm(search_data)

        if not search and filter_mode != "advanced":
            dietary = []
            allergens = []

        using_saved_filters = (
                not advanced_filters
                and bool(dietary or allergens)
        )

        search_active = bool(
            search or location or dietary or allergens
        )

        # Existing text-based location search
        if location:
            gatherings = gatherings.filter(
                location__icontains=location
            )

        # Existing dietary filters
        for tag in dietary:
            gatherings = gatherings.filter(
                **{f"dietary_tags__{tag}": True}
            )

        # Existing allergen filters
        if allergens:
            gatherings = gatherings.exclude(
                may_contain_allergens__name__in=allergens
            )

            allergen_filters_active = True

        # Existing AI semantic search
        if search and gatherings.exists():

            try:
                ranked = rank_gatherings(gatherings, search)

            except EmbeddingUnavailable:
                ranked = []

            if ranked:

                gatherings = ranked

            else:

                keyword_fallback = True

                gatherings = gatherings.filter(
                    Q(title__icontains=search)
                    | Q(cuisine_type__icontains=search)
                    | Q(meal_name__icontains=search)
                    | Q(location__icontains=search)
                )

    else:

        search_active = True
        gatherings = gatherings.none()

    # ==========================================
    # NEW: NEARBY GATHERING FILTER
    # ==========================================

    if nearby_active:

        nearby_gatherings = []

        for gathering in gatherings:

            # Skip older gatherings without coordinates
            if (
                    gathering.latitude is None
                    or gathering.longitude is None
            ):
                continue

            # Calculate distance from user to gathering
            distance = haversine_miles(
                nearby_latitude,
                nearby_longitude,
                gathering.latitude,
                gathering.longitude
            )

            # Only include gatherings within selected radius
            if distance <= nearby_radius:
                gathering.distance_miles = round(distance, 1)

                nearby_gatherings.append(gathering)

        # Sort closest gatherings first
        nearby_gatherings.sort(
            key=lambda gathering: gathering.distance_miles
        )

        gatherings = nearby_gatherings

    context = {
        "gatherings": gatherings,
        "search_form": search_form,
        "search_active": search_active,
        "keyword_fallback": keyword_fallback,
        "advanced_filters": advanced_filters,
        "using_saved_filters": using_saved_filters,
        "allergen_filters_active": allergen_filters_active,
        "has_meal_profile": profile is not None,

        "nearby_active": nearby_active,
        "nearby_radius": nearby_radius,
        "nearby_location": nearby_location,
    }

    return render(request, "posts.html", context)


def gathering_detail(request, gathering_id):
    gathering = get_object_or_404(
        MealGathering,
        id=gathering_id
    )

    context = {
        "gathering": gathering
    }

    return render(request, "post_detail.html", context)


@login_required
def gathering_create(request):
    profile = User.objects.filter(
        account=request.user
    ).first()

    if profile is None:
        messages.error(
            request,
            "Please create your profile before hosting a meal."
        )
        return redirect("users:user")

    if request.method == "POST":

        form = MealGatheringForm(
            request.POST,
            request.FILES,
            user=request.user
        )

        form.instance.host = request.user
        gathering = save_gathering(form)
        if gathering:
            messages.success(
                request,
                "Your meal gathering was created!"
            )

            return redirect(
                "gathering_detail",
                gathering_id=gathering.id
            )

    else:
        form = MealGatheringForm(user=request.user)

    context = {
        "form": form,
        "editing": False
    }

    return render(request, "post_form.html", context)


@login_required
def gathering_edit(request, gathering_id):
    gathering = get_object_or_404(
        MealGathering,
        id=gathering_id,
        host=request.user
    )

    if request.method == "POST":

        form = MealGatheringForm(
            request.POST,
            request.FILES,
            instance=gathering,
            user=request.user
        )

        if save_gathering(form):
            messages.success(
                request,
                "Your gathering was updated!"
            )

            return redirect(
                "gathering_detail",
                gathering_id=gathering.id
            )

    else:
        form = MealGatheringForm(
            instance=gathering,
            user=request.user
        )

    context = {
        "form": form,
        "editing": True,
        "gathering": gathering
    }

    return render(request, "post_form.html", context)


@login_required
@require_POST
def gathering_cancel(request, gathering_id):
    gathering = get_object_or_404(
        MealGathering,
        id=gathering_id,
        host=request.user
    )

    gathering.status = "cancelled"

    gathering.save()

    messages.success(
        request,
        "Your meal gathering was cancelled."
    )

    return redirect(
        "gathering_detail",
        gathering_id=gathering.id
    )


@login_required
def my_gatherings(request):
    gatherings = MealGathering.objects.filter(
        host=request.user
    ).order_by("-date_time")

    context = {
        "gatherings": gatherings,
        "mine": True
    }

    return render(request, "posts.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def gathering_delete(request, gathering_id):
    gathering = get_object_or_404(MealGathering, pk=gathering_id, host=request.user)
    if request.method == "POST" and request.POST.get("confirm") == "yes":
        gathering.delete()
        messages.success(request, "Gathering deleted.")
        return redirect("my_gatherings")
    return render(request, "confirm_delete.html", {
        "item_name": gathering.title,
        "cancel_url": "my_gatherings",
    })
