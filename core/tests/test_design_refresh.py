"""Le refresh visuel des tableaux de bord reste piloté par les tokens CSS."""

from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class DashboardDesignRefreshTest(SimpleTestCase):
    def lire_css(self, nom):
        return (Path(settings.BASE_DIR) / 'static' / 'css' / nom).read_text(
            encoding='utf-8', errors='replace')

    def test_la_palette_est_bien_anthracite_et_menthe(self):
        source = self.lire_css('input.css')
        self.assertIn('--ua-canvas: #323846;', source)
        self.assertIn('--ua-brand: #48dab6;', source)
        self.assertIn('--ua-hero-from: #159e83;', source)

        compile = self.lire_css('output.css')
        self.assertIn('#323846', compile)
        self.assertIn('#48dab6', compile)

    def test_les_valeurs_historiques_sont_remappees(self):
        source = self.lire_css('input.css')
        self.assertIn('[style*="color:#1e2044"] { color: var(--ua-ink) !important; }',
                      source)
        self.assertIn('.border-\\[\\#e6e7f5\\]', source)

    def test_le_bouton_de_theme_reste_visible_sur_mobile(self):
        compile = self.lire_css('output.css')
        self.assertIn('.ua-theme-toggle{display:inline-grid}', compile)

    def test_le_style_de_connexion_et_le_selecteur_d_espace_sont_compiles(self):
        source = self.lire_css('input.css')
        compile = self.lire_css('output.css')
        for selecteur in ('.ua-login', '.ua-login-submit', '.ua-org-switcher'):
            self.assertIn(selecteur, source)
            self.assertIn(selecteur + '{', compile)


class LoginSproutDesignTest(SimpleTestCase):
    base = Path(settings.BASE_DIR)

    def test_la_connexion_garde_les_champs_metier(self):
        source = (self.base / 'templates' / 'public' / 'login.html').read_text(
            encoding='utf-8')
        self.assertIn('ua-login-visual', source)
        self.assertIn('ua-login-panel', source)
        self.assertIn('{{ form.identifier }}', source)
        self.assertIn('{{ form.password }}', source)
        self.assertIn('data-password-toggle', source)


class MultiWorkspaceDesignTest(SimpleTestCase):
    base = Path(settings.BASE_DIR)

    def test_le_selecteur_d_espace_est_dans_la_coquille(self):
        source = (self.base / 'templates' / 'dashboard' / 'base_dashboard.html').read_text(
            encoding='utf-8')
        self.assertIn('ua-org-switcher', source)
        self.assertIn('{% icon "chevron-down" css="ua-org-chevron" %}', source)
        self.assertIn('{{ plateforme.nom }}', source)


class SidebarThemeDesignTest(SimpleTestCase):
    base = Path(settings.BASE_DIR)

    def test_la_sidebar_suit_le_theme_clair_et_sombre(self):
        source = (self.base / 'static' / 'css' / 'input.css').read_text(
            encoding='utf-8')
        self.assertIn('background: var(--ua-side-bg);', source)
        clair, sombre = source.split('html[data-theme="dark"] {', 1)
        self.assertIn('--ua-side-bg:', clair)
        self.assertIn('#ffffff 0%, #f4faf8 100%', clair)
        self.assertIn('--ua-side-ink: #1f2b30;', clair)
        self.assertIn('#222c33 0%, #1b242a 100%', sombre)
        self.assertIn('--ua-side-ink: #eef6f3;', sombre)

        compile = (self.base / 'static' / 'css' / 'output.css').read_text(
            encoding='utf-8', errors='replace')
        self.assertIn('.ua-sidebar{', compile)
        self.assertIn('--ua-side-bg:', compile)
        self.assertIn('#f4faf8', compile)
        self.assertIn('#1b242a', compile)

    def test_le_lien_actif_garde_l_indicateur_menthe_dans_les_deux_themes(self):
        source = (self.base / 'static' / 'css' / 'input.css').read_text(
            encoding='utf-8')
        self.assertIn('.ua-nav-link.is-active::before', source)
        self.assertIn('background: var(--ua-side-accent);', source)
        self.assertIn('background: var(--ua-side-accent-soft);', source)
        self.assertIn('--ua-side-accent: #0f9d8b;', source)
        self.assertIn('--ua-side-accent: #48dab6;', source)

        compile = (self.base / 'static' / 'css' / 'output.css').read_text(
            encoding='utf-8', errors='replace').replace('::before', ':before')
        self.assertIn('.ua-nav-link.is-active:before', compile)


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


class MessagerieStyleTest(SimpleTestCase):
    base = Path(settings.BASE_DIR)

    def test_la_palette_ardoise_et_le_rail_bleu_sont_compiles(self):
        source = (self.base / 'static' / 'css' / 'input.css').read_text(
            encoding='utf-8')
        clair, sombre = source.split('html[data-theme="dark"] {', 1)
        self.assertIn('--ua-chat-rail: #456198;', clair)
        self.assertIn('--ua-chat-canvas: #e9edf4;', clair)
        self.assertIn('--ua-chat-rail: #8da2ba;', sombre)
        self.assertIn('--ua-chat-canvas: #242c36;', sombre)

        compile = (self.base / 'static' / 'css' / 'output.css').read_text(
            encoding='utf-8', errors='replace').replace('::before', ':before')
        self.assertIn('.ua-chat-espace:before', compile)
        self.assertIn('#e9edf4', compile)
        self.assertIn('#456198', compile)

    def test_les_deux_panneaux_et_les_groupes_sont_dans_les_gabarits(self):
        for nom in ('liste.html', 'fil.html'):
            source = (self.base / 'templates' / 'dashboard' / 'messagerie'
                      / nom).read_text(encoding='utf-8')
            self.assertIn('ua-chat-espace', source)
            self.assertIn('ua-chat-liste', source)
            self.assertIn('dashboard/messagerie/_fils.html', source)

        groupe = (self.base / 'templates' / 'dashboard' / 'messagerie'
                  / '_fils.html').read_text(encoding='utf-8')
        self.assertIn('{% translate "Non lus" %}', groupe)
        self.assertIn('{% translate "Toutes les conversations" %}', groupe)

    def test_les_cartes_de_contact_gardent_trois_colonnes(self):
        liste = (self.base / 'templates' / 'dashboard' / 'messagerie'
                 / 'liste.html').read_text(encoding='utf-8')
        self.assertLess(liste.index('ua-chat-recherche'),
                        liste.index('ua-chat-espace'))
        self.assertIn('lg:grid-cols-3', liste)
        self.assertIn('ua-chat-contact-nom', liste)

        source = (self.base / 'static' / 'css' / 'input.css').read_text(
            encoding='utf-8')
        self.assertIn('.ua-chat-contact-nom {', source)
        self.assertIn('white-space: normal;', source)

        compile = (self.base / 'static' / 'css' / 'output.css').read_text(
            encoding='utf-8', errors='replace')
        self.assertIn('.ua-chat-contact-nom', compile)
        self.assertIn('.lg\\:grid-cols-3', compile)
