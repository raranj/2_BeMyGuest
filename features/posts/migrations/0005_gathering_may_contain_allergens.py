from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("posts", "0004_gathering_search")]

    operations = [
        migrations.AlterField(
            model_name="mealgathering",
            name="meal_name",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="mealgathering",
            name="may_contain_allergens",
            field=models.ManyToManyField(
                blank=True, related_name="gatherings_may_contain", to="users.allergy"
            ),
        ),
    ]
