"""Suivi manuel de l'abonnement SaaS des structures.

Le tarif est une règle globale, posée par le super admin dans Paramètres
généraux. Une structure est facturée à partir du mois de sa création : un
paiement par mois, enregistré à la main, sans passerelle ni écriture de caisse.
Ce module ne fait que calculer et lire : il n'écrit jamais en base.
"""
import calendar
from datetime import date

from django.utils import timezone

from .models import MOIS, PlatformSetting, SubscriptionPayment

TARIF_PAR_DEFAUT = 50000


def tarif_abonnement():
    """Le tarif global en vigueur, même quand une structure est ouverte."""
    reglages = PlatformSetting.objects.first()
    return reglages.abonnement_mensuel if reglages else TARIF_PAR_DEFAUT


def date_debut(structure):
    """Le jour de création de la structure, ramené à une date locale."""
    source = structure.created_at or timezone.now()
    if timezone.is_aware(source):
        return timezone.localdate(source)
    return source.date() if hasattr(source, 'date') else source


def periodes_dues(structure, aujourd_hui=None):
    """Les couples (année, mois) facturables, du mois de création à aujourd'hui."""
    aujourd_hui = aujourd_hui or timezone.localdate()
    debut = date_debut(structure).replace(day=1)
    fin = aujourd_hui.replace(day=1)
    if debut > fin:
        return []
    periodes = []
    annee, mois = debut.year, debut.month
    while (annee, mois) <= (fin.year, fin.month):
        periodes.append((annee, mois))
        mois += 1
        if mois == 13:
            annee, mois = annee + 1, 1
    return periodes


def date_echeance(structure, annee, mois):
    """Le jour d'échéance d'un mois, ramené à la fin du mois court."""
    jour = min(date_debut(structure).day, calendar.monthrange(annee, mois)[1])
    return date(annee, mois, jour)


def periode_facturable(structure, annee, mois, aujourd_hui=None):
    """Un mois ne peut être ni avant la création, ni dans le futur."""
    aujourd_hui = aujourd_hui or timezone.localdate()
    debut = date_debut(structure).replace(day=1)
    return (debut.year, debut.month) <= (annee, mois) <= (
        aujourd_hui.year, aujourd_hui.month
    )


def etat(structure, aujourd_hui=None, paiements_par_mois=None, tarif=None):
    """L'état d'abonnement d'une structure, sans aucune écriture."""
    aujourd_hui = aujourd_hui or timezone.localdate()
    tarif = tarif if tarif is not None else tarif_abonnement()
    payes = paiements_par_mois or {}
    lignes = []
    for annee, mois in periodes_dues(structure, aujourd_hui):
        paiement = payes.get((annee, mois))
        lignes.append({
            'annee': annee,
            'mois': mois,
            'libelle': dict(MOIS).get(mois, ''),
            'echeance': date_echeance(structure, annee, mois),
            'paye': paiement is not None,
            'paiement': paiement,
        })
    impayes = [ligne for ligne in lignes if not ligne['paye']]
    return {
        'structure': structure,
        'tarif': tarif,
        'lignes': lignes,
        'dues': len(lignes),
        'payees': len(lignes) - len(impayes),
        'retard': len(impayes),
        'en_retard': bool(impayes),
        'montant_du': len(impayes) * tarif,
        'prochaine_echeance': impayes[0]['echeance'] if impayes else None,
    }


def etats(structures, aujourd_hui=None):
    """Les états de plusieurs structures en un seul lot de paiements."""
    structures = list(structures)
    ides = [structure.id for structure in structures]
    grouping = {}
    paiements = SubscriptionPayment.objects.unscoped().filter(
        structure_id__in=ides,
    ).select_related('recorded_by')
    for paiement in paiements:
        grouping.setdefault(paiement.structure_id, {})[
            (paiement.period_year, paiement.period_month)
        ] = paiement
    tarif = tarif_abonnement()
    return {
        structure.id: etat(
            structure, aujourd_hui, grouping.get(structure.id, {}), tarif
        )
        for structure in structures
    }
