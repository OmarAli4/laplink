"""One test per bug from the December 2026 audit. The finding ID is in each docstring."""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from coupons.models import Coupon
from emails.models import EmailLog
from emails.services import _deliver
from inventory.models import InventoryLog
from marketing.models import FlashSale
from orders.models import Order, OrderItem, ReturnRequest
from shop.branches import BRANCHES
from shop.models import Brand, Category, Product, Review, Wishlist

HX = {'HTTP_HX_REQUEST': 'true'}


def png():
    out = io.BytesIO()
    Image.new('RGB', (40, 40), 'red').save(out, 'PNG')
    return out.getvalue()


@override_settings(SEARCH_AUTO_INDEX_ON_SAVE=False)
class ShopTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(name='Chargers', name_ar='شواحن', slug='chargers-cat')
        self.product = self.make_product('Anker Charger', '109.99')
        self.now = timezone.now()

    def make_product(self, name, price='100', stock=50, **kwargs):
        kwargs.setdefault('category', self.category)
        return Product.objects.create(name=name, slug=name.lower().replace(' ', '-'), price=Decimal(price),
                                      stock_quantity=stock, **kwargs)

    def make_coupon(self, code='SAVE', discount=15, **kwargs):
        return Coupon.objects.create(code=code, discount=discount, valid_from=self.now - timedelta(days=1),
                                     valid_to=self.now + timedelta(days=1), **kwargs)

    def add(self, product=None, quantity=1, lang='en', **kwargs):
        product = product or self.product
        return self.client.post(f'/{lang}/cart/add/{product.id}/', {'quantity': quantity, 'override': False}, **kwargs)

    def order_data(self, **kwargs):
        return {'first_name': 'Ali Hassan', 'phone': '01012345678', 'city': 'القاهرة - Cairo', 'address': 'Nasr City',
                'payment_method': 'cod', **kwargs}

    def checkout(self, **kwargs):
        return self.client.post('/en/orders/create/', self.order_data(**kwargs))

    def make_order(self, status='pending', user=None, **kwargs):
        order = Order.objects.create(first_name='Ali', phone='01012345678', city='Cairo', address='x', user=user, **kwargs)
        OrderItem.objects.create(order=order, product=self.product, price=self.product.price, quantity=1)
        InventoryLog.objects.create(product=self.product, quantity_change=-1, reason='sale', note=f'Order #{order.id}')
        Product.objects.filter(id=self.product.id).update(stock_quantity=49)
        if status != 'pending':
            Order.objects.filter(id=order.id).update(status=status)
            order.refresh_from_db()
        return order

    def stock(self):
        self.product.refresh_from_db()
        return self.product.stock_quantity

    def as_admin(self):
        self.client.force_login(User.objects.create_superuser('boss', 'boss@example.com', 'pw'))


class DeployTests(ShopTestCase):
    def test_start_command(self):
        """OPS-01, OPS-03: no data-changing scripts, same command in both files, health check on."""
        railway = json.loads((Path(settings.BASE_DIR) / 'railway.json').read_text())['deploy']
        procfile = (Path(settings.BASE_DIR) / 'Procfile').read_text().strip().removeprefix('web: ')
        self.assertEqual(railway['startCommand'], procfile)
        for script in ('seed_subcategories', 'apply_', 'clean_dummy_data', 'reindex'):
            self.assertNotIn(script, procfile)
        self.assertEqual(railway['healthcheckPath'], '/healthz')
        self.assertEqual(self.client.get('/healthz').status_code, 200)

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_health_check_without_https(self):
        self.assertEqual(self.client.get('/healthz').status_code, 200)

    def test_smart_prices_keep_owner_prices(self):
        """OPS-01: a price the owner changed is never overwritten."""
        data = json.loads((Path(settings.BASE_DIR) / 'shop/fixtures/smart_prices_dataset.json').read_text(encoding='utf-8'))
        row = data[0]
        product = Product.objects.create(
            id=row['id'], name=row['name'][:190], slug='owner-price', category=self.category, price=Decimal('777.77'), stock_quantity=5)
        with tempfile.TemporaryDirectory() as folder, override_settings(BACKUP_DIR=Path(folder)):
            call_command('apply_smart_prices', stdout=io.StringIO())
        product.refresh_from_db()
        self.assertEqual(product.price, Decimal('777.77'))

    def run_settings(self, **env):
        clean = {k: v for k, v in os.environ.items() if k not in (
            'SECRET_KEY', 'DEBUG', 'ALLOWED_HOSTS', 'DATABASE_URL', 'RAILWAY_PUBLIC_DOMAIN', 'DJANGO_SETTINGS_MODULE')}
        code = ('import dotenv; dotenv.load_dotenv = lambda *a, **k: None\n'
                'from myshop import settings as s; print(s.DEBUG, s.ALLOWED_HOSTS, s.SITE_URL)')
        return subprocess.run([sys.executable, '-c', code], cwd=settings.BASE_DIR, capture_output=True, text=True,
                              env={**clean, 'RAILWAY_ENVIRONMENT': 'production', **env})

    def test_refuses_unsafe_production(self):
        """SEC-04"""
        self.assertIn('SECRET_KEY', self.run_settings().stderr)
        self.assertIn('DEBUG', self.run_settings(SECRET_KEY='x', DEBUG='True', ALLOWED_HOSTS='a.example').stderr)
        self.assertIn('ALLOWED_HOSTS', self.run_settings(SECRET_KEY='x').stderr)
        good = self.run_settings(SECRET_KEY='x', RAILWAY_PUBLIC_DOMAIN='shop.example')
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn("False ['shop.example', 'healthcheck.railway.app'] https://shop.example", good.stdout)


