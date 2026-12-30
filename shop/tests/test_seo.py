"""SEO rules: indexing, canonicals, hreflang, sitemap, redirects, 404s and structured data."""
import json
import re
from decimal import Decimal
from io import StringIO
from unittest.mock import patch
from xml.etree import ElementTree

from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.test import TestCase, override_settings

from shop.models import Brand, Category, Product, Review, SubCategory

SITE = 'https://shop.example'
BRANCH = {
    'slug': 'test-mall', 'name': {'en': 'Test Mall', 'ar': 'مول تجريبي'},
    'street': {'en': '1 Test St', 'ar': '1 شارع تجريبي'}, 'area': {'en': 'New Cairo', 'ar': 'القاهرة الجديدة'},
    'governorate': {'en': 'Cairo', 'ar': 'القاهرة'}, 'phone': '+201000000000',
    'hours': [(['Saturday', 'Sunday'], '10:00', '22:00')], 'maps_url': 'https://maps.example/x',
}


@override_settings(SITE_URL=SITE, SEARCH_AUTO_INDEX_ON_SAVE=False)
class SeoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name='Mobile Gear', name_ar='موبايل', slug='mobile-accessories')
        Category.objects.create(name='iPad & Apple', slug='APPLE')
        cls.sub = SubCategory.objects.create(category=cls.category, name='Power Banks', name_ar='باور بانك', slug='power-banks')
        SubCategory.objects.create(category=cls.category, name='Chargers', slug='chargers-gan')
        cls.brand = Brand.objects.create(name='Anker', slug='anker')
        cls.small = Brand.objects.create(name='Tiny', slug='tiny')
        for i in range(13):
            Product.objects.create(category=cls.category, subcategory=cls.sub, brand=cls.brand, name=f'Anker Bank {i}',
                                   slug=f'anker-bank-{i}', price=Decimal('1499.50'), stock_quantity=3, description='A power bank.')
        cls.product = Product.objects.create(category=cls.category, subcategory=cls.sub, brand=cls.small, name='Tiny </script> 10K',
                                             name_ar='تايني 10', slug='tiny-10k', price=Decimal('900'), description_ar='وصف عربي')

    def page(self, url, status=200):
        response = self.client.get(url)
        self.assertEqual(response.status_code, status, url)
        return response, response.content.decode()

    def ld(self, html):
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
        return {b['@type']: b for b in blocks}

    def test_indexable_pages_have_canonical_hreflang_and_one_h1(self):
        for path in ['', 'catalog/', 'catalog/mobile-accessories/', 'catalog/mobile-accessories/power-banks/',
                     'brand/anker/', f'product/{self.product.id}/tiny-10k/', 'about/', 'shipping/']:
            for lang in ('en', 'ar'):
                response, html = self.page(f'/{lang}/{path}')
                self.assertIn(f'<link rel="canonical" href="{SITE}/{lang}/{path}">', html)
                self.assertIn(f'hreflang="en" href="{SITE}/en/{path}"', html)
                self.assertIn(f'hreflang="ar" href="{SITE}/ar/{path}"', html)
                self.assertIn(f'hreflang="x-default" href="{SITE}/{path}"', html)
                self.assertEqual(html.count('<h1'), 1, path)
                self.assertNotIn('noindex', html)
                self.assertNotIn('X-Robots-Tag', response)
                self.assertRegex(html, r'<meta name="description" content="[^"]{50,}"')
                other = 'ar' if lang == 'en' else 'en'
                self.assertIn(f'<a href="/{other}/{path}" hreflang="{other}"', html)

    def test_x_default_url_redirects_to_a_language(self):
        self.assertRedirects(self.client.get('/catalog/', headers={'accept-language': 'ar'}), '/ar/catalog/')

    def test_paginated_page_has_its_own_canonical(self):
        _, html = self.page('/en/brand/anker/?page=2')
        self.assertIn(f'<link rel="canonical" href="{SITE}/en/brand/anker/?page=2">', html)
        self.assertIn('Page 2', html)
        _, html = self.page('/en/brand/anker/?utm_source=x')
        self.assertIn(f'<link rel="canonical" href="{SITE}/en/brand/anker/">', html)

    def test_private_and_filtered_pages_are_noindex(self):
        for url in ['/en/cart/', '/en/login/', '/en/register/', '/en/battle/', '/en/catalog/?sort=price_asc', '/en/catalog/?q=anker',
                    '/en/catalog/mobile-accessories/power-banks/?in_stock=true', '/en/brand/tiny/',
                    '/en/catalog/mobile-accessories/chargers-gan/', '/en/catalog/APPLE/']:
            response, html = self.page(url)
            self.assertIn('<meta name="robots" content="noindex">', html, url)
            self.assertEqual(response['X-Robots-Tag'], 'noindex', url)
            self.assertNotIn('rel="canonical"', html, url)
        self.assertEqual(self.client.get(f'/en/recommender/{self.product.id}/')['X-Robots-Tag'], 'noindex')

    def test_missing_pages_are_404(self):
        for url in ['/en/catalog/anything/', '/en/catalog/mob/', '/en/catalog/1/', '/en/catalog/mobile-accessories/nope/',
                    '/en/brand/nope/', '/en/catalog/?page=999', '/en/catalog/?page=abc', '/en/preview-404/', '/en/shops/nope/']:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_old_urls_redirect_once_to_the_real_page(self):
        base = '/en/catalog/mobile-accessories/'
        for old, new in [
            ('/en/catalog/mobile/', base), ('/en/catalog/chargers/?page=2', f'{base}?page=2'),
            ('/en/catalog/apple/', '/en/catalog/APPLE/'), ('/en/catalog/MOBILE-accessories/', base),
            (f'{base}?subcategory=power-banks', f'{base}power-banks/'),
            ('/en/catalog/mobile/?subcategory=power-banks&sort=newest', f'{base}power-banks/?sort=newest'),
            ('/en/catalog/?subcategory=power-banks', f'{base}power-banks/'),
            ('/en/catalog/?category=mobile', base), ('/en/catalog/mobile/power-banks/', f'{base}power-banks/'),
            ('/en/catalog/?q=&min_price=&brand=anker', '/en/brand/anker/'),
        ]:
            self.assertRedirects(self.client.get(old), new, status_code=301, msg_prefix=old)

    def test_known_but_empty_sections_redirect_temporarily(self):
        self.assertRedirects(self.client.get('/en/catalog/bags/'), '/en/catalog/')
        self.assertRedirects(self.client.get('/en/catalog/mobile-accessories/holders-mounts/'), '/en/catalog/mobile-accessories/')

    def test_filters_still_work(self):
        self.assertEqual(self.page('/en/catalog/?brand=anker&brand=tiny')[0].context['products'].paginator.count, 14)
        self.assertEqual(self.page('/en/catalog/?brand=anker&max_price=1000')[0].context['products'].paginator.count, 0)
        self.assertEqual(self.page('/en/catalog/mobile-accessories/?subcategory=power-banks,chargers-gan')[0].context['products'].paginator.count, 14)
        _, html = self.page('/en/catalog/?brand=anker&brand=tiny')
        self.assertIn('?brand=anker&amp;brand=tiny&amp;page=2', html)

    def test_sitemap_lists_only_indexable_urls_that_work(self):
        response = self.client.get('/sitemap.xml')
        urls = [e.text for e in ElementTree.fromstring(response.content).iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertIn(f'{SITE}/ar/catalog/mobile-accessories/power-banks/', urls)
        self.assertIn(f'{SITE}/en/brand/anker/', urls)
        for bad in ('tiny/', 'APPLE', 'chargers-gan', 'cart', 'privacy'):
            self.assertFalse([u for u in urls if u.endswith(bad) or f'/{bad}/' in u], bad)
        for url in urls:
            _, html = self.page(url.removeprefix(SITE))
            self.assertIn(f'<link rel="canonical" href="{url}">', html)

    def test_robots_txt(self):
        response, text = self.page('/robots.txt')
        self.assertTrue(response['Content-Type'].startswith('text/plain'))
        self.assertIn(f'Sitemap: {SITE}/sitemap.xml', text)
        for allowed in ('cart', 'login', 'recommender'):  # Google must crawl these to see noindex
            self.assertNotIn(allowed, text)

    def test_product_structured_data_matches_the_page(self):
        url = f'/en/product/{self.product.id}/tiny-10k/'
        _, html = self.page(url)
        data = self.ld(html)
        self.assertEqual(data['Product']['name'], 'Tiny </script> 10K')
        self.assertEqual(data['Product']['offers']['price'], '900.00')
        self.assertEqual(data['Product']['offers']['priceCurrency'], 'EGP')
        self.assertEqual(data['Product']['offers']['availability'], 'https://schema.org/OutOfStock')
        self.assertNotIn('aggregateRating', data['Product'])
        self.assertNotIn('image', data['Product'])
        self.assertEqual(data['BreadcrumbList']['itemListElement'][-1]['item'], SITE + url)

        user = User.objects.create_user('buyer', password='x')
        Review.objects.create(product=self.product, user=user, rating=4)
        rating = self.ld(self.page(url)[1])['Product']['aggregateRating']
        self.assertEqual((rating['ratingValue'], rating['reviewCount']), ('4.0', 1))

    def test_arabic_product_text_with_english_fallback(self):
        _, html = self.page(f'/ar/product/{self.product.id}/tiny-10k/')
        self.assertIn('سعر تايني 10 في مصر', html)
        self.assertIn('وصف عربي', html)
        other = Product.objects.get(slug='anker-bank-1')
        self.assertIn('A power bank.', self.page(f'/ar/product/{other.id}/anker-bank-1/')[1])

    def test_product_image_and_related_links_are_in_the_html(self):
        product = Product.objects.get(slug='anker-bank-2')
        Product.objects.filter(pk=product.pk).update(image='products/x.webp')
        _, html = self.page(f'/en/product/{product.id}/anker-bank-2/')
        self.assertIn('<img src="/media/products/x.webp" :src="mainImage"', html)
        self.assertIn('/en/product/', html.split('Related products')[1])
        self.assertEqual(self.ld(html)['Product']['image'], [f'{SITE}/media/products/x.webp'])

    def test_page_views_do_not_write_sessions(self):
        for url in ['/en/', '/en/catalog/', '/en/cart/', f'/en/product/{self.product.id}/tiny-10k/']:
            self.page(url)
        self.assertEqual(Session.objects.count(), 0)

    def test_cart_add_update_remove(self):
        product = Product.objects.get(slug='anker-bank-1')
        self.client.post(f'/en/cart/add/{product.id}/', {'quantity': 2, 'override': 'False'})
        self.assertContains(self.client.get('/en/cart/'), 'Anker Bank 1')
        self.assertEqual(self.client.session['cart'][str(product.id)]['quantity'], 2)
        self.client.post(f'/en/cart/remove/{product.id}/')
        self.assertEqual(self.client.session['cart'], {})

    def test_legal_drafts_are_hidden_live_until_approved(self):
        self.assertEqual(self.client.get('/en/privacy/').status_code, 404)  # tests run with DEBUG=False
        self.assertNotIn('/en/terms/', self.page('/en/')[1])
        with override_settings(LEGAL_PAGES_APPROVED=True):
            self.assertIn('/en/terms/', self.page('/en/')[1])
            self.assertIn('rel="canonical"', self.page('/ar/privacy/')[1])

    def test_branch_page(self):
        with patch('shop.views.BRANCHES', [BRANCH]):
            for lang in ('en', 'ar'):
                data = self.ld(self.page(f'/{lang}/shops/test-mall/')[1])['ElectronicsStore']
                self.assertEqual(data['name'], f"Lap Link – {BRANCH['name'][lang]}")
                self.assertIn(BRANCH['street'][lang], data['address']['streetAddress'])
                self.assertEqual(data['telephone'], BRANCH['phone'])

    def test_apply_seo_text_fills_only_empty_fields(self):
        product = Product.objects.create(pk=205, category=self.category, name='Logitech Wireless Mouse M185', slug='m185',
                                         price=1, description='Keep me')
        wrong = Product.objects.create(pk=206, category=self.category, name='Something else', slug='other', price=1)
        call_command('apply_seo_text', stdout=StringIO())
        product.refresh_from_db()
        self.assertEqual(product.name_ar, '')  # preview only
        call_command('apply_seo_text', '--apply', stdout=StringIO())
        product.refresh_from_db(), wrong.refresh_from_db()
        self.assertEqual(product.description, 'Keep me')
        self.assertIn('M185', product.name_ar)
        self.assertEqual((product.name, product.slug, wrong.name_ar), ('Logitech Wireless Mouse M185', 'm185', ''))

    def test_deploy_classifier_does_not_guess(self):
        speaker = Product.objects.create(category=self.category, name='Anker Soundcore Speaker', slug='speaker', price=1)
        cable = Product.objects.create(category=self.category, name='Mcdodo CA-564 60W Type-C to Type-C Cable1M', slug='cable', price=1)
        call_command('seed_subcategories', stdout=StringIO())
        speaker.refresh_from_db(), cable.refresh_from_db()
        self.assertIsNone(speaker.subcategory)
        self.assertEqual(cable.subcategory.slug, 'cables-adapters')
