"""Cloisonnement des données par structure (entreprise / centre de formation).

Le contexte est porté par un `threading.local` posé par l'intergiciel
`AccountStatusMiddleware`, déjà enregistré dans les settings. Aucun réglage
Django n'est modifié : les gabarits, les vues et les formulaires héritent
du même périmètre via le manager par défaut des modèles métier.

Un compte sans structure (ou un super administrateur de la plateforme) garde
une vue globale : c'est le comportement historique, conservé pour les outils
d'administration, les commandes et la migration des données existantes.
"""
from contextlib import contextmanager
from threading import local

from django.db import models

_etat = local()


def activer(structure, acces_global=False):
    """Installe le périmètre de la requête en cours."""
    _etat.structure = structure
    _etat.acces_global = bool(acces_global)


def desactiver():
    """Retire le périmètre en fin de requête."""
    _etat.structure = None
    _etat.acces_global = False


def structure_courante():
    return getattr(_etat, 'structure', None)


def acces_global():
    return getattr(_etat, 'acces_global', False)


@contextmanager
def contexte(structure, acces_global=False):
    """Change le périmètre le temps d'un bloc, puis le restitue (tests, tâches).

    Le paramètre porte le même nom que la fonction d'interrogation, ce qui est
    volontaire : les appelants lisent `contexte(structure, acces_global=True)`.
    """
    precedent = (structure_courante(), globals()['acces_global']())
    activer(structure, acces_global)
    try:
        yield
    finally:
        activer(*precedent)


def structure_par_defaut():
    """La structure d'accueil des parcours publics, sans requête en cours.

    C'est celle qui porte le nom de la plateforme (Solutech en base), sinon la
    plus ancienne active : les visiteurs ne choisissent pas d'organisation.
    """
    from . import parametres
    from .models import Structure

    actives = Structure.objects.filter(active=True)
    return (
        actives.filter(nom=parametres.ligne().nom).first()
        or actives.order_by('created_at').first()
    )


def filtrer(queryset):
    """Limite un queryset à la structure courante, sauf accès global."""
    structure = structure_courante()
    if structure is None or acces_global():
        return queryset
    return queryset.filter(structure=structure)


class StructureManager(models.Manager):
    """Manager par défaut : ne montre que la structure courante."""

    def get_queryset(self):
        return filtrer(super().get_queryset())

    def unscoped(self):
        """Accès explicite à toutes les structures (super admin, migrations)."""
        return super().get_queryset()


def attribuer_structure(sender, instance, **kwargs):
    """Rattache automatiquement un nouvel objet à la structure courante.

    Les écritures sans requête (commandes, tests, migrations) gardent la
    valeur explicite éventuellement fournie par l'appelant.
    """
    if not hasattr(instance, 'structure_id') or instance.structure_id is not None:
        return
    structure = structure_courante()
    if structure is not None:
        instance.structure = structure
