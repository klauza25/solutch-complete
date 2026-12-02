"""Ajout d'un groupe depuis les fiches étudiant et utilisateur."""
from datetime import timedelta

from django.urls import reverse

from core.models import CourseSession, Enrollment

from .base import BusinessTestBase


class AjoutGroupeTests(BusinessTestBase):
    def setUp(self):
        self.client = self.client_for(self.secretaire)
        self.second_session = self.make_second_session()

    def make_second_session(self):
        return CourseSession.objects.create(
            course=self.course,
            starts_at=self.today + timedelta(days=10),
            ends_at=self.today + timedelta(days=100),
            schedule='Lun-Ven 10h-12h',
            capacity=20,
            status=CourseSession.Status.PLANNED,
        )

    def student_detail_url(self):
        return reverse(
            'core:dashboard:student-detail', args=[self.etudiant.id])

    def user_detail_url(self):
        return reverse(
            'core:dashboard:user-detail', args=[self.etudiant.id])

    def add_url(self):
        return reverse(
            'core:dashboard:student-add-group', args=[self.etudiant.id])

    # -- Fiche secrétariat ------------------------------------------------

    def test_la_fiche_etudiant_propose_les_groupes_disponibles(self):
        response = self.client.get(self.student_detail_url())

        self.assertEqual(response.status_code, 200)
        form = response.context['add_group_form']
        self.assertIsNotNone(form)
        groupes = form.fields['session'].queryset
        self.assertIn(self.second_session, groupes)
        self.assertNotIn(self.session, groupes)
        self.assertContains(response, 'Ajouter un groupe')

    def test_l_ajout_rapide_cree_une_inscription_active_et_l_audite(self):
        response = self.client.post(
            self.add_url(), {'session': self.second_session.pk})

        self.assertRedirects(
            response, self.student_detail_url(),
            fetch_redirect_response=False,
        )
        enrollment = Enrollment.objects.get(
            student=self.etudiant, session=self.second_session)
        self.assertEqual(enrollment.status, Enrollment.Status.ACTIVE)
        self.assertEqual(enrollment.net_amount, self.course.fee_amount)
        self.assertEqual(enrollment.registered_by, self.secretaire)
        self.assert_audited('ENROLLMENT_CREATE', enrollment.pk)

    def test_un_groupe_deja_suivi_n_est_pas_ajoute_deux_fois(self):
        self.client.post(
            self.add_url(), {'session': self.second_session.pk})
        response = self.client.post(
            self.add_url(), {'session': self.second_session.pk})

        self.assertRedirects(
            response, self.student_detail_url(),
            fetch_redirect_response=False,
        )
        self.assertEqual(
            Enrollment.objects.filter(
                student=self.etudiant, session=self.second_session).count(),
            1,
        )

    def test_un_groupe_invalide_est_refuse(self):
        response = self.client.post(self.add_url(), {'session': self.session.pk})

        self.assertRedirects(
            response, self.student_detail_url(),
            fetch_redirect_response=False,
        )
        self.assertEqual(
            Enrollment.objects.filter(
                student=self.etudiant, session=self.session).count(),
            1,
        )

    # -- Fiche utilisateur du super administrateur -----------------------

    def test_la_fiche_utilisateur_liste_les_formations_et_le_formulaire(self):
        client = self.client_for(self.super_admin)
        response = client.get(self.user_detail_url())

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['est_etudiant'])
        self.assertIsNotNone(response.context['add_group_form'])
        self.assertContains(response, 'Formations et inscriptions')
        self.assertContains(response, 'Ajouter un groupe')
        self.assertContains(
            response, self.session.course.title)

    def test_l_ajout_depuis_la_fiche_utilisateur_revient_sur_la_fiche(self):
        client = self.client_for(self.super_admin)
        response = client.post(self.add_url(), {
            'session': self.second_session.pk,
            'next': self.user_detail_url(),
        })

        self.assertRedirects(
            response, self.user_detail_url(),
            fetch_redirect_response=False,
        )
        self.assertTrue(Enrollment.objects.filter(
            student=self.etudiant, session=self.second_session).exists())

    def test_une_fiche_non_etudiante_n_affiche_pas_les_formations(self):
        client = self.client_for(self.super_admin)
        response = client.get(reverse(
            'core:dashboard:user-detail', args=[self.formateur.id]))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['est_etudiant'])
        self.assertNotContains(response, 'Formations et inscriptions')

    def test_un_etudiant_ne_peut_pas_ajouter_un_groupe(self):
        client = self.client_for(self.etudiant)
        response = client.post(
            self.add_url(), {'session': self.second_session.pk})

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Enrollment.objects.filter(
            student=self.etudiant, session=self.second_session).exists())
