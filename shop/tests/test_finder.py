"""AI Finder: stock, budget, which products Gemini sees, and what shoppers get without it."""
import io
import json
import os
from unittest.mock import patch

from django.test import override_settings

from shop import ai_service
from shop.models import Product
from shop.search import index_products

from .test_audit import ShopTestCase


def gemini(reply, sent):
    def fake(req, timeout):
        sent.append(json.loads(req.data)['contents'][0]['parts'][0]['text'])
        return io.BytesIO(json.dumps({'candidates': [{'content': {'parts': [{'text': json.dumps(reply)}]}}]}).encode())
    return fake


@override_settings(SEARCH_ENABLE_SEMANTIC=False, SEARCH_AUTO_INDEX_ON_SAVE=False)
class FinderTests(ShopTestCase):
    def setUp(self):
        super().setUp()
        self.gone = self.make_product('Ugreen Charger', '90', stock=0)
        self.dear = self.make_product('Apple Charger', '2000')

    def ask(self, prompt, reply):
        sent = []
        index_products(Product.objects.all(), use_ai=False)  # what saving a product does on the site
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'k'}), \
                patch.object(ai_service.urllib.request, 'urlopen', gemini(reply, sent)):
            return ai_service.ask_ai_tech_finder(prompt), (sent[0] if sent else '')

    def test_budget_words_only(self):
        for text, expected in [('charger under 1,500', 1500), ('شاحن تحت ٥٠٠', 500), ('ميزانيتي 2k', 2000),
                               ('شنطه ب 800 جنيه', 800), ('100W charger up to 2 m', None), ('لابتوب 15.6 بوصة', None),
                               ('case for iPhone 16 Pro Max 256gb', None), ('معايا 2 لابتوب', None),
                               ('anything over 500 EGP', None), ('max 700 EGP', 700)]:
            self.assertEqual(ai_service.parse_budget(text), expected, text)

    def test_only_in_stock_and_in_budget_reach_the_shopper(self):
        result, prompt = self.ask('charger under 500',
                                  {'product_ids': [self.dear.id, self.gone.id, self.product.id], 'match_score': 99})
        self.assertEqual(result['data']['product_ids'], [self.product.id])
        self.assertNotIn('Ugreen', prompt)
        self.assertNotIn('Apple', prompt)
        self.assertNotIn('match_score', result['data'])

    def test_few_matches_are_not_thrown_away(self):
        for i in range(40):
            self.make_product(f'Sleeve {i}', is_featured=True)
        _, prompt = self.ask('anker', {'product_ids': []})
        self.assertIn('Anker Charger', prompt)

    def test_nothing_within_budget_needs_no_ai(self):
        result, prompt = self.ask('charger under 50', {})
        self.assertEqual((prompt, result['data']['product_ids']), ('', []))
        self.assertIn('110', result['data']['ai_message'])

    def test_search_results_when_ai_fails(self):
        index_products(Product.objects.all(), use_ai=False)
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'k'}), \
                patch.object(ai_service.urllib.request, 'urlopen', side_effect=OSError):
            response = self.client.post('/en/tech-finder/chat/', {'prompt': 'anker charger'})
        data = response.json()
        self.assertEqual((response.status_code, data['is_ai'], data['product']['id']), (200, False, self.product.id))
