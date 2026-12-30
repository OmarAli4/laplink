import os
import sys
import tempfile
from pathlib import Path
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.templatetags.static import static
import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# Railway sets RAILWAY_ENVIRONMENT. There, unsafe development defaults stop the app instead of
# silently exposing debug pages or signing sessions with the public key below.
ON_RAILWAY = bool(os.getenv('RAILWAY_ENVIRONMENT'))
RAILWAY_DOMAIN = os.getenv('RAILWAY_PUBLIC_DOMAIN', '').strip()

SECRET_KEY = os.getenv('SECRET_KEY', '' if ON_RAILWAY else 'django-insecure-laplink-local-dev-key-9#q2k8v$p@1z')
DEBUG = os.getenv('DEBUG', 'False' if ON_RAILWAY else 'True') == 'True'
ALLOWED_HOSTS = [h.strip() for h in os.getenv('ALLOWED_HOSTS', RAILWAY_DOMAIN if ON_RAILWAY else '*').split(',') if h.strip()]

if ON_RAILWAY:
    if not SECRET_KEY:
        raise ImproperlyConfigured('Set the SECRET_KEY variable in Railway.')
    if DEBUG:
        raise ImproperlyConfigured('Set DEBUG=False in Railway.')
    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured('Set ALLOWED_HOSTS in Railway to the store domain.')
    ALLOWED_HOSTS.append('healthcheck.railway.app')

# Public address used in canonicals, hreflang, the sitemap and structured data,
# e.g. https://www.example.com. When empty, the current host is used.
SITE_URL = os.getenv('SITE_URL', RAILWAY_DOMAIN).strip().rstrip('/')
if SITE_URL and '://' not in SITE_URL:
    SITE_URL = f'https://{SITE_URL}'
if SITE_URL and '://' not in SITE_URL:
    SITE_URL = f'https://{SITE_URL}'

# Privacy and terms are drafts: visible locally, hidden live until the owner approves them.
LEGAL_PAGES_APPROVED = os.getenv('LEGAL_PAGES_APPROVED', 'False') == 'True'

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

CSRF_TRUSTED_ORIGINS = [
    'https://*.up.railway.app',
    'https://*.railway.app',
    'http://localhost',
    'http://127.0.0.1',
]

csrf_env = os.getenv('CSRF_TRUSTED_ORIGINS')
if csrf_env:
    for item in csrf_env.split(','):
        item = item.strip()
        if item:
            if not item.startswith(('http://', 'https://')):
                item = f'https://{item}'
            if item not in CSRF_TRUSTED_ORIGINS:
                CSRF_TRUSTED_ORIGINS.append(item)

INSTALLED_APPS = [
    'unfold',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.sitemaps',
    'django.contrib.staticfiles',
    # Third-party
    'anymail',
    # Project apps
    'shop.apps.ShopConfig',
    'cart.apps.CartConfig',
    'coupons.apps.CouponsConfig',
    'orders.apps.OrdersConfig',
    'emails.apps.EmailsConfig',
    'actions.apps.ActionsConfig',
    'inventory.apps.InventoryConfig',
    'crm.apps.CrmConfig',
    'marketing.apps.MarketingConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.gzip.GZipMiddleware',
    'django.middleware.csp.ContentSecurityPolicyMiddleware',
    'shop.middleware.permissions_policy',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'shop.seo.RobotsHeaderMiddleware',
]

LOGIN_URL = 'shop:login'
LOGIN_REDIRECT_URL = 'shop:home'
LOGOUT_REDIRECT_URL = 'shop:home'

ROOT_URLCONF = 'myshop.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.template.context_processors.i18n',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'cart.context_processors.cart',
                'shop.context_processors.category_navbar',
                'shop.context_processors.store',
            ],
        },
    },
]

WSGI_APPLICATION = 'myshop.wsgi.application'

# Persistent Data Directory (for Railway Volumes)
VOLUME_PATH = os.getenv('RAILWAY_VOLUME_MOUNT_PATH', os.getenv('DATA_DIR'))
if VOLUME_PATH:
    DATA_DIR = Path(VOLUME_PATH)
elif os.getenv('RAILWAY_ENVIRONMENT'):
    if Path('/app/data').exists():
        DATA_DIR = Path('/app/data')
    elif Path('/app/media').exists():
        DATA_DIR = Path('/app/media')
    elif Path('/data').exists():
        DATA_DIR = Path('/data')
    else:
        DATA_DIR = Path('/app/media')
else:
    DATA_DIR = BASE_DIR

DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASES = {
    'default': dj_database_url.config(
        default=f"sqlite:///{DATA_DIR / 'db.sqlite3'}",
        conn_max_age=600,
        conn_health_checks=True,
    )
}