class PrivateFileTests(ShopTestCase):
    def test_only_shop_images_are_public(self):
        """SEC-01, SEC-02, PERF-02"""
        with tempfile.TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            for name in ('db.sqlite3', 'backups/prices.csv', 'orders/payment_proofs/2026/12/26/receipt.webp', 'products/a.webp'):
                path = Path(folder) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'data')
            for url in ('db.sqlite3', 'backups/prices.csv', 'orders/payment_proofs/2026/12/26/receipt.webp',
                        'products/../db.sqlite3', 'products/%2e%2e/db.sqlite3', 'products//../db.sqlite3'):
                self.assertEqual(self.client.get(f'/media/{url}').status_code, 404, url)
            image = self.client.get('/media/products/a.webp')
            self.assertEqual(image.status_code, 200)
            self.assertIn('max-age=2592000', image['Cache-Control'])

    def test_receipt_is_renamed_and_staff_only(self):
        """SEC-02"""
        with tempfile.TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            self.add()
            self.checkout(payment_method='instapay', payment_proof=SimpleUploadedFile('ahmed-receipt.png', png(), 'image/png'))
            order = Order.objects.get()
            self.assertRegex(order.payment_proof.name, r'/[0-9a-f]{32}\.webp$')
            url = f'/manage_store/orders/order/{order.id}/receipt/'
            self.assertEqual(self.client.get(url).status_code, 302)
            self.as_admin()
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertGreater(len(b''.join(response.streaming_content)), 10)
            page = self.client.get(f'/manage_store/orders/order/{order.id}/change/').content.decode()
            self.assertIn(url, page)
            self.assertNotIn('/media/orders/', page)


