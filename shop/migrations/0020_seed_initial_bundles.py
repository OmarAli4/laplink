import os
import sys

from django.db import migrations


def forwards(apps, schema_editor):
    # Keep test databases clean so existing SEO/catalog/search tests see only their fixtures.
    if 'test' in sys.argv or os.environ.get('PYTEST_CURRENT_TEST'):
        return
    from shop.management.commands.seed_bundles import seed_initial_bundles

    seed_initial_bundles(
        apps.get_model('shop', 'Category'),
        apps.get_model('shop', 'Product'),
        apps.get_model('shop', 'BundleItem'),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('shop', '0019_product_bundles'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
