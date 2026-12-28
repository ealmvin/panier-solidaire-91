from django.db import migrations, models


def vehicle_to_cold_transport(apps, schema_editor):
    Organization = apps.get_model("organizations", "Organization")
    Organization.objects.filter(has_cold_vehicle=True).update(cold_transport="VEHICLE")


def cold_transport_to_vehicle(apps, schema_editor):
    """Retour arrière : le sac isotherme n'existe pas dans l'ancien modèle, il redevient « sans véhicule »."""
    Organization = apps.get_model("organizations", "Organization")
    Organization.objects.filter(cold_transport="VEHICLE").update(has_cold_vehicle=True)


class Migration(migrations.Migration):
    """Remplace la case « véhicule frigorifique » par trois réponses, sans perdre les réponses déjà données."""

    dependencies = [
        ("organizations", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="organization",
            name="cold_transport",
            field=models.CharField(
                choices=[
                    ("NONE", "Aucun équipement"),
                    ("ISOTHERMAL", "Sac ou glacière isotherme, avec plaques de froid"),
                    ("VEHICLE", "Véhicule frigorifique"),
                ],
                default="NONE",
                max_length=10,
                verbose_name="transport des produits froids",
            ),
        ),
        migrations.RunPython(vehicle_to_cold_transport, cold_transport_to_vehicle),
        migrations.RemoveField(model_name="organization", name="has_cold_vehicle"),
    ]
