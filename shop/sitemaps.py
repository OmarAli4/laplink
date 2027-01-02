from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.db.models import Count, Q
from django.urls import reverse

from .branches import BRANCHES
from .models import Brand, Category, Product, SubCategory
from .seo import MIN_BRAND_PRODUCTS

LIVE = Count('products', filter=Q(products__available=True))


class BilingualSitemap(Sitemap):
    """Lists the /en/ and /ar/ URL of each item. hreflang lives in the page head."""
    i18n = True

    def get_domain(self, site=None):
        return settings.SITE_URL.split('://', 1)[1].rstrip('/') if settings.SITE_URL else super().get_domain(site)

    def get_protocol(self, protocol=None):
        return settings.SITE_URL.split('://', 1)[0] if settings.SITE_URL else super().get_protocol(protocol)


class PageSitemap(BilingualSitemap):
    def items(self):
        pages = ['home', 'product_list', 'about', 'branches', 'shipping']
        if Product.objects.filter(available=True, is_bundle=True).exists():
            pages.append('bundle_list')
        return pages + (['privacy', 'terms'] if settings.LEGAL_PAGES_APPROVED else [])

    def location(self, item):
        return reverse(f'shop:{item}')


class CategorySitemap(BilingualSitemap):
    def items(self):
        return Category.objects.annotate(live=LIVE).filter(live__gt=0).order_by('id')


class SubCategorySitemap(BilingualSitemap):
    def items(self):
        return SubCategory.objects.select_related('category').annotate(live=LIVE).filter(live__gt=0).order_by('id')


class BrandSitemap(BilingualSitemap):
    def items(self):
        return Brand.objects.annotate(live=LIVE).filter(live__gte=MIN_BRAND_PRODUCTS).order_by('id')


class ProductSitemap(BilingualSitemap):
    def items(self):
        return Product.objects.filter(available=True).order_by('id')

    def lastmod(self, item):
        return item.updated


class BranchSitemap(BilingualSitemap):
    def items(self):
        return BRANCHES

    def location(self, item):
        return reverse('shop:branch_detail', args=[item['slug']])


SITEMAPS = {
    'pages': PageSitemap, 'categories': CategorySitemap, 'subcategories': SubCategorySitemap,
    'brands': BrandSitemap, 'products': ProductSitemap, 'branches': BranchSitemap,
}