class LimitTests(ShopTestCase):
    def test_login_limit(self):
        """SEC-05: the sixth wrong password in a row is refused, on both logins."""
        User.objects.create_superuser('sara', 's@example.com', 'right-pass-1')
        for url in ('/en/login/', '/manage_store/login/'):
            cache.clear()
            for _ in range(5):
                self.assertEqual(self.client.post(url, {'username': 'sara', 'password': 'no'}).status_code, 200)
            self.assertEqual(self.client.post(url, {'username': 'Sara', 'password': 'right-pass-1'}).status_code, 429)
            cache.clear()  # the window is over
            self.assertEqual(self.client.post(url, {'username': 'sara', 'password': 'right-pass-1'}).status_code, 302)
            self.client.logout()

    def test_ai_limit_ignores_forged_header(self):
        """SEC-07"""
        with patch('shop.ai_service.ask_ai_tech_finder', return_value={'success': False, 'error': 'x'}):
            codes = [self.client.post('/en/tech-finder/chat/', {'prompt': 'x'}, HTTP_X_FORWARDED_FOR=f'1.1.1.{i}',
                                      HTTP_X_REAL_IP=f'2.2.2.{i}').status_code for i in range(16)]
        self.assertEqual(codes[14:], [400, 429])
        self.assertEqual(self.client.get('/en/battle/ai-verdict/').status_code, 405)

    def test_ai_gives_up_in_time(self):
        """OPS-02: two slow models can't use more than the time budget."""
        from shop import ai_service
        clock, waits = [0.0], []

        def slow(req, timeout):
            waits.append(timeout)
            clock[0] += timeout
            raise TimeoutError

        with patch.dict(os.environ, {'GEMINI_API_KEY': 'k'}), patch.object(ai_service.time, 'monotonic', lambda: clock[0]), \
                patch.object(ai_service.urllib.request, 'urlopen', slow):
            result = ai_service.ask_ai_tech_finder('charger')
        self.assertLessEqual(sum(waits), ai_service.AI_SECONDS)
        self.assertFalse(result['is_ai'])
        self.assertNotIn('GEMINI', str(result))

    def test_missing_ai_key(self):
        """CODE-05: no setup details for shoppers, and the AI buttons are hidden."""
        from shop.ai_service import ask_ai_tech_finder
        with patch.dict(os.environ, {'GEMINI_API_KEY': ''}):
            self.assertNotIn('GEMINI', str(ask_ai_tech_finder('charger')).upper())
            self.assertNotIn('open-tech-finder', self.client.get('/en/').content.decode())
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'k'}):
            self.assertIn('open-tech-finder', self.client.get('/en/').content.decode())

    def test_tracking(self):
        """SEC-06, FUNC-24"""
        order = self.make_order(status='shipped', shipping_provider='Bosta', tracking_number='TN77')
        url = f'/en/orders/track/{order.id}/'
        self.assertNotContains(self.client.get(f'{url}?phone=01012345678'), 'TN77')
        self.assertNotContains(self.client.post(url, {'phone': '5678'}), 'TN77')

        def reply(number):
            text = self.client.post('/en/orders/track/', {'order_id': number, 'phone': '01099999999'}).content.decode()
            return re.sub(r'value="[^"]*"|[A-Za-z0-9]{64}', '', text)
        self.assertEqual(reply(order.id), reply(999999))  # wrong phone and missing order look the same

        response = self.client.post('/en/orders/track/', {'order_id': order.id, 'phone': '+20 10 1234 5678'}, follow=True)
        self.assertContains(response, 'TN77')
        self.assertContains(response, 'Bosta')

    def test_tracking_limit(self):
        order = self.make_order()
        url = f'/en/orders/track/{order.id}/'
        for _ in range(5):
            self.assertEqual(self.client.post(url, {'phone': '01000000000'}).status_code, 200)
        self.assertEqual(self.client.post(url, {'phone': '01012345678'}).status_code, 429)

    def test_cancelled_and_cash_orders(self):
        """FUNC-24"""
        user = User.objects.create_user('omar', 'o@example.com', 'pw')
        order = self.make_order(status='cancelled', user=user)
        self.client.force_login(user)
        self.assertContains(self.client.get(f'/en/orders/track/{order.id}/'), 'This order was cancelled')
        cash = self.make_order(user=user)
        page = self.client.get(f'/ar/orders/track/{cash.id}/')
        self.assertContains(page, 'في انتظار التأكيد')
        self.assertNotContains(page, 'Pending')


