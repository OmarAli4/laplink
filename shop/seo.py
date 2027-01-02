"""SEO helpers: canonical/hreflang rules, page titles and descriptions, and JSON-LD.

One rule decides what Google may index: `is_indexable()`. The robots meta tag, the
X-Robots-Tag header, canonicals and hreflang all follow it.
"""
from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils.encoding import escape_uri_path
from django.utils.text import Truncator

from .utils import parse_int
from .seo_content import BRANDS_AR, CATEGORIES, COMMON_FAQ, SUBCATEGORIES

SITE_NAME = 'Lap Link'
PHONE = '+201009019079'  # the WhatsApp number shown in the footer
MIN_BRAND_PRODUCTS = 8   # brand pages with fewer products stay out of Google

INDEXABLE_VIEWS = {
    'shop:home', 'shop:bundle_list', 'shop:product_list', 'shop:product_list_by_category',
    'shop:product_list_by_subcategory', 'shop:brand_detail', 'shop:product_detail',
    'shop:about', 'shop:shipping', 'shop:privacy', 'shop:terms', 'shop:branches', 'shop:branch_detail',
}


# --- URLs and indexing -----------------------------------------------------

def site_url(request):
    """SITE_URL from the environment; the current host when it isn't set (local dev)."""
    return (settings.SITE_URL or request.build_absolute_uri('/')).rstrip('/')


def is_indexable(request):
    match = request.resolver_match
    return bool(match and match.view_name in INDEXABLE_VIEWS
                and not getattr(request, 'seo_noindex', False))


def swap_language(path, lang):
    """/en/catalog/ -> /ar/catalog/. Slugs are the same in both languages."""
    parts = path.split('/', 2)
    if len(parts) == 3 and parts[1] in dict(settings.LANGUAGES):
        return f'/{lang}/{parts[2]}'
    return f'/{lang}/'


def page_urls(request):
    """Canonical, hreflang and language-switch URLs for the current page."""
    base, path = site_url(request), escape_uri_path(request.path)
    page = request.GET.get('page', '')
    query = f'?page={page}' if (parse_int(page) or 0) > 1 else ''
    other = 'en' if request.LANGUAGE_CODE == 'ar' else 'ar'
    raw_query = request.META.get('QUERY_STRING', '')
    codes = [code for code, _ in settings.LANGUAGES]
    return {
        'indexable': is_indexable(request),
        'canonical': f'{base}{path}{query}',
        'alternates': [(code, f'{base}{swap_language(path, code)}{query}') for code in codes],
        # Without a language prefix the site redirects to the visitor's own language.
        'x_default': f"{base}/{swap_language(path, 'en')[4:]}{query}",
        'switch_lang': other,
        'switch_url': swap_language(path, other) + (f'?{raw_query}' if raw_query else ''),
        'default_image': base + static('shop/img/og-default.jpg'),
    }


