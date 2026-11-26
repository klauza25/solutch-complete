"""Isolation SaaS : chaque structure ne voit que ses propres données."""

from django.test import Client
from django.urls import reverse

from core import parametres
from core.models import (
    AccountStatus, AuditLog, Course, RoleKey, Structure, TypeStructure, User,
)
from core.tenant import contexte

from .base import BusinessTestBase, TEST_PASSWORD


class StructureIsolationTests(BusinessTestBase):
    def setUp(self):
        super().setUp()
        self.structure_a = Structure.objects.create(
            nom='Alpha Formation', type_structure=TypeStructure.CENTRE_FORMATION,
        )
        self.structure_b = Structure.objects.create(
            nom='Bêta Conseil', type_structure=TypeStructure.ENTREPRISE,
        )

    def test_les_ecritures_sont_attachees_a_la_structure_courante(self):
        with contexte(self.structure_a):
            cours_a = Course.objects.create(
                title='Web à Alpha', domain='Informatique', fee_amount=100,
            )
            self.assertEqual(cours_a.structure, self.structure_a)

        with contexte(self.structure_b):
            self.assertFalse(Course.objects.filter(pk=cours_a.pk).exists())
            cours_b = Course.objects.create(
                title='Web à Bêta', domain='Informatique', fee_amount=100,
            )
            self.assertEqual(cours_b.structure, self.structure_b)

        self.assertEqual(
            Course.objects.unscoped().filter(
                pk__in=[cours_a.pk, cours_b.pk]
            ).count(),
            2,
        )

    def test_les_comptes_sont_isoles_mais_le_super_admin_voit_tout(self):
        alex = User.objects.create_user(
            email='alex@alpha.test', password=TEST_PASSWORD,
            account_status=AccountStatus.ACTIVE, structure=self.structure_a,
        )
        User.objects.create_user(
            email='ben@beta.test', password=TEST_PASSWORD,
            account_status=AccountStatus.ACTIVE, structure=self.structure_b,
        )

        with contexte(self.structure_a):
            self.assertEqual(
                list(User.objects.filter(pk=alex.pk).values_list('pk', flat=True)),
                [alex.pk],
            )
            self.assertFalse(User.objects.filter(email='ben@beta.test').exists())
            self.assertEqual(parametres.ligne().nom, self.structure_a.nom)

        with contexte(self.structure_a, acces_global=True):
            self.assertTrue(User.objects.filter(email='ben@beta.test').exists())

    def test_les_reglages_lus_suivent_la_structure_ouverte(self):
        with contexte(self.structure_b):
            self.assertEqual(parametres.nom(), self.structure_b.nom)
            self.assertEqual(
                parametres.ligne().email, 'universacademy70@gmail.com')


class StructureSuperAdminTests(BusinessTestBase):
    def setUp(self):
        super().setUp()
        self.structure_a = Structure.objects.create(
            nom='Alpha Formation', type_structure=TypeStructure.CENTRE_FORMATION,
        )
        self.structure_b = Structure.objects.create(
            nom='Bêta Conseil', type_structure=TypeStructure.ENTREPRISE,
        )

    def test_il_cree_une_structure_et_la_trace(self):
        client = self.client_for(self.super_admin)
        response = client.post(reverse('core:dashboard:structures'), {
            'nom': 'Gamma Académie',
            'type_structure': TypeStructure.CENTRE_FORMATION,
            'email': 'gamma@test.local',
            'seuil_alerte': 80,
            'devise': 'FCFA',
        })
        self.assertRedirects(
            response, reverse('core:dashboard:structures'),
            fetch_redirect_response=False,
        )
        cree = Structure.objects.get(nom='Gamma Académie')
        self.assertEqual(cree.type_structure, TypeStructure.CENTRE_FORMATION)
        self.assertTrue(AuditLog.objects.filter(
            entity_type='Structure', entity_id=str(cree.id),
            action='STRUCTURE_CREATE',
        ).exists())

    def test_un_admin_ne_peut_pas_ouvrir_l_ecran_des_structures(self):
        client = self.client_for(self.admin)
        self.assertEqual(
            client.get(reverse('core:dashboard:structures')).status_code, 403)

    def test_le_selecteur_ouvre_un_espace_puis_revient_a_la_plateforme(self):
        client = self.client_for(self.super_admin)
        response = client.post(reverse('core:dashboard:structure-activer'), {
            'structure_id': str(self.structure_a.id),
            'next': reverse('core:dashboard:structures'),
        })
        self.assertRedirects(
            response, reverse('core:dashboard:structures'),
            fetch_redirect_response=False,
        )

        page = client.get(reverse('core:dashboard:structures'))
        self.assertEqual(page.context['plateforme'].id, self.structure_a.id)
        self.assertContains(page, 'Alpha Formation')

        client.post(reverse('core:dashboard:structure-globale'), {
            'next': reverse('core:dashboard:structures'),
        })
        page = client.get(reverse('core:dashboard:structures'))
        self.assertNotEqual(page.context['plateforme'].id, self.structure_a.id)

    def test_une_structure_ouverte_cloisonne_les_listes_du_dashboard(self):
        User.objects.create_user(
            email='visible@alpha.test', password=TEST_PASSWORD,
            account_status=AccountStatus.ACTIVE, structure=self.structure_a,
        )
        User.objects.create_user(
            email='invisible@beta.test', password=TEST_PASSWORD,
            account_status=AccountStatus.ACTIVE, structure=self.structure_b,
        )
        client = self.client_for(self.super_admin)
        session = client.session
        session['structure_active_id'] = str(self.structure_b.id)
        session.save()

        liste = client.get(reverse('core:dashboard:user-list'))
        self.assertEqual(liste.status_code, 200)
        self.assertContains(liste, 'invisible@beta.test')
        self.assertNotContains(liste, 'visible@alpha.test')

    def test_la_creation_de_compte_reste_dans_l_espace_choisi(self):
        client = self.client_for(self.super_admin)
        client.post(reverse('core:dashboard:user-create'), {
            'first_name': 'Nouveau',
            'last_name': 'Alpha',
            'email': 'cree@alpha.test',
            'phone': '+242060000050',
            'role': RoleKey.ASSISTANT_ADMIN,
            'structure': str(self.structure_a.id),
            'password': TEST_PASSWORD,
        })
        self.assertEqual(
            User.objects.unscoped().get(email='cree@alpha.test').structure,
            self.structure_a,
        )

    def test_inscription_publique_rejoint_la_structure_d_accueil(self):
        client = Client()
        response = client.post(reverse('core:register'), {
            'first_name': 'Public',
            'last_name': 'Inscrit',
            'email': 'public@solutech.test',
            'password': TEST_PASSWORD,
            'password_confirm': TEST_PASSWORD,
            'requested_role': RoleKey.ETUDIANT,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            User.objects.unscoped().get(email='public@solutech.test').structure.nom,
            'Solutech',
        )