class CheckoutTests(ShopTestCase):
    def test_refresh_and_double_submit(self):
        """FUNC-04: one order, and the confirmation survives a refresh."""
        self.add()
        token = re.search(r'name="checkout_token" value="([^"]+)"', self.client.get('/en/orders/create/').content.decode())[1]
        first = self.checkout(checkout_token=token)
        second = self.checkout(checkout_token=token)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(first['Location'], second['Location'])
        for _ in range(2):
            self.assertContains(self.client.get(first['Location']), 'wa.me/201009019079')
        self.client.logout()
        self.assertEqual(self.client_class().get(first['Location']).status_code, 302)  # someone else

    def test_express_double_submit(self):
        for _ in range(2):
            self.checkout(checkout_token='abc-1', express_product_id=self.product.id)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(self.stock(), 49)

    def test_errors_are_shown(self):
        """FUNC-03"""
        self.add(quantity=2)
        Product.objects.update(stock_quantity=1)
        response = self.client.post('/ar/orders/create/', self.order_data(), follow=True)
        self.assertContains(response, 'المتبقي من')
        self.assertEqual(Order.objects.count(), 0)
        Product.objects.update(stock_quantity=9)
        bad = SimpleUploadedFile('x.png', b'not an image', 'image/png')
        page = self.checkout(payment_method='instapay', payment_proof=bad).content.decode()
        self.assertIn('Upload a valid image', page)
        self.assertIn('id="form-errors"', page)

    def test_coupon_at_checkout_keeps_the_page(self):
        """FUNC-05, FUNC-14, FUNC-23"""
        self.make_coupon()
        self.add()
        page = self.client.get('/en/orders/create/').content.decode()
        self.assertIn('hx-target="#checkout-summary"', page)
        self.assertIn('229.99', page)
        good = self.client.post('/en/coupons/apply/', {'code': 'save', 'checkout': 1}, **HX).content.decode()
        self.assertIn('id="checkout-summary"', good)
        self.assertEqual(good.count('213.49'), 4)  # the total and the three amounts outside the summary
        self.assertNotRegex(good, r'\d+\.\d{3}')
        bad = self.client.post('/en/coupons/apply/', {'code': 'nope', 'checkout': 1}, **HX)
        self.assertContains(bad, 'Invalid or expired')
        self.assertContains(bad, '229.99')

    def test_arabic_prices_use_a_dot(self):
        self.add()
        self.assertContains(self.client.get('/ar/cart/'), '229.99')

    def test_shipping_in_cart_and_empty_checkout(self):
        """FUNC-23"""
        self.assertRedirects(self.client.get('/en/orders/create/'), '/en/cart/')
        self.add()
        self.assertContains(self.client.get('/en/cart/'), '229.99')
        self.add(self.make_product('Big', '6000'))
        self.assertContains(self.client.get('/en/cart/'), '6109.99')
        self.assertContains(self.client.get('/en/orders/create/'), '6109.99')

    def test_hidden_product_can_not_make_an_empty_order(self):
        self.add()
        Product.objects.update(available=False)
        self.assertRedirects(self.checkout(), '/en/cart/')
        self.assertEqual(Order.objects.count(), 0)

    def test_governorate(self):
        """FUNC-27"""
        self.add()
        self.checkout(city='Atlantis')
        self.assertEqual(Order.objects.count(), 0)

    def test_phone_error_language(self):
        """I18N-01"""
        self.add()
        self.assertContains(self.checkout(phone='123'), 'Enter a valid 11-digit')
        self.assertContains(self.client.post('/ar/orders/create/', self.order_data(phone='123')), 'رقم موبايل مصري')

    def test_buy_now_links(self):
        """FUNC-01: Battle and AI Finder use the language prefix."""
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'k'}):
            for lang in ('en', 'ar'):
                page = self.client.get(f'/{lang}/battle/').content.decode()
                self.assertNotIn('`/cart/add/', page)
                self.assertEqual(page.count(f"/{lang}/cart/add/999999/"), 3)
        response = self.client.post(f'/ar/cart/add/{self.product.id}/', {'quantity': 1, 'override': 'False', 'buy_now': 'true'})
        self.assertRedirects(response, '/ar/orders/create/')


class CartTests(ShopTestCase):
    def count(self):
        return sum(i['quantity'] for i in self.client.session.get('cart', {}).values())

    def test_no_false_success(self):
        """FUNC-15"""
        response = self.client.post(f'/en/cart/add/{self.product.id}/', {}, **HX)
        self.assertIn('"error"', response['HX-Trigger'])
        hidden = self.make_product('Hidden', available=False)
        self.assertEqual(self.add(hidden, **HX).status_code, 404)
        self.assertEqual(self.count(), 0)

    def test_quantity_limit(self):
        """FUNC-16"""
        self.assertIn('"success"', self.add(quantity=20, **HX)['HX-Trigger'])
        self.assertIn('up to 20', self.add(quantity=20, **HX)['HX-Trigger'])
        self.assertEqual(self.count(), 20)
        self.assertContains(self.client.get('/en/cart/'), 'selected', count=2)

    def test_one_counter_on_the_cart_page(self):
        self.add()
        self.assertContains(self.client.get('/en/cart/'), 'id="cart-counter"', count=1)
        update = self.client.post(f'/en/cart/update/{self.product.id}/', {'quantity': 2, 'override': True}, **HX)
        self.assertContains(update, 'id="cart-counter"', count=1)

    def test_visits_do_not_create_sessions(self):
        """PERF-03"""
        for url in ('/en/', '/en/about/', '/en/cart/', '/en/shops/'):
            self.assertNotIn('sessionid', self.client_class().get(url).cookies)