LANGUAGE_CODE = 'en'
LANGUAGES = [
    ('en', 'English'),
    ('ar', 'العربية'),
]
LOCALE_PATHS = [
    BASE_DIR / 'locale',
]
TIME_ZONE = 'Africa/Cairo'
FORMAT_MODULE_PATH = ['myshop.formats']
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

# WhiteNoise production static file storage with compression & cache-busting
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if not DEBUG else "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

MEDIA_URL = '/media/'
# If volume is mounted directly at /app/media, store media files directly in DATA_DIR
MEDIA_ROOT = DATA_DIR if DATA_DIR.name == 'media' else DATA_DIR / 'media'
# On Railway the database and receipts can share this folder, so only these subfolders are public.
PUBLIC_MEDIA_PREFIXES = ('products/', 'banners/', 'brands/')
BACKUP_DIR = DATA_DIR / 'backups'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Cache settings
# Limits and the search index must be shared by all server processes:
# Redis when REDIS_URL is set, otherwise files. One local dev process can use memory.
if os.getenv('REDIS_URL'):
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.redis.RedisCache', 'LOCATION': os.environ['REDIS_URL']}}
elif DEBUG:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'unique-snowflake'}}
else:
    CACHES = {'default': {
        'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
        'LOCATION': Path(tempfile.gettempdir()) / 'laplink-cache',
        'OPTIONS': {'MAX_ENTRIES': 10000},
    }}

# Smart Search settings
SEARCH_EMBED_MODEL = os.getenv('SEARCH_EMBED_MODEL', 'gemini-embedding-001')
SEARCH_EMBED_DIM = int(os.getenv('SEARCH_EMBED_DIM', '768'))
SEARCH_TAG_MODELS = ['gemini-flash-lite-latest', 'gemini-flash-latest']
SEARCH_SEMANTIC_MIN_SIM = float(os.getenv('SEARCH_SEMANTIC_MIN_SIM', '0.65'))  # Calibrated via live evaluation
SEARCH_RRF_K = 60
SEARCH_ENABLE_SEMANTIC = os.getenv('SEARCH_ENABLE_SEMANTIC', 'true').lower() == 'true'
SEARCH_ENABLE_LLM_FALLBACK = os.getenv('SEARCH_ENABLE_LLM_FALLBACK', 'false').lower() == 'true'
SEARCH_AUTO_INDEX_ON_SAVE = os.getenv('SEARCH_AUTO_INDEX_ON_SAVE', 'true').lower() == 'true'

# Anymail / Resend settings
resend_key = os.getenv("RESEND_API_KEY", "").strip()
ANYMAIL = {
    "RESEND_API_KEY": resend_key,
    # Without this secret anyone could send fake delivery events, so the webhook stays off.
    "RESEND_SIGNING_SECRET": os.getenv("RESEND_SIGNING_SECRET", "").strip() or None,
}

if resend_key:
    EMAIL_BACKEND = "anymail.backends.resend.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 10  # a blocked mail port must not hang the request
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '').strip()
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '').strip()

default_from = os.getenv('DEFAULT_FROM_EMAIL', '').strip()
if default_from:
    DEFAULT_FROM_EMAIL = default_from
elif EMAIL_HOST_USER:
    DEFAULT_FROM_EMAIL = f"Lap Link <{EMAIL_HOST_USER}>"
else:
    DEFAULT_FROM_EMAIL = "Lap Link <onboarding@resend.dev>"

# Redis & Celery (dummy for now)
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'

CART_SESSION_ID = 'cart'

# ==========================================
# PRODUCTION SECURITY SETTINGS
# ==========================================
# Ensure SSL is enforced in production environments
SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'False' if DEBUG else 'True') == 'True'

if not DEBUG or SECURE_SSL_REDIRECT:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_CONTENT_TYPE_NOSNIFF = True

# Railway's health check uses plain HTTP inside its network
SECURE_REDIRECT_EXEMPT = [r'^healthz$']

# Report-only first: browsers log violations in the console but block nothing.
# Alpine needs unsafe-eval, and the templates use inline scripts and styles.
SECURE_CSP_REPORT_ONLY = {
    'default-src': [CSP.SELF],
    'script-src': [CSP.SELF, CSP.UNSAFE_INLINE, CSP.UNSAFE_EVAL],
    'style-src': [CSP.SELF, CSP.UNSAFE_INLINE, 'https://fonts.googleapis.com'],
    'font-src': [CSP.SELF, 'https://fonts.gstatic.com', 'data:'],
    'img-src': [CSP.SELF, 'data:', 'blob:'],
    'connect-src': [CSP.SELF],
    'frame-src': ['https://maps.google.com', 'https://www.google.com'],
    'frame-ancestors': [CSP.NONE],
    'object-src': [CSP.NONE],
    'base-uri': [CSP.SELF],
    'form-action': [CSP.SELF],
}

MENU_CACHE_SECONDS = 0 if 'test' in sys.argv else 300

# ==========================================
# PRODUCTION LOGGING
# ==========================================
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
    },
}
