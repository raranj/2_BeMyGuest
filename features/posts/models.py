from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.conf import settings


class MealGathering(models.Model):
    STATUS_CHOICES = [
        ("open", "Open"),
        ("full", "Full"),
        ("cancelled", "Cancelled"),
        ("completed", "Completed"),
    ]

    id = models.BigAutoField(primary_key=True)

    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="meal_gatherings"
    )

    title = models.CharField(max_length=200)

    description = models.TextField(blank=True)

    cuisine_type = models.CharField(max_length=100)

    date_time = models.DateTimeField()

    location = models.CharField(max_length=200)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-90),
            MaxValueValidator(90)
        ]
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-180),
            MaxValueValidator(180)
        ]
    )
    dietary_tags = models.JSONField(default=dict, blank=True)
    declared_absent_allergens = models.ManyToManyField(
        "users.Allergy", blank=True, related_name="gatherings_declared_absent"
    )
    may_contain_allergens = models.ManyToManyField(
        "users.Allergy", blank=True, related_name="gatherings_may_contain"
    )

    max_guests = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    meal_name = models.CharField(
        max_length=255,
        blank=True
    )

    meal_description = models.TextField(blank=True)

    meal_image = models.ImageField(
        upload_to="meal_gatherings/",
        blank=True
    )

    recipe = models.ForeignKey(
        "recipes.Recipe",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="meal_gatherings"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="open"
    )

    def __str__(self):
        return self.title


class GatheringEmbedding(models.Model):
    gathering = models.OneToOneField(
        MealGathering, primary_key=True, on_delete=models.CASCADE, related_name="embedding"
    )
    model_revision = models.CharField(max_length=40)
    source_hash = models.CharField(max_length=64)
    vector = models.JSONField()