class CouponAndSaleTests(ShopTestCase):
    def test_coupon_is_counted_once(self):
        """FUNC-12: order, pay, cancel gives 1, 1, 0."""
        coupon = self.make_coupon(usage_limit=1)
        self.add()
        self.client.post('/en/coupons/apply/', {'code': 'SAVE'})
        self.checkout()
        order, uses = Order.objects.get(), []
        for change in ({}, {'paid': True}, {'status': 'cancelled'}):
            for name, value in change.items():
                setattr(order, name, value)
            order.save()
            coupon.refresh_from_db()
            uses.append(coupon.times_used)
        self.assertEqual(uses, [1, 1, 0])

    def test_last_use_is_taken_once(self):
        """FUNC-12: the limit is checked again inside the order's transaction."""
        from orders.services import CheckoutFacade, CouponUnavailableError
        coupon = self.make_coupon(usage_limit=1)
        Coupon.objects.update(times_used=1)  # another checkout just used it
        with self.assertRaises(CouponUnavailableError):
            CheckoutFacade.process_checkout(Order(first_name='A', city='C', address='x'), [], coupon=coupon)
        self.assertEqual(Order.objects.count(), 0)

    def test_discounts_are_capped(self):
        """FUNC-13"""
        self.assertEqual(self.make_coupon('BIG', 150).get_discount_amount(Decimal('100')), Decimal('100'))
        self.assertEqual(self.make_coupon('FIX', 50, discount_type='fixed').get_discount_amount(Decimal('100')), Decimal('50'))
        self.as_admin()
        base = {'valid_from_0': '2026-01-01', 'valid_from_1': '00:00', 'valid_to_0': '2027-01-01', 'valid_to_1': '00:00',
                'usage_limit': 0, 'active': 'on'}
        self.client.post('/manage_store/coupons/coupon/add/', {**base, 'code': 'P120', 'discount_type': 'percentage', 'discount': 120})
        self.client.post('/manage_store/coupons/coupon/add/', {**base, 'code': 'F150', 'discount_type': 'fixed', 'discount': 150})
        self.assertFalse(Coupon.objects.filter(code='P120').exists())
        self.assertEqual(Coupon.objects.get(code='F150').discount_type, 'fixed')

    def make_sale(self, percent, products=(), **kwargs):
        kwargs.setdefault('start_time', self.now - timedelta(hours=percent))
        sale = FlashSale.objects.create(name=str(percent), discount_percentage=percent,
                                        end_time=self.now + timedelta(days=percent), **kwargs)
        sale.specific_products.set(products)
        return sale

    def price(self, product=None):
        return Product.objects.get(id=(product or self.product).id).current_price

    def test_flash_sale_ends(self):
        """FUNC-06"""
        other = self.make_product('Other', '200')
        sale = self.make_sale(50, [self.product, other])
        self.assertEqual(self.price(other), 100)
        sale.specific_products.remove(other)
        self.assertEqual(self.price(other), 200)
        self.assertLess(self.price(), 109)
        sale.is_active = False
        sale.save()
        self.assertEqual(self.price(), Decimal('109.99'))
        sale.is_active = True
        sale.save()
        self.assertLess(self.price(), 109)
        FlashSale.objects.all().delete()
        self.assertEqual(self.price(), Decimal('109.99'))

    def test_overlapping_and_category_sales(self):
        """FUNC-06"""
        other = self.make_product('Other', '200')
        self.make_sale(10, [other])
        second = self.make_sale(50)
        second.categories.add(self.category)
        self.assertEqual(self.price(other), 100)
        second.delete()
        self.assertEqual(self.price(other), 180)
        self.assertEqual(self.price(), Decimal('109.99'))

    def test_owner_sale_is_left_alone(self):
        """FUNC-06: a sale set by hand on a product isn't touched."""
        sale = self.make_sale(50, [self.product])
        Product.objects.filter(id=self.product.id).update(sale_price=99, sale_start=self.now - timedelta(days=3))
        sale.delete()
        self.assertEqual(self.price(), 99)

    def test_promo_code_is_only_advertised_when_it_works(self):
        """FUNC-17"""
        for url in ('/en/', '/en/register/'):
            self.assertNotContains(self.client.get(url), 'LAPLINK10')
        coupon = self.make_coupon('LAPLINK10', 10)
        for url in ('/en/', '/en/register/'):
            self.assertContains(self.client.get(url), 'LAPLINK10')
        coupon.valid_to = self.now - timedelta(hours=1)
        coupon.save()
        self.assertNotContains(self.client.get('/en/'), 'LAPLINK10')


