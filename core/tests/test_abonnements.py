"""Abonnement SaaS : tarif global, mensualités suivies à la main et isolation."""
import calendar
from datetime import datetime, timedelta

from django.urls import reverse
from django.utils import timezone

from core import abonnements
from core.models import (
    AuditLog, PlatformSetting, Structure, SubscriptionPayment,
)
from core.tenant import contexte

from .base import BusinessTestBase


class AbonnementCalculTests(BusinessTestBase):
    def test_le_tarif_global_est_modifiable(self):
        reglages, _ = PlatformSetting.objects.get_or_create(
            pk=1, defaults={'nom': 'Solutech'},
        )
        self.assertEqual(reglages.abonnement_mensuel, 50000)
        self.assertEqual(abonnements.tarif_abonnement(), 50000)
        reglages.abonnement_mensuel = 75000
        reglages.save(update_fields=['abonnement_mensuel'])
        self.assertEqual(abonnements.tarif_abonnement(), 75000)

    def test_les_mois_courent_depuis_la_creation_et_le_jour_est_ramene(self):
        aujourd_hui = timezone.localdate()
        mois_precedent = aujourd_hui.replace(day=1) - timedelta(days=1)
        structure = Structure.objects.create(nom='Alpha Formation')
        Structure.objects.filter(pk=structure.pk).update(
            created_at=timezone.make_aware(datetime(
                mois_precedent.year, mois_precedent.month,
                mois_precedent.day, 12, 0,
            ))
        )
        structure.refresh_from_db()

        periodes = abonnements.periodes_dues(structure)
        self.assertEqual(len(periodes), 2)
        self.assertEqual(
            periodes[0], (mois_precedent.year, mois_precedent.month))
        self.assertEqual(
            periodes[-1], (aujourd_hui.year, aujourd_hui.month))
        echeance = abonnements.date_echeance(
            structure, aujourd_hui.year, aujourd_hui.month)
        dernier_jour = calendar.monthrange(
            aujourd_hui.year, aujourd_hui.month)[1]
        self.assertEqual(
            echeance.day, min(mois_precedent.day, dernier_jour))
        self.assertFalse(abonnements.periode_facturable(
            structure, mois_precedent.year - 1, mois_precedent.month))


