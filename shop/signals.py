from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .context_processors import MENU_CACHE_KEY
from .models import Announcement, Brand, Category, Product, SubCategory


@receiver([post_save, post_delete])
def clear_menu(sender, **kwargs):
    """Admin edits show in the header right away instead of after the cache expires."""
    if sender in (Announcement, Brand, Category, Product, SubCategory) or sender._meta.label == 'coupons.Coupon':
        cache.delete(MENU_CACHE_KEY)
