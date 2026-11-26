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

from .decorators import super_admin_required
from .forms import StructureForm
from .models import AuditLog, Structure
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

    return render(request, 'dashboard/super_admin/structures.html', {
        'form': form,
        'structures': Structure.objects.order_by('nom'),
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
