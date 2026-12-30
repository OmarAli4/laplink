"""Small shared helpers: safe parsing, client IP and rate limits."""
import os
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.cache import cache


def parse_int(value):
    """A database-safe positive integer, or None. str.isdigit() accepts characters int() rejects."""
    value = str(value or '').strip()
    return int(value) if value.isascii() and value.isdigit() and len(value) <= 18 else None


def parse_price(value):
    """A finite price, or None for junk such as NaN, Infinity or huge numbers."""
    try:
        price = Decimal(str(value or '').strip())
    except InvalidOperation:
        return None
    return price if price.is_finite() and 0 <= price < 10 ** 8 else None


def client_ip(request):
    """Railway sets X-Real-IP itself. X-Forwarded-For can be forged by the visitor, so it is ignored."""
    if settings.ON_RAILWAY:
        return request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR', '')
    return request.META.get('REMOTE_ADDR', '')


def hits(key):
    return cache.get(f'limit:{key}', 0)


def add_hit(key, window):
    """Count one hit. The window starts at the first hit."""
    key = f'limit:{key}'
    if cache.add(key, 1, timeout=window):
        return 1
    try:
        return cache.incr(key)
    except ValueError:  # expired in between
        cache.set(key, 1, timeout=window)
        return 1


def allow(key, limit, window):
    """Count this call and say whether it is still within the limit."""
    return add_hit(key, window) <= limit


def ai_allowed(request, scope, limit):
    """Per-visitor limit per minute, plus one daily cap for the whole store."""
    return (allow(f'ai:{scope}:{client_ip(request)}', limit, 60)
            and allow('ai:day', int(os.getenv('AI_DAILY_LIMIT', '1000')), 86400))
