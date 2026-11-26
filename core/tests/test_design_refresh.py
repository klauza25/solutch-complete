"""Le refresh visuel des tableaux de bord reste piloté par les tokens CSS."""

from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class DashboardDesignRefreshTest(SimpleTestCase):
    def lire_css(self, nom):
        return (Path(settings.BASE_DIR) / 'static' / 'css' / nom).read_text(
            encoding='utf-8', errors='replace')

    def test_la_palette_est_bien_lavande_et_indigo(self):
        source = self.lire_css('input.css')
        self.assertIn('--ua-canvas: #d9d9fb;', source)
        self.assertIn('--ua-brand: #5067eb;', source)
        self.assertIn('--ua-hero-from: #5067eb;', source)

        compile = self.lire_css('output.css')
        self.assertIn('#d9d9fb', compile)
        self.assertIn('#5067eb', compile)

    def test_les_valeurs_historiques_sont_remappees(self):
        source = self.lire_css('input.css')
        self.assertIn('[style*="color:#1e2044"] { color: var(--ua-ink) !important; }',
                      source)
        self.assertIn('.border-\\[\\#e6e7f5\\]', source)

    def test_le_bouton_de_theme_reste_visible_sur_mobile(self):
        compile = self.lire_css('output.css')
        self.assertIn('.ua-theme-toggle{display:inline-grid}', compile)


class RebrandSolutechTest(SimpleTestCase):
    base = Path(settings.BASE_DIR)

    def test_aucune_ancienne_marque_dans_les_gabarits(self):
        for chemin in (self.base / 'templates').rglob('*.html'):
            contenu = chemin.read_text(encoding='utf-8', errors='replace')
            self.assertNotIn('Univers Academy', contenu, chemin)
            self.assertNotIn('Universe Academy', contenu, chemin)

    def test_le_nom_par_defaut_est_solutech(self):
        from core.models import PlatformSetting
        self.assertEqual(PlatformSetting._meta.get_field('nom').default, 'Solutech')

    def test_les_assets_portent_le_nouveau_monogramme(self):
        logo = (self.base / 'static' / 'img' / 'logo-solutech.svg').read_text(
            encoding='utf-8')
        favicon = (self.base / 'static' / 'img' / 'favicon.svg').read_text(
            encoding='utf-8')
        self.assertIn('>S</text>', logo)
        self.assertIn('>S</text>', favicon)
        self.assertNotIn('UA', favicon)
