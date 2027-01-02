from decimal import Decimal

from django.core.management.base import BaseCommand

from shop.models import BundleItem, Category, Product

INITIAL_BUNDLES = [
    {
        'slug': 'ring-plokama-r45-tripod-plokama-bundle',
        'defaults': {
            'name': 'Plokama Ring Light R45 + Tripod Bundle',
            'name_ar': 'باقة رينج لايت Plokama R45 + ترايبود Plokama',
            'price': Decimal('1250.00'),
            'compare_at_price': Decimal('1650.00'),
            'is_bundle': True,
            'is_featured': True,
            'available': True,
            'stock_quantity': 10,
            'description': (
                'Complete content creation lighting kit including the Plokama R45 Ring Light '
                'and Plokama Tripod at a special bundle price (1,250 EGP instead of 1,650 EGP — save 400 EGP).'
            ),
            'description_ar': (
                'باقة تصوير وإضاءة متكاملة تشمل رينج لايت Plokama R45 مع ترايبود Plokama '
                'بسعر عرض خاص 1,250 ج.م بدلاً من 1,650 ج.م (وفّر 400 ج.م).'
            ),
        },
        'items': [
            {
                'item_name': 'Ring Plokama R45',
                'item_name_ar': 'رينج لايت Plokama R45',
                'quantity': 1,
                'order': 1,
            },
            {
                'item_name': 'Tripod Plokama',
                'item_name_ar': 'ترايبود Plokama',
                'quantity': 1,
                'order': 2,
            },
        ],
    },
    {
        'slug': 'microsoft-surface-pro-6-bundle',
        'defaults': {
            'name': 'Microsoft Surface Pro 6 Bundle (i5 8th / 8GB / 128GB + Sleeve + Mouse + Screen Protector)',
            'name_ar': 'باقة Microsoft Surface Pro 6 (Core i5 جيل 8 / رام 8 / 128GB) + جراب + ماوس + سكرينة',
            'price': Decimal('15000.00'),
            'compare_at_price': None,
            'is_bundle': True,
            'is_featured': True,
            'available': True,
            'stock_quantity': 5,
            'description': (
                'Ready-to-work Microsoft Surface Pro 6 bundle (Intel Core i5 8th Gen, 8GB RAM, 128GB SSD) '
                'complete with protective sleeve, mouse, and screen protector.'
            ),
            'description_ar': (
                'باقة Microsoft Surface Pro 6 جاهزة للشغل (معالج Intel Core i5 الجيل الثامن، رام 8 جيجا، '
                'هارد 128 جيجا SSD) شاملة جراب حماية وماوس وسكرينة شاشة.'
            ),
        },
        'items': [
            {
                'item_name': 'Microsoft Surface Pro 6 (Core i5 8th Gen / 8GB RAM / 128GB SSD)',
                'item_name_ar': 'مايكروسوفت Surface Pro 6 (Core i5 جيل 8 / رام 8 / 128GB)',
                'quantity': 1,
                'order': 1,
            },
            {
                'item_name': 'Protective Sleeve',
                'item_name_ar': 'جراب حماية (Sleeve)',
                'quantity': 1,
                'order': 2,
            },
            {
                'item_name': 'Mouse',
                'item_name_ar': 'ماوس',
                'quantity': 1,
                'order': 3,
            },
            {
                'item_name': 'Screen Protector',
                'item_name_ar': 'سكرينة حماية للشاشة',
                'quantity': 1,
                'order': 4,
            },
        ],
    },
]


def seed_initial_bundles(CategoryModel, ProductModel, BundleItemModel):
    """Create the initial Bundles category and bundle offers idempotently."""
    category, _ = CategoryModel.objects.get_or_create(
        slug='bundles',
        defaults={'name': 'Bundles & Offers', 'name_ar': 'باقات وعروض'},
    )
    created_count = 0
    existing_count = 0

    for spec in INITIAL_BUNDLES:
        bundle, created = ProductModel.objects.get_or_create(
            slug=spec['slug'],
            defaults={**spec['defaults'], 'category': category},
        )
        if created:
            created_count += 1
        else:
            existing_count += 1

        if not BundleItemModel.objects.filter(bundle=bundle).exists():
            for item in spec['items']:
                BundleItemModel.objects.create(bundle=bundle, **item)

    return created_count, existing_count


class Command(BaseCommand):
    help = 'Seed initial Lap Link bundle offers safely (idempotent; never overwrites owner edits).'

    def handle(self, *args, **options):
        created, existing = seed_initial_bundles(Category, Product, BundleItem)
        self.stdout.write(
            self.style.SUCCESS(f'Bundles seed complete: {created} created, {existing} already present.')
        )
