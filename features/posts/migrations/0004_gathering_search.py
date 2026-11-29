import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("posts", "0003_initial"),
        ("users", "0003_shared_allergy_terms"),
    ]

    operations = [
        migrations.AddField(
            model_name="mealgathering",
            name="dietary_tags",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="mealgathering",
            name="declared_absent_allergens",
            field=models.ManyToManyField(
                blank=True, related_name="gatherings_declared_absent", to="users.allergy"
            ),
        ),
        migrations.CreateModel(
            name="GatheringEmbedding",
            fields=[
                (
                    "gathering",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="embedding",
                        serialize=False,
                        to="posts.mealgathering",
                    ),
                ),
                ("model_revision", models.CharField(max_length=40)),
                ("source_hash", models.CharField(max_length=64)),
                ("vector", models.JSONField()),
            ],
        ),
    ]