class RobotsHeaderMiddleware:
    """Send X-Robots-Tag: noindex for private pages, filters, HTMX fragments and JSON."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        match = getattr(request, 'resolver_match', None)
        # Media files and robots.txt/sitemap have no namespace and are left alone.
        if match and match.namespaces and not is_indexable(request):
            response['X-Robots-Tag'] = 'noindex'
        return response


# --- Page text ---------------------------------------------------------------

def _shorten(text, length=155):
    return Truncator(' '.join(text.split())).chars(length)


def _money(value, lang):
    number = f'{value:,.2f}'.removesuffix('.00')
    return f'{number} جنيه' if lang == 'ar' else f'EGP {number}'


def local_name(obj, lang):
    return (getattr(obj, 'name_ar', '') or obj.name) if lang == 'ar' else obj.name


def home_meta(lang):
    if lang == 'ar':
        return {
            'page_title': 'اكسسوارات لاب توب وموبايل في مصر | Lap Link',
            'page_description': 'شنط لاب توب وشواحن وكابلات وباور بانك وماوس وراوترات وتابلت رسم. '
                                '3 فروع في القاهرة، أو اطلب أونلاين وادفع عند الاستلام.',
            'page_h1': 'اكسسوارات لاب توب وموبايل في مصر',
        }
    return {
        'page_title': 'Laptop & Mobile Accessories in Egypt | Lap Link',
        'page_description': 'Laptop bags, chargers, cables, power banks, mice, routers and drawing tablets. '
                            '3 shops in Cairo, or order online and pay on delivery.',
        'page_h1': 'Laptop & Mobile Accessories in Egypt',
    }


def bundles_meta(lang, count=0):
    if lang == 'ar':
        return {
            'page_title': f'باقات وعروض التوفير في مصر | {SITE_NAME}',
            'page_description': (
                'تصفح باقات وعروض التوفير الجاهزة من Lap Link بأسعار أقل من الشراء المنفصل. '
                'اطلب أونلاين وادفع عند الاستلام أو بإنستاباي.'
            ),
            'page_h1': 'الباقات والعروض',
            'page_intro': 'باقات جاهزة بسعر أوفر — اطلبها أونلاين وادفع عند الاستلام أو بإنستاباي.',
        }
    return {
        'page_title': f'Value Bundles & Offers in Egypt | {SITE_NAME}',
        'page_description': (
            'Shop curated multi-item bundles and value offers at Lap Link for less than buying separately. '
            'Order online with cash on delivery or InstaPay.'
        ),
        'page_h1': 'Bundles & Offers',
        'page_intro': 'Curated multi-item bundles at special savings. Order online with cash on delivery or InstaPay.',
    }


def listing_meta(lang, category=None, subcategory=None, brand=None, count=0, page=1):
    """Title, description, H1, intro and FAQ for a catalog, category, subcategory or brand page."""
    ar = lang == 'ar'
    content = None
    if subcategory:
        content = SUBCATEGORIES.get(subcategory.slug)
    elif category:
        content = CATEGORIES.get(category.slug.lower())

    if content:
        entry = content[lang]
        h1, intro, faq = entry['h1'], entry['intro'], [entry['faq'], *COMMON_FAQ[lang]]
    elif brand:
        name = f'{BRANDS_AR[brand.slug]} {brand.name}' if ar and brand.slug in BRANDS_AR else brand.name
        h1 = f'منتجات {name}' if ar else f'{name} Products'
        intro = (f'{count} منتج من {name} في Lap Link بالأسعار الحالية بالجنيه المصري.' if ar else
                 f'{count} {name} products at Lap Link, with current prices in Egyptian pounds.')
        faq = COMMON_FAQ[lang]
    elif category:
        h1 = local_name(subcategory or category, lang)
        intro = (f'تصفح {h1} في Lap Link بالأسعار الحالية بالجنيه المصري.' if ar else
                 f'Browse {h1} at Lap Link, with current prices in Egyptian pounds.')
        faq = COMMON_FAQ[lang]
    else:
        h1 = 'كل اكسسوارات اللاب توب والموبايل' if ar else 'All Laptop & Mobile Accessories'
        intro = ('شنط لاب توب وشواحن وكابلات وباور بانك واكسسوارات كمبيوتر وراوترات وتابلت رسم في مكان واحد.' if ar else
                 'Laptop bags, chargers, cables, power banks, computer accessories, routers and drawing tablets in one place.')
        faq = []

    title = f'{h1} في مصر – الأسعار' if ar else f'{h1} in Egypt – Prices'
    if page > 1:
        title += f' – صفحة {page}' if ar else f' – Page {page}'
        faq = []  # keep the FAQ on page 1 only
    pay = 'دفع عند الاستلام أو إنستاباي.' if ar else 'Cash on delivery or InstaPay.'
    return {
        'page_title': f'{title} | {SITE_NAME}',
        'page_description': f'{_shorten(intro, 125)} {pay}',
        'page_h1': h1,
        'page_intro': intro,
        'page_faq': faq,
    }


def product_meta(product, lang):
    name, price = product.display_name, _money(product.current_price, lang)
    title = f'سعر {name} في مصر' if lang == 'ar' else f'{name} Price in Egypt'
    if len(title) <= 60:
        title += f' | {SITE_NAME}'
    lead = (f'{name} بسعر {price}. الدفع عند الاستلام أو إنستاباي.' if lang == 'ar' else
            f'{name} for {price}. Cash on delivery or InstaPay.')
    return {'page_title': title, 'page_description': _shorten(f'{lead} {product.display_description}')}


# --- Structured data -----------------------------------------------------------

def organization_ld(request):
    base = site_url(request)
    return [
        {
            '@context': 'https://schema.org', '@type': 'Organization', '@id': f'{base}/#organization',
            'name': SITE_NAME, 'url': f'{base}/', 'logo': base + static('shop/img/icon-192.png'),
            'contactPoint': {'@type': 'ContactPoint', 'telephone': PHONE, 'contactType': 'customer service',
                             'areaServed': 'EG', 'availableLanguage': ['ar', 'en']},
        },
        {
            '@context': 'https://schema.org', '@type': 'WebSite', 'name': SITE_NAME, 'url': f'{base}/',
            'inLanguage': ['ar', 'en'], 'publisher': {'@id': f'{base}/#organization'},
        },
    ]


def breadcrumb_ld(request, crumbs):
    """crumbs: (name, path) pairs, in the order shown on the page."""
    base = site_url(request)
    return {
        '@context': 'https://schema.org', '@type': 'BreadcrumbList',
        'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': name, 'item': base + path}
                            for i, (name, path) in enumerate(crumbs, 1)],
    }


def catalog_crumbs(lang, category=None, subcategory=None, brand=None, product=None):
    ar = lang == 'ar'
    crumbs = [('الرئيسية' if ar else 'Home', reverse('shop:home')),
              ('الكتالوج' if ar else 'Catalog', reverse('shop:product_list'))]
    crumbs += [(local_name(o, lang), o.get_absolute_url()) for o in (category, subcategory) if o]
    if brand:
        crumbs.append((brand.name, brand.get_absolute_url()))
    if product:
        crumbs.append((product.display_name, product.get_absolute_url()))
    return crumbs


def product_ld(request, product, review_count=0, average=0):
    """Product + Offer. Only values the visitor can see on the page."""
    base = site_url(request)
    url = base + product.get_absolute_url()
    data = {
        '@context': 'https://schema.org', '@type': 'Product', '@id': f'{url}#product',
        'name': product.display_name, 'url': url,
        'offers': {
            '@type': 'Offer', 'url': url, 'priceCurrency': 'EGP', 'price': str(product.current_price),
            'availability': 'https://schema.org/' + ('InStock' if product.stock_quantity > 0 else 'OutOfStock'),
            'seller': {'@id': f'{base}/#organization'},
        },
    }
    if product.display_description:
        data['description'] = product.display_description
    if product.brand:
        data['brand'] = {'@type': 'Brand', 'name': product.brand.name}
    images = [product.image.url] if product.image else []
    images += [i.image.url for i in product.images.all()]
    if images:
        data['image'] = [base + u if u.startswith('/') else u for u in images]
    if review_count:
        data['aggregateRating'] = {'@type': 'AggregateRating', 'ratingValue': str(average),
                                   'reviewCount': review_count}
    return data


def branch_ld(request, branch, lang):
    """Only confirmed facts: phone, hours, street and map position are left out when unknown."""
    base = site_url(request)
    street = branch.get('street', {}).get(lang)
    data = {
        '@context': 'https://schema.org', '@type': 'ElectronicsStore',
        'name': f"{SITE_NAME} – {branch['name'][lang]}",
        'url': base + reverse('shop:branch_detail', args=[branch['slug']]),
        'image': base + static('shop/img/og-default.jpg'),
        'parentOrganization': {'@id': f'{base}/#organization'},
        'address': {'@type': 'PostalAddress',
                    'streetAddress': ', '.join(filter(None, [branch['name'][lang], street])),
                    'addressLocality': branch['area'][lang], 'addressRegion': branch['governorate'][lang],
                    'addressCountry': 'EG'},
        'hasMap': branch['maps_url'],
    }
    if branch.get('phone'):
        data['telephone'] = branch['phone']
    if branch.get('hours'):
        data['openingHoursSpecification'] = [
            {'@type': 'OpeningHoursSpecification', 'dayOfWeek': days, 'opens': opens, 'closes': closes}
            for days, opens, closes in branch['hours']]
    if branch.get('geo'):
        lat, lng = branch['geo']
        data['geo'] = {'@type': 'GeoCoordinates', 'latitude': lat, 'longitude': lng}
    return data
