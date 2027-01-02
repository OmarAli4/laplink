"""The store's warranty and returns policy, as printed on its receipts."""
from django.core import mail
from django.test import override_settings
from django.utils import translation

from shop.models import SubCategory
from shop.seo_content import POLICY, warranty_for

from .test_audit import ShopTestCase


class PolicyTests(ShopTestCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(translation.deactivate)  # the Arabic pages must not change the next test

    def typed(self, name, kind):
        sub, _ = SubCategory.objects.get_or_create(category=self.category, slug=kind, defaults={'name': kind})
        return self.make_product(name, subcategory=sub)

    def test_page_shows_the_whole_policy(self):
        for lang in ('en', 'ar'):
            page = self.client.get(f'/{lang}/returns/')
            for line in POLICY[lang].values():
                self.assertContains(page, line)
        self.assertIn('/ar/returns/', self.client.get('/sitemap.xml').content.decode())

    def test_warranty_matches_the_product(self):
        cases = [
            ('Ugreen 65251 30W USB-C GaN Fast Wall Charger', 'chargers-gan', 'short'),
            ('Anker 310 USB-C Braided Cable 60W', 'cables-adapters', 'short'),
            ('JOYROOM JR-PR1 10000mAh', 'power-banks', 'short'),
            ('Ugreen 35629 Dual USB Fast Car Charger 24W', 'holders-mounts', 'short'),
            ('Ugreen 50307 Cat6 Patch Cable', 'network-adapters', 'short'),
            ('Apple 11-inch iPad A16', 'ipad-devices', 'agent'),
            ('iPad Case', 'ipad-devices', None),
            ('Bluetooth Speaker', 'power-banks', None),
            ('Magnetic Car Phone Holder', 'holders-mounts', None),
            ('TP-Link TL-WN725N USB Adapter', 'network-adapters', None),
            ('JEDEL CP102 Mouse with Braided Cable', 'mice', None),
            ('Bag with USB Charging Port', 'backpacks', None),
            ('HUION HS64 Drawing Tablet', 'drawing-tablets', None),
        ]
        for name, kind, key in cases:
            product = self.typed(name, kind)
            for lang in ('en', 'ar'):
                self.assertEqual(warranty_for(product, lang), POLICY[lang][key] if key else '', name)
                page = self.client.get(f'/{lang}/product/{product.id}/{product.slug}/')
                self.assertContains(page, POLICY[lang]['returns'])
                self.assertEqual(POLICY[lang]['short'] in page.content.decode(), key == 'short', name)

    def test_checkout_and_footer_link_to_it(self):
        self.add()
        self.assertGreaterEqual(self.client.get('/en/orders/create/').content.decode().count('/en/returns/'), 2)

    @override_settings(SITE_URL='https://example.com')
    def test_order_email_links_to_it(self):
        self.add()
        with self.captureOnCommitCallbacks(execute=True):
            self.checkout(email='ali@example.com')
        message = next(m for m in mail.outbox if m.to == ['ali@example.com'])
        self.assertIn('https://example.com/en/returns/', message.body)
        self.assertIn('https://example.com/en/returns/', message.alternatives[0][0])
