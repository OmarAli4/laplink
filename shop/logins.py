"""Password-guessing limits for the store login and the admin login."""
import hashlib

from django.contrib import admin
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.cache import cache
from django.dispatch import receiver
from django.http import HttpResponse
from django.utils.translation import gettext as _

from .utils import add_hit, client_ip, hits

WINDOW = 15 * 60


def _keys(request, username):
    name = hashlib.sha256((username or '').strip().lower().encode()).hexdigest()[:24]
    ip = client_ip(request)
    # (key, wrong passwords allowed): one account from one address, one address, one account
    return [(f'login:{name}:{ip}', 5), (f'login-ip:{ip}', 30), (f'login-user:{name}', 100)]


def login_blocked(request):
    return any(hits(key) >= limit for key, limit in _keys(request, request.POST.get('username')))


@receiver(user_login_failed)
def count_failure(sender, credentials, request=None, **kwargs):
    if request is not None:
        for key, _limit in _keys(request, credentials.get('username')):
            add_hit(key, WINDOW)


@receiver(user_logged_in)
def clear_failures(sender, request, user, **kwargs):
    if request is not None:
        cache.delete(f'limit:{_keys(request, user.get_username())[0][0]}')


def blocked_message():
    return _('Too many wrong attempts. Please wait 15 minutes and try again.')


def admin_login(request, extra_context=None):
    if request.method == 'POST' and login_blocked(request):
        return HttpResponse(blocked_message(), status=429, content_type='text/plain; charset=utf-8')
    return admin.site.login(request, extra_context)
