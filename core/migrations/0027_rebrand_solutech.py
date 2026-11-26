"""Passe la ligne unique des réglages de l'établissement à « Solutech ».

Les écrans lisent le nom depuis PlatformSetting : changer le seul défaut du
modèle ne suffirait pas, la base garderait l'ancienne valeur. La migration est
idempotente et ne touche qu'un nom exactement historique, pour ne pas écraser
un nom personnalisé par la direction.
"""

from django.db import migrations, models

ANCIENS_NOMS = ("Universe Academy", "Univers Academy")
NOUVEAU_NOM = "Solutech"


def renommer(apps, schema_editor):
    PlatformSetting = apps.get_model('core', 'PlatformSetting')
    PlatformSetting.objects.filter(nom__in=ANCIENS_NOMS).update(nom=NOUVEAU_NOM)


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0026_compat_password_must_change'),
    ]

    operations = [
        migrations.RunPython(renommer, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='platformsetting',
            name='nom',
            field=models.CharField(
                default=NOUVEAU_NOM,
                max_length=120,
                verbose_name="Nom de l'établissement",
                help_text="Le mot qui signe les écrans, les reçus et les documents imprimés.",
            ),
        ),
    ]