class OrderAdminTests(ShopTestCase):
    def action(self, name, *orders):
        return self.client.post('/manage_store/orders/order/', {'action': name, '_selected_action': [o.id for o in orders]})

    def test_mark_as_paid(self):
        """FUNC-10"""
        orders = {s: self.make_order(status=s) for s in ('pending', 'processing', 'shipped', 'delivered', 'cancelled')}
        self.as_admin()
        self.action('mark_as_paid', *orders.values())
        result = {s: (o.refresh_from_db(), o.status, o.paid)[1:] for s, o in orders.items()}
        self.assertEqual(result, {'pending': ('processing', True), 'processing': ('processing', True), 'shipped': ('shipped', True),
                                  'delivered': ('delivered', True), 'cancelled': ('cancelled', False)})

    def test_stock_returns_once(self):
        """FUNC-11: cancel then return, and the reverse."""
        user = User.objects.create_user('u')
        for first in ('cancel', 'return'):
            order = self.make_order()
            for step in (first, 'return' if first == 'cancel' else 'cancel'):
                if step == 'cancel':
                    order.status = 'cancelled'
                    order.save()
                else:
                    ReturnRequest.objects.create(order=order, user=user, reason='x', status='approved')
            self.assertEqual(self.stock(), 50, first)

    def test_sold_products_can_not_be_deleted(self):
        """FUNC-07"""
        order = self.make_order()
        self.as_admin()
        for url in (f'shop/product/{self.product.id}', f'shop/category/{self.category.id}'):
            self.client.post(f'/manage_store/{url}/delete/', {'post': 'yes'})
        self.client.post('/manage_store/shop/product/', {
            'action': 'delete_selected', '_selected_action': self.product.id, 'post': 'yes'})
        self.assertTrue(Product.objects.filter(id=self.product.id).exists())
        self.assertEqual(order.get_total_cost(), Decimal('109.99'))
        self.client.post('/manage_store/shop/product/', {'action': 'hide_products', '_selected_action': self.product.id})
        self.assertFalse(Product.objects.get(id=self.product.id).available)
        unsold = self.make_product('Unsold')
        self.client.post(f'/manage_store/shop/product/{unsold.id}/delete/', {'post': 'yes'})
        self.assertFalse(Product.objects.filter(id=unsold.id).exists())

    def test_csv(self):
        """SEC-10"""
        order = self.make_order()
        Order.objects.filter(id=order.id).update(first_name='=HYPERLINK("x")', last_name='محمد')
        self.as_admin()
        content = self.action('export_to_csv', order).content.decode('utf-8')
        self.assertTrue(content.startswith('\ufeff'))
        self.assertIn("'=HYPERLINK", content)
        self.assertIn('محمد', content)

    def test_labels(self):
        """CODE-04"""
        from coupons.admin import CouponAdmin
        from shop.admin import ProductAdmin
        coupon = self.make_coupon()
        badge = lambda c: CouponAdmin.status_badge(None, c)
        self.assertEqual(badge(coupon), 'Active')
        coupon.valid_to = self.now - timedelta(days=1)
        self.assertEqual(badge(coupon), 'Expired')
        self.product.stock_quantity = 0
        self.assertEqual(ProductAdmin.availability_badge(None, self.product), 'Visible, out of stock')
        self.make_order(paid=True), self.make_order(), self.make_order(status='cancelled', paid=True)
        self.as_admin()
        self.assertEqual(self.client.get('/manage_store/orders/order/').context['total_revenue'], Decimal('109.99'))


class EmailTests(ShopTestCase):
    @override_settings(SITE_URL='https://shop.example')
    def test_order_email(self):
        """FUNC-08"""
        order = self.make_order(shipping_cost=Decimal('120'), email='a@example.com')
        with patch('emails.services.threading.Thread') as thread:
            from emails.services import NotificationService
            NotificationService.send_order_confirmation(order)
            NotificationService.send_welcome_email(User(username='x', email='x@example.com'))
        for call in thread.call_args_list:
            html = call.kwargs['args'][0].alternatives[0][0]
            self.assertNotIn('127.0.0.1', html)
            self.assertNotIn('support@laplink.com', html)
            self.assertIn('https://shop.example/', html)
        order_html = thread.call_args_list[0].kwargs['args'][0].alternatives[0][0]
        for amount in ('109.99', '120.00', '229.99', f'/orders/track/{order.id}/'):
            self.assertIn(amount, order_html)

    def test_failed_email_is_recorded(self):
        """CODE-03"""
        class Broken:
            def send(self):
                raise OSError('no network')
        with self.assertLogs('emails.services', 'ERROR'):
            _deliver(Broken(), 'a@example.com', 'Hello')
        self.assertEqual(EmailLog.objects.get().status, 'failed')

    def test_webhook_needs_secret(self):
        """SEC-09"""
        self.assertEqual(self.client.post('/anymail/resend/tracking/', {}, 'application/json').status_code, 404)


