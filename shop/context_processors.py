import os

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .branches import BRANCHES, localized
from .models import Announcement, Brand, Category, Product
from .seo import page_urls

MENU_CACHE_KEY = 'menu:v1'


def _menu():
    """Header, footer and banner data that is the same for every visitor."""
    from coupons.models import Coupon
    now = timezone.now()
    categories = list(Category.objects.filter(products__available=True).distinct().prefetch_related('subcategories')
                      or Category.objects.prefetch_related('subcategories'))
    # Advertised only while the code really works
    promo = Coupon.objects.filter(code__iexact='LAPLINK10', active=True, valid_from__lte=now, valid_to__gte=now).first()
    return {
        'navbar_categories': categories,
        'navbar_brands': list(Brand.objects.filter(products__available=True).distinct() or Brand.objects.all()),
        'active_announcements': list(Announcement.objects.filter(is_active=True).order_by('order')),
        'promo_coupon': promo if promo and promo.can_be_used() else None,
        'has_sale': Product.objects.filter(
            available=True, sale_price__isnull=False, sale_start__lte=now, sale_end__gte=now).exists(),
    }


def category_navbar(request):
    """Cached for a few minutes. shop/signals.py clears it when one of these models is saved."""
    menu = cache.get(MENU_CACHE_KEY)
    if menu is None:
        menu = _menu()
        cache.set(MENU_CACHE_KEY, menu, settings.MENU_CACHE_SECONDS)
    return menu


def store(request):
    """SEO tags, branches and feature switches for base.html."""
    return {
        'seo': page_urls(request),
        'branches': [localized(branch, request.LANGUAGE_CODE) for branch in BRANCHES],
        'show_legal_pages': settings.LEGAL_PAGES_APPROVED or settings.DEBUG,
        'ai_enabled': bool(os.getenv('GEMINI_API_KEY', '').strip()),
    }
