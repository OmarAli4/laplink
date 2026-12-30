from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls.i18n import i18n_patterns

from django.contrib.sitemaps.views import sitemap
from django.shortcuts import redirect
from django.templatetags.static import static as static_url
from django.views.generic import RedirectView

from shop.logins import admin_login
from shop.sitemaps import SITEMAPS
from shop.views import healthz, public_media, robots_txt

admin.site.enable_nav_sidebar = True

urlpatterns = [
    path('favicon.ico', lambda request: redirect(static_url('shop/img/icon-96.png'))),
    path('robots.txt', robots_txt, name='robots_txt'),
    path('sitemap.xml', sitemap, {'sitemaps': SITEMAPS}, name='sitemap'),
    path('manage-store/<path:subpath>', RedirectView.as_view(url='/manage_store/%(subpath)s', permanent=True)),
    path('manage-store/', RedirectView.as_view(url='/manage_store/', permanent=True)),
    path('manage_store/login/', admin_login),
    path('manage_store/', admin.site.urls),
    path('healthz', healthz),
    path('i18n/', include('django.conf.urls.i18n')),
]

if settings.ANYMAIL['RESEND_SIGNING_SECRET']:
    urlpatterns.append(path('anymail/', include('anymail.urls')))

urlpatterns += i18n_patterns(
    path('cart/', include('cart.urls', namespace='cart')),
    path('coupons/', include('coupons.urls', namespace='coupons')),
    path('orders/', include('orders.urls', namespace='orders')),
    path('', include('shop.urls', namespace='shop')),
)

from django.urls import re_path

urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', public_media),
]
handler404 = 'shop.views.custom_404_view'

