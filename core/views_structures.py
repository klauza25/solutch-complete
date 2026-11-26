"""Structures SaaS : création et changement d'espace par le super administrateur.

Une structure est une entreprise ou un centre de formation. Sa création ne
invente aucun compte : elle pose seulement le périmètre dans lequel les
utilisateurs et les données seront ensuite enregistrés. Le cloisonnement est
appliqué par `core.tenant` à toutes les requêtes de la requête en cours.
"""
from uuid import UUID

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_http_methods

from . import abonnements
from .decorators import super_admin_required
from .forms import StructureForm, SubscriptionPaymentForm
from .models import AuditLog, Structure, SubscriptionPayment
from .utils import log_audit


def _resume(structure):
    return {
        'nom': structure.nom,
        'type': structure.get_type_structure_display(),
        'email': structure.email,
        'active': structure.active,
    }


def _retour(request):
    """Reste sur la page d'où vient le changement d'espace, sans ouverture."""
    cible = request.POST.get('next') or ''
    if cible and url_has_allowed_host_and_scheme(
            cible, allowed_hosts={request.get_host()},
            require_https=request.is_secure()):
        return redirect(cible)
    return redirect('core:dashboard:structures')


@super_admin_required
@require_http_methods(['GET', 'POST'])
def structures(request):
    """Liste des structures et formulaire de création, réservés au super admin."""
    form = StructureForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        structure = form.save()
        log_audit(
            request, 'STRUCTURE_CREATE', 'Structure', str(structure.id),
            before={}, after=_resume(structure),
        )
        messages.success(
            request,
            _("La structure « %(nom)s » a été créée.") % {'nom': structure.nom},
        )
        return redirect('core:dashboard:structures')

    structures = list(Structure.objects.order_by('nom'))
    etats = abonnements.etats(structures)
    for structure in structures:
        structure.abonnement = etats[structure.id]
    paiements = SubscriptionPayment.objects.unscoped().select_related(
        'structure', 'recorded_by',
    ).order_by('-paid_at')[:20]

    return render(request, 'dashboard/super_admin/structures.html', {
        'form': form,
        'structures': structures,
        'paiements': paiements,
        'tarif_abonnement': abonnements.tarif_abonnement(),
        'historique': AuditLog.objects.filter(
            entity_type='Structure',
        ).select_related('actor').order_by('-created_at')[:20],
    })


def _activer(request, structure):
    request.session['structure_active_id'] = str(structure.id)
    messages.success(
        request,
        _("Vous travaillez maintenant dans « %(nom)s ».") % {'nom': structure.nom},
    )
    return _retour(request)


def _desactiver(request):
    request.session.pop('structure_active_id', None)
    messages.success(request, _("Vue plateforme restaurée."))
    return _retour(request)


@super_admin_required
@require_http_methods(['POST'])
def activer_structure(request, structure_id):
    """Ouvre un espace SaaS pour la suite de la session du super admin."""
    structure = Structure.objects.filter(id=structure_id, active=True).first()
    if structure is None:
        messages.error(request, _("Cette structure n'est pas disponible."))
        return redirect('core:dashboard:structures')
    return _activer(request, structure)


@super_admin_required
@require_http_methods(['POST'])
def activer_structure_par_formulaire(request):
    """Traitement du sélecteur de la barre latérale (une seule route)."""
    choice = (request.POST.get('structure_id') or '').strip()
    if not choice:
        return _desactiver(request)
    try:
        identifiant = UUID(choice)
    except (ValueError, AttributeError, TypeError):
        messages.error(request, _("Cette structure n'est pas disponible."))
        return redirect('core:dashboard:structures')
    return activer_structure(request, identifiant)


@super_admin_required
@require_http_methods(['POST'])
def desactiver_structure(request):
    """Revient à la vue plateforme, c'est-à-dire à toutes les structures."""
    return _desactiver(request)


def _resume_paiement(paiement):
    """Ce que l'audit retient d'un règlement d'abonnement."""
    return {
        'structure': paiement.structure.nom if paiement.structure else '',
        'annee': paiement.period_year,
        'mois': paiement.period_month,
        'montant': paiement.amount,
        'reference': paiement.reference,
    }


@super_admin_required
@require_http_methods(['GET', 'POST'])
def paiement_abonnement_create(request, structure_id):
    """Enregistre à la main la mensualité SaaS d'une structure."""
    structure = Structure.objects.filter(id=structure_id).first()
    if structure is None:
        messages.error(request, _("Cette structure n'est pas disponible."))
        return redirect('core:dashboard:structures')

    form = SubscriptionPaymentForm(request.POST or None, structure=structure)
    if request.method == 'POST' and form.is_valid():
        donnees = form.cleaned_data
        paiement = SubscriptionPayment(
            structure=structure,
            period_year=donnees['annee'],
            period_month=int(donnees['mois']),
            amount=donnees['montant'],
            currency=structure.devise or 'FCFA',
            method=donnees['moyen'],
            reference=donnees['reference'],
            paid_at=donnees['paye_le'],
            recorded_by=request.user,
            note=donnees['note'],
        )
        paiement.save()
        log_audit(
            request, 'ABONNEMENT_PAIEMENT_CREATE', 'SubscriptionPayment',
            str(paiement.id), before={}, after=_resume_paiement(paiement),
        )
        messages.success(
            request,
            _("Le paiement de %(mois)s %(annee)s pour « %(nom)s » a été enregistré.") % {
                'mois': paiement.period_label,
                'annee': paiement.period_year,
                'nom': structure.nom,
            },
        )
        return _retour(request)

    return render(request, 'dashboard/super_admin/abonnement_paiement_form.html', {
        'form': form,
        'structure': structure,
        'etat': abonnements.etat(structure),
        'next': request.POST.get('next') or request.GET.get('next') or '',
    })


@super_admin_required
@require_http_methods(['GET', 'POST'])
def paiement_abonnement_delete(request, paiement_id):
    """Corrige une saisie : suppression confirmée et tracée dans l'audit."""
    paiement = SubscriptionPayment.objects.unscoped().filter(
        id=paiement_id,
    ).select_related('structure').first()
    if paiement is None:
        messages.error(request, _("Ce paiement n'est plus disponible."))
        return redirect('core:dashboard:structures')

    if request.method == 'POST':
        avant = _resume_paiement(paiement)
        identifiant = str(paiement.id)
        paiement.delete()
        log_audit(
            request, 'ABONNEMENT_PAIEMENT_DELETE', 'SubscriptionPayment',
            identifiant, before=avant, after={},
        )
        messages.success(request, _("Le paiement d'abonnement a été supprimé."))
        return _retour(request)

    return render(
        request, 'dashboard/super_admin/abonnement_paiement_confirmer.html',
        {
            'paiement': paiement,
            'next': request.POST.get('next') or request.GET.get('next') or '',
        },
    )
