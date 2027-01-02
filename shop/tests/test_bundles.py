"""Tests for the Bundles feature: models, seeding, pages, SEO, search, cart/checkout, and admin."""
from decimal import Decimal
from io import StringIO
from xml.etree import ElementTree

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import translation

from orders.models import Order, OrderItem
from shop.models import BundleItem, Category, Product
from shop.search import search as smart_search
from shop.search.indexer import build_search_text, build_source

SITE = 'https://shop.example'


@override_settings(SITE_URL=SITE, SEARCH_AUTO_INDEX_ON_SAVE=False)
class BundleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_bundles', stdout=StringIO())
        cls.plokama = Product.objects.get(slug='ring-plokama-r45-tripod-plokama-bundle')
        cls.surface = Product.objects.get(slug='microsoft-surface-pro-6-bundle')

    def tearDown(self):
        # Reset thread-local language so /ar/ requests never leak into later test modules.
        translation.activate('en')
        super().tearDown()

    def test_seed_bundles_creates_expected_offers_and_is_idempotent(self):
        self.assertEqual(self.plokama.price, Decimal('1250.00'))
        self.assertEqual(self.plokama.compare_at_price, Decimal('1650.00'))
        self.assertTrue(self.plokama.is_bundle)
        self.assertEqual(self.plokama.bundle_items.count(), 2)
        self.assertTrue(self.plokama.has_compare_discount)
        self.assertEqual(self.plokama.bundle_savings, Decimal('400.00'))
        self.assertEqual(self.plokama.compare_discount_percentage, 24)
        self.assertEqual(self.plokama.formatted_compare_at_price, '1,650')
        self.assertEqual(self.plokama.formatted_bundle_savings, '400')

        self.assertEqual(self.surface.price, Decimal('15000.00'))
        self.assertIsNone(self.surface.compare_at_price)
        self.assertFalse(self.surface.has_compare_discount)
        self.assertEqual(self.surface.bundle_savings, Decimal('0'))
        self.assertEqual(self.surface.bundle_items.count(), 4)

        # Owner edits a price; re-running seed_bundles must NOT overwrite it.
        self.plokama.price = Decimal('1199.00')
        self.plokama.save(update_fields=['price'])
        call_command('seed_bundles', stdout=StringIO())
        self.plokama.refresh_from_db()
        self.assertEqual(self.plokama.price, Decimal('1199.00'))
        self.assertEqual(self.plokama.bundle_items.count(), 2)

    def test_bundle_item_display_name_and_validation(self):
        item = BundleItem(bundle=self.plokama, item_name='English Item', item_name_ar='عنصر عربي', quantity=2)
        with translation.override('en'):
            self.assertEqual(item.display_name, 'English Item')
        with translation.override('ar'):
            self.assertEqual(item.display_name, 'عنصر عربي')
        self.assertEqual(str(item), '2x English Item')

        # Neither product nor names -> invalid
        empty = BundleItem(bundle=self.plokama)
        with self.assertRaises(ValidationError):
            empty.clean()

        # Self-reference -> invalid
        self_ref = BundleItem(bundle=self.plokama, product=self.plokama)
        with self.assertRaises(ValidationError):
            self_ref.clean()

    def test_bundles_page_seo_and_sitemap(self):
        for lang in ('en', 'ar'):
            response = self.client.get(f'/{lang}/bundles/')
            self.assertEqual(response.status_code, 200)
            html = response.content.decode()
            self.assertIn(f'<link rel="canonical" href="{SITE}/{lang}/bundles/">', html)
            self.assertIn(f'hreflang="en" href="{SITE}/en/bundles/"', html)
            self.assertIn(f'hreflang="ar" href="{SITE}/ar/bundles/"', html)
            self.assertEqual(html.count('<h1'), 1)
            self.assertIn('Plokama', html)
            self.assertIn('Surface Pro 6', html)
            self.assertIn('1,250', html)
            self.assertIn('1,650', html)
            self.assertIn('400', html)

        sitemap = self.client.get('/sitemap.xml')
        urls = [e.text for e in ElementTree.fromstring(sitemap.content).iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        self.assertIn(f'{SITE}/en/bundles/', urls)
        self.assertIn(f'{SITE}/ar/bundles/', urls)

    def test_home_shows_bundles_section(self):
        for lang, marker in (('en', 'Bundles & Value Packs'), ('ar', 'الباقات وعروض التوفير')):
            html = self.client.get(f'/{lang}/').content.decode()
            self.assertIn('id="bundles"', html)
            self.assertIn(marker, html)
            self.assertIn(f'/{lang}/bundles/', html)

    def test_bundle_detail_shows_contents_and_linked_product(self):
        cat = Category.objects.get(slug='bundles')
        linked = Product.objects.create(
            category=cat, name='Wireless Mouse X', name_ar='ماوس لاسلكي X',
            slug='wireless-mouse-x', price=Decimal('350.00'), stock_quantity=4,
        )
        BundleItem.objects.create(bundle=self.plokama, product=linked, item_name='Bonus Mouse', quantity=1, order=9)

        en_html = self.client.get(self.plokama.get_absolute_url()).content.decode()
        self.assertIn("What's in this Bundle", en_html)
        self.assertIn('Ring Plokama R45', en_html)
        self.assertIn('Tripod Plokama', en_html)
        self.assertIn(linked.get_absolute_url(), en_html)

        with translation.override('ar'):
            ar_html = self.client.get(f'/ar/product/{self.plokama.id}/{self.plokama.slug}/').content.decode()
        self.assertIn('محتويات الباقة', ar_html)
        self.assertIn('رينج لايت Plokama R45', ar_html)

    def test_bundle_cart_and_checkout_end_to_end(self):
        start_stock = self.plokama.stock_quantity
        self.client.post(f'/en/cart/add/{self.plokama.id}/', {'quantity': 1, 'override': 'False'})
        self.assertContains(self.client.get('/en/cart/'), 'Plokama Ring Light R45')
        response = self.client.post('/en/orders/create/', {
            'first_name': 'Omar Test',
            'phone': '01012345678',
            'city': 'القاهرة - Cairo',
            'address': 'Heliopolis',
            'payment_method': 'cod',
        })
        self.assertEqual(response.status_code, 302)
        order = Order.objects.get()
        item = OrderItem.objects.get(order=order)
        self.assertEqual(item.product_id, self.plokama.id)
        self.assertEqual(item.price, Decimal('1250.00'))
        self.plokama.refresh_from_db()
        self.assertEqual(self.plokama.stock_quantity, start_stock - 1)

    def test_bundle_admin_pages_load_for_superuser(self):
        admin_user = User.objects.create_superuser('bundleadmin', 'ba@example.com', 'pw123456')
        self.client.force_login(admin_user)
        self.assertEqual(self.client.get('/manage_store/shop/bundle/').status_code, 200)
        self.assertEqual(self.client.get('/manage_store/shop/bundle/add/').status_code, 200)
        self.assertEqual(self.client.get(f'/manage_store/shop/bundle/{self.plokama.id}/change/').status_code, 200)

    def test_search_indexes_and_finds_bundle_items(self):
        for bundle in (self.plokama, self.surface):
            text = build_search_text(build_source(bundle))
            Product.objects.filter(pk=bundle.pk).update(search_text=text)

        self.assertIn(self.plokama.id, smart_search('Plokama').ids)
        self.assertIn(self.surface.id, smart_search('Surface Pro 6').ids)
        self.assertIn(self.plokama.id, smart_search('باقة').ids)
