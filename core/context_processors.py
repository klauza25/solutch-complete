from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def _greeting():
    hour = timezone.localtime().hour
    if hour < 12:
        return _("Bonjour")
    if hour < 18:
        return _("Bon après-midi")
    return _("Bonsoir")


def _initials(user):
    first = (user.first_name or "").strip()
    last = (user.last_name or "").strip()
    if first or last:
        return f"{first[:1]}{last[:1]}".upper() or "?"
    email = (user.email or "").strip()
    return email[:2].upper() or "?"


def user_profile_context(request):
    ctx = {}
    if request.user.is_authenticated:
        from .models import Message, RoleKey

        primary = request.user.primary_role
        try:
            primary_label = RoleKey(primary).label if primary else ""
        except ValueError:
            primary_label = primary or ""

        ctx['user_roles'] = list(
            request.user.roles.values_list('key', flat=True)
        )
        ctx['user_primary_role'] = primary
        ctx['user_primary_role_label'] = primary_label
        ctx['user_internal_code'] = request.user.internal_code
        ctx['user_initials'] = _initials(request.user)
        ctx['user_display_name'] = request.user.display_label
        ctx['user_avatar_url'] = (
            request.user.avatar.url if request.user.avatar else ''
        )
        ctx['greeting'] = _greeting()
        ctx['is_elevated'] = request.user.is_elevated
        ctx['can_manage_users'] = request.user.has_any_role(
            'SUPER_ADMIN', 'ADMIN'
        )
        from .decorators import ENROLLMENT_VALIDATION_ROLES

        ctx['can_validate_enrollment'] = request.user.has_any_role(
            *ENROLLMENT_VALIDATION_ROLES
        )
        # Le bouton « Encaisser » suit la matrice des permissions, pas une liste
        # de rôles : c'est elle qui décide qui tient la caisse. Les rôles élevés
        # l'ont aussi — la direction a demandé que le super administrateur
        # puisse encaisser lui-même.
        ctx['can_record_payment'] = (
            request.user.is_elevated
            or request.user.has_perm_key('finance.write')
        )
        try:
            ctx['unread_notifications'] = (
                request.user.notifications.filter(is_read=False).count()
            )
        except Exception:
            ctx['unread_notifications'] = 0
        try:
            ctx['unread_messages'] = Message.objects.filter(
                conversation__participants=request.user,
                read_at__isnull=True,
            ).exclude(sender=request.user).count()
        except Exception:
            # Le compteur ne doit jamais faire échouer le rendu d'une page.
            ctx['unread_messages'] = 0
    return ctx


def plateforme_context(request):
    """Nom, coordonnées et devise de la structure affichée à l'écran.

    Chaque structure porte ses propres réglages ; le super administrateur de
    la plateforme conserve la ligne globale historique et voit la liste des
    structures. Les gabarits continuent d'écrire `{{ plateforme.nom }}`.
    """
    from . import parametres
    from .models import Structure
    from .tenant import structure_courante

    structure = structure_courante()
    est_super_admin = (
        getattr(request.user, 'is_authenticated', False)
        and request.user.has_role('SUPER_ADMIN')
    )
    # Seul le super administrateur peut changer d'organisation : les autres
    # comptes ne voient même pas le nom des structures voisines.
    structures = list(
        Structure.objects.filter(active=True).order_by('nom')
    ) if est_super_admin else []

    return {
        'plateforme': structure or parametres.ligne(),
        'structures': structures,
    }


def analytics_context(request):
    from django.conf import settings

    return {'analytics_measurement_id': settings.GA4_MEASUREMENT_ID}