class AccountTests(ShopTestCase):
    def test_password_reset(self):
        """FUNC-18"""
        User.objects.create_user('mona', 'mona@example.com', 'old-pass-123')
        self.assertRedirects(self.client.post('/ar/password-reset/', {'email': 'MONA@example.com'}), '/ar/password-reset/sent/')
        link = re.search(r'http://testserver(/\S+)', mail.outbox[0].body)[1]
        page = self.client.get(link, follow=True)
        self.assertEqual(page.status_code, 200)
        done = self.client.post(page.redirect_chain[-1][0], {'new_password1': 'new-pass-987', 'new_password2': 'new-pass-987'})
        self.assertRedirects(done, '/ar/password-reset/done/')
        self.assertTrue(self.client.login(username='mona', password='new-pass-987'))
        self.assertContains(self.client_class().get(link, follow=True), 'الرابط لم يعد يعمل')

    def test_reset_limit_and_unknown_email(self):
        codes = [self.client.post('/en/password-reset/', {'email': 'nobody@example.com'}).status_code for _ in range(6)]
        self.assertEqual(codes, [302] * 5 + [429])

    def test_registration(self):
        """FUNC-18, FUNC-19"""
        User.objects.create_user('mona', 'mona@example.com')
        data = {'username': 'sam', 'email': 'Mona@Example.com', 'first_name': 'Sam', 'password1': 'k9-Zebra-pass', 'password2': 'k9-Zebra-pass'}
        page = self.client.post('/en/register/', data).content.decode()
        self.assertIn('already exists', page)
        for value in ('value="sam"', 'value="Mona@Example.com"', 'type="email"', 'autocomplete="new-password"'):
            self.assertIn(value, page)
        self.assertNotIn('k9-Zebra-pass', page)
        self.assertIn('value="sam"', self.client.post('/en/login/', {'username': 'sam', 'password': 'x'}).content.decode())

    def test_wishlist(self):
        """FUNC-20, FUNC-28, UI-06"""
        url = f'/en/wishlist/toggle/{self.product.id}/?size=sm'
        page = 'http://testserver/en/catalog/?brand=a&sort=newest'
        response = self.client.post(url, HTTP_HX_CURRENT_URL=page, **HX)
        self.assertEqual(response['HX-Redirect'], '/en/login/?next=http%3A%2F%2Ftestserver%2Fen%2Fcatalog%2F%3Fbrand%3Da%26sort%3Dnewest')
        self.client.force_login(User.objects.create_user('u'))
        for wanted in (1, 0, 1, 0):
            html = self.client.post(url, **HX).content.decode()
            self.assertIn('w-9 h-9', html)
            self.assertEqual(Wishlist.objects.count(), wanted)
        badge = re.search(r'id="wishlist-counter"[^>]*class="([^"]+)"', html)[1].replace(' hidden', '')
        self.assertIn(badge, self.client.get('/en/').content.decode())
        listing = self.client.get('/en/catalog/').content.decode()
        self.assertNotRegex(listing, r'(?s)<a [^>]*>(?:(?!</a>).)*wishlist-heart')

    def test_only_buyers_review(self):
        """COPY-02"""
        user = User.objects.create_user('u')
        self.client.force_login(user)
        url = self.product.get_absolute_url()
        self.client.post(url, {'rating': 5, 'content': 'great'})
        self.assertEqual(Review.objects.count(), 0)
        self.make_order(user=user)
        for _ in range(2):
            self.client.post(url, {'rating': 5, 'content': 'great'})
        self.assertEqual(Review.objects.count(), 1)


