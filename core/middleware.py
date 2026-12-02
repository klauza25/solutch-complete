from django.shortcuts import redirect

from .models import AccountStatus, Structure
from .tenant import activer, desactiver

PUBLIC_PATHS = [
    '/',
    '/confidentialite/',
    '/conditions-generales/',
    '/robots.txt',
    '/sitemap.xml',
    '/manifest.webmanifest',
    '/sw.js',
    '/login/',
    '/logout/',
    '/mot-de-passe-oublie/',
    '/reinitialiser/',
    '/register/',
    '/demande-acces/',
    '/bourses/',
    '/bourses/candidature/',
    '/bourses/suivi/',
    '/pending-approval/',
    '/access-denied/',
]


class AccountStatusMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            if request.user.is_authenticated:
                # Le périmètre structure est résolu une seule fois, avant les
                # vues : toutes les requêtes suivantes sont cloisonnées.
                structure = request.user.structure
                global_acces = structure is None

                # Le super administrateur garde la vue plateforme par défaut.
                # Quand il choisit une structure dans la barre latérale, la
                # session porte ce choix et toutes ses écritures y restent.
                if request.user.has_role('SUPER_ADMIN'):
                    choice = request.session.get('structure_active_id')
                    if choice:
                        structure = Structure.objects.filter(
                            id=choice, active=True
                        ).first()
                        if structure is None:
                            request.session.pop('structure_active_id', None)
                        global_acces = structure is None
                    else:
                        structure = None
                        global_acces = True

                activer(structure, acces_global=global_acces)
            else:
                desactiver()

            if request.user.is_authenticated and not request.user.is_superuser:
                path = request.path

                is_public = False
                for p in PUBLIC_PATHS:
                    if p == '/':
                        if path == '/':
                            is_public = True
                            break
                    elif path.startswith(p):
                        is_public = True
                        break

                is_static = path.startswith('/static/') or path.startswith('/media/')
                is_admin = path.startswith('/admin/')
                is_documents = path.startswith('/documents/')

                if not is_public and not is_static and not is_admin and not is_documents:
                    if request.user.account_status == AccountStatus.PENDING_APPROVAL:
                        return redirect('core:pending-approval')
                    elif request.user.account_status in (
                        AccountStatus.SUSPENDED,
                        AccountStatus.DISABLED,
                        AccountStatus.REJECTED
                    ):
                        return redirect('core:access-denied')

            return self.get_response(request)
        finally:
            # Les threads du serveur WSGI sont réutilisés : jamais de périmètre
            # résiduel d'une requête à l'autre.
            desactiver()
