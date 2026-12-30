import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from shop.models import Product

FIELDS = ('name_ar', 'description', 'description_ar')


class Command(BaseCommand):
    help = ('Fill EMPTY Arabic names and descriptions from shop/fixtures/seo_product_text.json. '
            'Never overwrites text, names, slugs, prices or stock. Shows a preview unless --apply is given.')

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Save the changes. Back up the database first.')

    @transaction.atomic
    def handle(self, *args, **options):
        path = settings.BASE_DIR / 'shop' / 'fixtures' / 'seo_product_text.json'
        changed = 0
        for entry in json.loads(path.read_text(encoding='utf-8')):
            product = Product.objects.filter(pk=entry['id']).first()
            # The name check protects databases where the same ID is a different product.
            if not product or entry['match'].lower() not in product.name.lower():
                self.stdout.write(f"  skip #{entry['id']}: no product whose name contains '{entry['match']}'")
                continue
            empty = {f: entry[f] for f in FIELDS if not getattr(product, f).strip()}
            if not empty:
                continue
            changed += 1
            self.stdout.write(f"  #{product.pk} {product.name}: {', '.join(empty)}")
            if options['apply']:
                Product.objects.filter(pk=product.pk).update(**empty)
        verb = 'Updated' if options['apply'] else 'Preview only. Would update'
        self.stdout.write(self.style.SUCCESS(f'{verb} {changed} products.'))