class PageTests(ShopTestCase):
    def test_strange_urls(self):
        """FUNC-09"""
        for url in ('catalog/?category=²', 'catalog/?min_price=NaN', 'catalog/?min_price=Infinity', 'catalog/?max_price=1e999',
                    'catalog/?min_rating=²', 'catalog/?page=²', 'battle/?a=²', 'battle/?category=²&b=99999999999999999999999',
                    'orders/create/?express_product_id=²', 'orders/track/99999999999999999999999/'):
            self.assertIn(self.client.get(f'/en/{url}').status_code, (200, 301, 302, 404), url)
        self.assertEqual(self.checkout(express_product_id='abc').status_code, 404)

    def test_every_brand_logo_exists(self):
        """FUNC-02"""
        source = (Path(settings.BASE_DIR) / 'shop/models.py').read_text(encoding='utf-8')
        names = re.search(r'static_brands = \[(.*?)\]', source, re.S)[1]
        for name in re.findall(r"'([\w-]+)'", names) + ['generic']:
            self.assertTrue(finders.find(f'img/brands/{name}.svg'), name)
        self.assertIn('generic.svg', Brand(name='Acer', slug='acer').logo_url)

    def test_filters_and_sort(self):
        """FUNC-21"""
        for name in ('a', 'b', 'c'):
            brand = Brand.objects.create(name=name, slug=name)
            for i in range(6):
                self.make_product(f'{name} {i}', brand=brand)
        page = self.client.get('/en/catalog/?brand=a&brand=b&brand=c&sort=price_asc&min_price=55').content.decode()
        links = re.findall(r'href="(\?[^"]*page=2)"', page)
        self.assertEqual(len(links), 2)
        for link in links:
            for part in ('brand=a', 'brand=b', 'brand=c', 'sort=price_asc', 'min_price=55'):
                self.assertIn(part, link)
        self.assertIn('<input type="hidden" name="sort" value="price_asc">', page)
        self.assertNotIn('step="10"', page)

    def test_search_index_reload(self):
        """FUNC-26: another process changed the index."""
        from shop.search import engine
        engine._load_index()
        self.assertIs(engine._load_index(), engine._load_index())
        old = engine._load_index()
        cache.set(engine.CACHE_KEY_VERSION, 'changed-elsewhere')
        cache.delete(engine.CACHE_KEY_INDEX)
        self.assertIsNot(engine._load_index(), old)

    def test_cairo_time(self):
        """FUNC-25"""
        self.assertEqual(settings.TIME_ZONE, 'Africa/Cairo')

    def test_home_tabs(self):
        """PERF-04"""
        page = self.client.get('/en/').content.decode()
        for key in re.findall(r'hx-get="(/en/home-tab/[\w-]+/)"', page):
            self.assertEqual(self.client.get(key).status_code, 200)
        self.assertEqual(self.client.get('/en/home-tab/nope/').status_code, 404)

    def test_no_outside_scripts(self):
        """SEC-08"""
        for url in ('/en/', '/ar/', '/en/catalog/', self.product.get_absolute_url(), '/en/battle/', '/en/about/'):
            response = self.client.get(url)
            self.assertNotRegex(response.content.decode(), r'<script[^>]+src="https?:')
            self.assertIn("script-src 'self'", response['Content-Security-Policy-Report-Only'])
            self.assertIn('camera=()', response['Permissions-Policy'])

    def test_unproven_claims_are_gone(self):
        """COPY-02"""
        claims = re.compile(r'2-year|2-yr|ضمان رسمي|ضمان سنتين|ضمان استبدال|24/7|authori[sz]ed|معتمد|100% genuine|منتجات أصلية|open-box|معاينة|'
                            r'tax included|every governorate|across egypt|لكل المحافظات|99\.99|&lt;50ms|sub-50ms|priority dispatch|verified serial|24-48|230\+|verified impressions', re.I)
        for lang in ('en', 'ar'):
            for url in ('', 'catalog/', 'about/', 'login/', 'register/', 'battle/', 'shops/', f'product/{self.product.id}/{self.product.slug}/'):
                self.assertEqual(claims.findall(self.client.get(f'/{lang}/{url}').content.decode()), [], url)

    def test_error_page(self):
        """OPS-04"""
        self.assertIn('wa.me/201009019079', render_to_string('500.html'))
        self.client.raise_request_exception = False
        with patch('shop.views.home_tabs', side_effect=RuntimeError):
            self.assertContains(self.client.get('/en/'), 'Something went wrong', status_code=500)


class BranchTests(ShopTestCase):
    def test_every_page_names_all_three(self):
        self.add()
        for lang in ('en', 'ar'):
            for url in ('', 'catalog/', 'about/', 'cart/', 'orders/create/', 'login/', 'battle/', 'shops/',
                        f'product/{self.product.id}/{self.product.slug}/'):
                page = self.client.get(f'/{lang}/{url}').content.decode()
                for branch in BRANCHES:
                    self.assertGreaterEqual(page.count(branch['name'][lang]), 2, (lang, url, branch['slug']))

    def test_unknown_facts_are_left_out(self):
        """A phone or hours show only for a shop that has confirmed them."""
        for branch in BRANCHES:
            page = self.client.get(f"/en/shops/{branch['slug']}/").content.decode()
            self.assertIn(branch['maps_url'], page)
            self.assertEqual('Opening hours' in page, bool(branch.get('hours')), branch['slug'])
            self.assertEqual('openingHoursSpecification' in page, bool(branch.get('hours')), branch['slug'])
            self.assertNotIn('"telephone": ""', page)
        self.assertIn('/en/shops/al-bostan-2/', self.client.get('/sitemap.xml').content.decode())
