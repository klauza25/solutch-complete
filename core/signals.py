from django.db.models.signals import post_migrate, pre_save
from django.dispatch import receiver

from .tenant import attribuer_structure


@receiver(post_migrate)
def setup_roles(sender, **kwargs):
    pass


@receiver(pre_save, dispatch_uid='core.attribuer_structure')
def rattacher_a_la_structure_courante(sender, instance, **kwargs):
    """Toute écriture via une requête reste dans le périmètre de l'utilisateur."""
    attribuer_structure(sender, instance, **kwargs)