class AbonnementEcranTests(BusinessTestBase):
    def setUp(self):
        super().setUp()
        self.structure_a = Structure.objects.create(nom='Alpha Formation')
        self.structure_b = Structure.objects.create(nom='Bêta Conseil')

    def test_le_paiement_reste_dans_la_structure_choisie_et_un_seul_par_mois(self):
        aujourd_hui = timezone.localdate()
        client = self.client_for(self.super_admin)
        url = reverse(
            'core:dashboard:abonnement-paiement-create',
            args=[self.structure_a.id],
        )
        donnees = {
            'annee': aujourd_hui.year,
            'mois': aujourd_hui.month,
            'montant': 50000,
            'moyen': 'CASH',
            'paye_le': timezone.now().strftime('%Y-%m-%dT%H:%M'),
            'next': reverse('core:dashboard:structures'),
        }
        response = client.post(url, donnees)
        self.assertEqual(response.status_code, 302)
        paiement = SubscriptionPayment.objects.unscoped().get(
            structure=self.structure_a,
            period_year=aujourd_hui.year,
            period_month=aujourd_hui.month,
        )
        self.assertEqual(paiement.structure, self.structure_a)
        self.assertEqual(paiement.recorded_by, self.super_admin)
        self.assertTrue(paiement.reference.startswith('ABO-'))

        # Le doublon est refusé par le formulaire, avant même la contrainte de base.
        response = client.post(url, donnees)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'déjà réglé')
        self.assertEqual(SubscriptionPayment.objects.unscoped().count(), 1)

    def test_les_paiements_sont_isoles_et_le_super_admin_voit_tout(self):
        aujourd_hui = timezone.localdate()
        for structure in (self.structure_a, self.structure_b):
            SubscriptionPayment.objects.create(
                structure=structure,
                period_year=aujourd_hui.year,
                period_month=aujourd_hui.month,
                amount=50000,
                method='CASH',
            )
        with contexte(self.structure_a):
            self.assertEqual(SubscriptionPayment.objects.count(), 1)
            self.assertEqual(
                SubscriptionPayment.objects.first().structure,
                self.structure_a,
            )
        with contexte(self.structure_b):
            self.assertEqual(SubscriptionPayment.objects.count(), 1)
            self.assertEqual(
                SubscriptionPayment.objects.first().structure,
                self.structure_b,
            )
        self.assertEqual(SubscriptionPayment.objects.unscoped().count(), 2)

    def test_les_retards_sont_affiches_au_super_admin_seulement(self):
        aujourd_hui = timezone.localdate()
        mois_precedent = aujourd_hui.replace(day=1) - timedelta(days=1)
        Structure.objects.filter(pk=self.structure_a.pk).update(
            created_at=timezone.make_aware(datetime(
                mois_precedent.year, mois_precedent.month, 5, 12, 0,
            ))
        )
        # Alpha a réglé le mois précédent mais pas le courant : un seul retard.
        SubscriptionPayment.objects.create(
            structure=self.structure_a,
            period_year=mois_precedent.year,
            period_month=mois_precedent.month,
            amount=50000,
            method='CASH',
        )
        # Les autres structures à jour ne doivent pas apparaître en alerte.
        for structure in Structure.objects.exclude(pk=self.structure_a.pk):
            SubscriptionPayment.objects.create(
                structure=structure,
                period_year=aujourd_hui.year,
                period_month=aujourd_hui.month,
                amount=50000,
                method='CASH',
            )
        page = self.client_for(self.super_admin).get(
            reverse('core:dashboard:structures'))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, '1 mois en retard')
        self.assertContains(page, 'Montant dû')
        self.assertContains(page, 'Abonnement à jour')

        tableau = self.client_for(self.super_admin).get(
            reverse('core:dashboard:super-admin-dashboard'))
        self.assertContains(tableau, 'Abonnements en retard')

        self.assertEqual(
            self.client_for(self.admin).get(
                reverse('core:dashboard:structures')).status_code,
            403,
        )

    def test_la_suppression_est_confirmee_et_tracee(self):
        aujourd_hui = timezone.localdate()
        paiement = SubscriptionPayment.objects.create(
            structure=self.structure_a,
            period_year=aujourd_hui.year,
            period_month=aujourd_hui.month,
            amount=50000,
            method='CASH',
        )
        client = self.client_for(self.super_admin)
        url = reverse(
            'core:dashboard:abonnement-paiement-delete',
            args=[paiement.id],
        )
        self.assertEqual(client.get(url).status_code, 200)
        response = client.post(url, {
            'next': reverse('core:dashboard:structures'),
        })
        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            SubscriptionPayment.objects.unscoped().filter(
                pk=paiement.pk).exists()
        )
        self.assertTrue(AuditLog.objects.filter(
            action='ABONNEMENT_PAIEMENT_DELETE',
            entity_type='SubscriptionPayment',
            entity_id=str(paiement.id),
        ).exists())

    def test_un_mois_futur_est_refuse(self):
        aujourd_hui = timezone.localdate()
        client = self.client_for(self.super_admin)
        url = reverse(
            'core:dashboard:abonnement-paiement-create',
            args=[self.structure_a.id],
        )
        response = client.post(url, {
            'annee': aujourd_hui.year + 1,
            'mois': 1,
            'montant': 50000,
            'moyen': 'CASH',
            'paye_le': timezone.now().strftime('%Y-%m-%dT%H:%M'),
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'pas facturable')
        self.assertEqual(SubscriptionPayment.objects.unscoped().count(), 0)
