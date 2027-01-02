from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render, get_object_or_404
from django.db.models import Q
from django.urls import reverse
from django.utils.translation import gettext as _
from . import seo
from .branches import BRANCHES, localized
from .models import Brand, Category, Product, SubCategory, Wishlist
from .seo_content import INFO_PAGES, SUBCATEGORIES
from .utils import ai_allowed, allow, client_ip, parse_int, parse_price


def healthz(request):
    """Railway only sends traffic to a new version once this returns 200."""
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
    return HttpResponse('ok', content_type='text/plain')


def public_media(request, path):
    """
    Uploaded product, banner and brand images. Everything else in the media folder
    (payment receipts, backups, possibly the database) is private and returns 404.
    """
    from posixpath import normpath
    from django.views.static import serve
    path = normpath(path)
    if not path.startswith(settings.PUBLIC_MEDIA_PREFIXES):
        raise Http404
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    response['Cache-Control'] = 'public, max-age=2592000'  # a replaced image gets a new name
    return response


def home_tabs():
    """The product tabs on the home page. Products are only fetched for the tab being shown."""
    from django.utils import timezone

    # 1. Featured Products (up to 8 items, graceful fallback)
    def featured_products():
        items = list(
            Product.objects.filter(available=True, is_featured=True)
            .select_related('category', 'subcategory', 'brand')
            .order_by('-id')[:8]
        )
        if len(items) < 8:
            extra_prods = (
                Product.objects.filter(available=True)
                .exclude(id__in=[p.id for p in items])
                .select_related('category', 'subcategory', 'brand')
                .order_by('-id')[:8 - len(items)]
            )
            items.extend(list(extra_prods))
        return items

    # 2. Hot Deals / On Sale (with fallback to best-priced available items)
    def deals_products():
        now = timezone.now()
        items = list(
            Product.objects.filter(
                available=True,
                sale_price__isnull=False,
                sale_start__lte=now,
                sale_end__gte=now,
            )
            .select_related('category', 'subcategory', 'brand')
            .order_by('-id')[:8]
        )
        if len(items) < 4:
            extra_deals = (
                Product.objects.filter(available=True)
                .exclude(id__in=[p.id for p in items])
                .select_related('category', 'subcategory', 'brand')
                .order_by('price')[:8 - len(items)]
            )
            items.extend(list(extra_deals))
        return items

    # 3. Category Tabs Queries (up to 8 products each)
    power_products = (
        Product.objects.filter(available=True)
        .filter(
            Q(name__icontains='charger')
            | Q(name__icontains='cable')
            | Q(name__icontains='gan')
            | Q(name__icontains='power bank')
            | Q(name__icontains='powerbank')
            | Q(name__icontains='power strip')
            | Q(name__icontains='adapter')
            | Q(name__icontains='20w')
            | Q(name__icontains='30w')
            | Q(name__icontains='45w')
            | Q(name__icontains='65w')
            | Q(name__icontains='100w')
            | Q(name__icontains='140w')
        )
        .exclude(name__icontains='lark')
        .exclude(name__icontains='mic')
        .exclude(name__icontains='headphone')
        .exclude(name__icontains='earbud')
        .select_related('category', 'subcategory', 'brand')
        .order_by('-id')[:8]
    )

    bag_products = (
        Product.objects.filter(available=True)
        .filter(
            Q(category__slug__iexact='bags')
            | Q(name__icontains='backpack')
            | Q(name__icontains='sleeve')
            | Q(name__icontains='bange')
            | Q(name__icontains='bag')
        )
        .select_related('category', 'subcategory', 'brand')
        .order_by('-id')[:8]
    )

    desk_products = (
        Product.objects.filter(available=True)
        .filter(
            Q(category__slug__in=['Computer-accessories', 'graphic-tablet'])
            | Q(name__icontains='mouse')
            | Q(name__icontains='keyboard')
            | Q(name__icontains='tablet')
            | Q(name__icontains='hub')
            | Q(name__icontains='stand')
        )
        .select_related('category', 'subcategory', 'brand')
        .order_by('-id')[:8]
    )

    network_products = (
        Product.objects.filter(available=True)
        .filter(
            Q(category__slug__iexact='Network')
            | Q(name__icontains='router')
            | Q(name__icontains='mesh')
            | Q(name__icontains='tp-link')
            | Q(name__icontains='wifi')
        )
        .select_related('category', 'subcategory', 'brand')
        .order_by('-id')[:8]
    )

    creator_products = (
        Product.objects.filter(available=True)
        .filter(
            Q(category__slug__iexact='graphic-tablet')
            | Q(subcategory__slug__in=['content-creation', 'wireless-mics-audio'])
            | Q(name__icontains='tablet')
            | Q(name__icontains='osmo')
            | Q(name__icontains='tripod')
            | Q(name__icontains='lark')
            | Q(name__icontains='microphone')
        )
        .select_related('category', 'subcategory', 'brand')
        .order_by('-id')[:8]
    )

    # 4. Single Source of Truth Configuration for Homepage Product Tabs (Real Product Photos)
    catalog_url = reverse('shop:product_list')
    mobile_cat_url = reverse('shop:product_list_by_category', args=['mobile-accessories'])

    return [
        {
            'key': 'featured',
            'image': 'img/categories/chargers.webp',
            'label_en': 'Most Popular',
            'label_ar': 'الأكثر طلباً',
            'products': featured_products,
            'more_url': catalog_url,
        },
        {
            'key': 'bags',
            'image': 'img/categories/backpacks.webp',
            'label_en': 'Bags & Sleeves',
            'label_ar': 'شنط وجرابات لابتوب',
            'products': bag_products,
            'more_url': reverse('shop:product_list_by_category', args=['bags']),
        },
        {
            'key': 'power',
            'image': 'img/categories/chargers.webp',
            'label_en': 'Chargers, Power & Cables',
            'label_ar': 'شواحن وباور بانك وكابلات',
            'products': power_products,
            'more_url': f"{mobile_cat_url}?subcategory=chargers-gan,power-banks,cables-adapters",
        },
        {
            'key': 'desk',
            'image': 'img/categories/mouse.webp',
            'label_en': 'Mice, Keyboards & Desk Gear',
            'label_ar': 'ماوس وكيبورد وإكسسوارات المكتب',
            'products': desk_products,
            'more_url': reverse('shop:product_list_by_category', args=['Computer-accessories']),
        },
        {
            'key': 'creators',
            'image': 'img/categories/tablets.webp',
            'label_en': 'Tablets, Gimbals & Mics',
            'label_ar': 'تابلت رسم ومعدات تصوير ومايكات',
            'products': creator_products,
            'more_url': f"{mobile_cat_url}?subcategory=content-creation,wireless-mics-audio",
        },
        {
            'key': 'network',
            'image': 'img/categories/routers.webp',
            'label_en': 'Routers & Networking',
            'label_ar': 'راوترات وشبكات',
            'products': network_products,
            'more_url': reverse('shop:product_list_by_category', args=['Network']),
        },
        {
            'key': 'deals',
            'image': 'img/categories/earbuds.webp',
            'label_en': 'Best Value & Deals',
            'label_ar': 'أفضل العروض',
            'products': deals_products,
            'more_url': f"{catalog_url}?sort=price_asc",
        },
    ]


def home_tab(request, key):
    """One product tab, loaded when it is clicked."""
    tab = next((t for t in home_tabs() if t['key'] == key), None)
    if not tab:
        raise Http404
    return render(request, 'shop/partials/home_tab.html', {'tab': tab, 'wishlisted_product_ids': wishlisted_ids(request)})


def wishlisted_ids(request):
    if not request.user.is_authenticated:
        return set()
    return set(Wishlist.objects.filter(user=request.user).values_list('product_id', flat=True))


def home(request):
    """Display the UX-first home page with instant search, categories, brands, and modular product tabs."""
    from .models import Banner

    def sub_url(category, subcategory):
        return reverse('shop:product_list_by_subcategory', args=[category, subcategory])

    # 5. Single Source of Truth for Quick Search Pills (Real Miniature Product Photos)
    bags_cat_url = reverse('shop:product_list_by_category', args=['bags'])
    net_cat_url = reverse('shop:product_list_by_category', args=['Network'])
    apple_cat_url = reverse('shop:product_list_by_category', args=['APPLE'])
    graphic_cat_url = reverse('shop:product_list_by_category', args=['graphic-tablet'])
    quick_searches = [
        {'image': 'img/categories/tablets.webp', 'label_en': 'Apple & iPad', 'label_ar': 'آيباد وأجهزة أبل', 'query': 'ipad', 'url': apple_cat_url},
        {'image': 'img/categories/backpacks.webp', 'label_en': 'Laptop Backpacks', 'label_ar': 'شنط لابتوب', 'query': 'backpack', 'url': bags_cat_url},
        {'image': 'img/categories/chargers.webp', 'label_en': 'Fast Chargers', 'label_ar': 'شاحن سريع', 'query': 'charger', 'url': sub_url('mobile-accessories', 'chargers-gan')},
        {'image': 'img/categories/headphones.webp', 'label_en': 'Headphones & Audio', 'label_ar': 'سماعات', 'query': 'headphone', 'url': sub_url('Computer-accessories', 'headsets')},
        {'image': 'img/categories/cables.webp', 'label_en': 'Type-C Cables', 'label_ar': 'كابل تايب سي', 'query': 'usb-c', 'url': sub_url('mobile-accessories', 'cables-adapters')},
        {'image': 'img/categories/mouse.webp', 'label_en': 'Wireless Mouse', 'label_ar': 'ماوس لاسلكي', 'query': 'mouse', 'url': sub_url('Computer-accessories', 'mice')},
        {'image': 'img/categories/routers.webp', 'label_en': 'Wi-Fi Routers', 'label_ar': 'راوترات', 'query': 'router', 'url': net_cat_url},
        {'image': 'img/categories/stands.webp', 'label_en': 'Gimbals & Mics', 'label_ar': 'جيمبال ومايكات', 'query': 'dji', 'url': sub_url('mobile-accessories', 'content-creation')},
        {'image': 'img/categories/earbuds.webp', 'label_en': 'Wireless Earbuds', 'label_ar': 'ايربودز', 'query': 'earbuds', 'url': sub_url('mobile-accessories', 'wireless-mics-audio')},
        {'image': 'img/categories/tablets.webp', 'label_en': 'Drawing Tablets', 'label_ar': 'تابلت رسم', 'query': 'huion', 'url': graphic_cat_url},
    ]

    brands = list(Brand.objects.filter(products__available=True).distinct()[:16])
    if len(brands) < 8:
        existing_ids = {b.id for b in brands}
        additional = list(Brand.objects.exclude(id__in=existing_ids)[:16 - len(brands)])
        brands.extend(additional)

    total_catalog_count = Product.objects.filter(available=True).count()
    featured_bundles = list(
        Product.objects.filter(available=True, is_bundle=True)
        .select_related('category', 'brand')
        .prefetch_related('bundle_items__product')
        .order_by('-is_featured', '-id')[:6]
    )

    return render(request, 'shop/home.html', {
        'banners': Banner.objects.filter(active=True),
        'catalog_tabs': home_tabs(),
        'quick_searches': quick_searches,
        'brands': brands,
        'featured_bundles': featured_bundles,
        'total_catalog_count': total_catalog_count,
        'wishlisted_product_ids': wishlisted_ids(request),
        'jsonld': [*seo.organization_ld(request), *(seo.branch_ld(request, b, request.LANGUAGE_CODE) for b in BRANCHES)],
        **seo.home_meta(request.LANGUAGE_CODE),
    })


def bundle_list(request):
    """Dedicated listing page for multi-item bundle offers."""
    bundles = list(
        Product.objects.filter(available=True, is_bundle=True)
        .select_related('category', 'subcategory', 'brand')
        .prefetch_related('bundle_items__product')
        .order_by('-is_featured', '-id')
    )
    lang = request.LANGUAGE_CODE
    meta = seo.bundles_meta(lang, count=len(bundles))
    crumbs = [
        ('الرئيسية' if lang == 'ar' else 'Home', reverse('shop:home')),
        (meta['page_h1'], reverse('shop:bundle_list')),
    ]
    return render(request, 'shop/bundles.html', {
        'bundles': bundles,
        'wishlisted_product_ids': wishlisted_ids(request),
        'jsonld': [seo.breadcrumb_ld(request, crumbs)],
        **meta,
    })


def about(request):
    ar = request.LANGUAGE_CODE == 'ar'
    return render(request, 'shop/about.html', {
        'page_title': 'عن Lap Link – 3 فروع لاكسسوارات اللاب توب في القاهرة' if ar else 'About Lap Link – 3 Laptop Accessory Shops in Cairo',
        'page_description': (
            'Lap Link متجر اكسسوارات لاب توب وموبايل في مصر، 3 فروع في مصر الجديدة والقاهرة الجديدة. واتساب 01009019079.'
            if ar else
            'Lap Link sells laptop and mobile accessories in Egypt, with 3 shops in Heliopolis and New Cairo. WhatsApp 01009019079.'),
        'product_count': Product.objects.filter(available=True).count(),
        'jsonld': [*seo.organization_ld(request), *(seo.branch_ld(request, b, request.LANGUAGE_CODE) for b in BRANCHES)],
    })


def info_page(request, page):
    """Shipping, privacy and terms. Drafts stay hidden on the live site until approved."""
    content = INFO_PAGES[page][request.LANGUAGE_CODE]
    is_draft = content['draft'] and not settings.LEGAL_PAGES_APPROVED
    if is_draft and not settings.DEBUG:
        raise Http404
    request.seo_noindex = is_draft
    return render(request, 'shop/info.html', {
        'info': content, 'is_draft': is_draft,
        'page_title': f"{content['title']} | {seo.SITE_NAME}",
        'page_description': content['description'],
    })


def branches(request):
    """All shops on one page."""
    ar = request.LANGUAGE_CODE == 'ar'
    return render(request, 'shop/branches.html', {
        'page_title': 'فروع Lap Link في القاهرة | اكسسوارات لاب توب وموبايل' if ar else 'Lap Link Branches in Cairo | Laptop Accessories',
        'page_description': (
            '3 فروع في القاهرة: مول سوق العصر في مصر الجديدة، وكمبيوتر مول ومول البستان 2 في القاهرة الجديدة.' if ar else
            '3 shops in Cairo: Souq El-Asr Mall in Heliopolis, and Computer Mall and Al Bostan 2 Mall in New Cairo.'),
        'page_h1': '3 فروع في القاهرة.' if ar else '3 shops in Cairo.',
        'page_intro': (
            'زورنا في مصر الجديدة أو القاهرة الجديدة، أو اطلب أونلاين.' if ar else
            'Visit us in Heliopolis or New Cairo, or order online.'),
        'jsonld': [seo.branch_ld(request, b, request.LANGUAGE_CODE) for b in BRANCHES],
    })


def branch_detail(request, slug):
    """One page per shop. Branches are defined in shop/branches.py."""
    source = next((b for b in BRANCHES if b['slug'] == slug), None)
    if not source:
        raise Http404
    lang = request.LANGUAGE_CODE
    branch = localized(source, lang)
    day_names = {'Saturday': 'السبت', 'Sunday': 'الأحد', 'Monday': 'الاثنين', 'Tuesday': 'الثلاثاء',
                 'Wednesday': 'الأربعاء', 'Thursday': 'الخميس', 'Friday': 'الجمعة'}
    def clock(value):  # '00:00' -> '12 AM', Arabic '12 ص'
        h, m = map(int, value.split(':'))
        half = ('م' if h >= 12 else 'ص') if lang == 'ar' else ('PM' if h >= 12 else 'AM')
        return f"{h % 12 or 12}{f':{m:02d}' if m else ''} {half}"

    def day_label(days):
        if len(days) == 7:
            return 'كل يوم' if lang == 'ar' else 'Every day'
        return '، '.join(day_names[d] for d in days) if lang == 'ar' else ', '.join(days)

    hours = [(day_label(days), clock(opens), clock(closes)) for days, opens, closes in source.get('hours', [])]
    return render(request, 'shop/branch.html', {
        'branch': branch,
        'hours': hours,
        'other_branches': [localized(b, lang) for b in BRANCHES if b is not source],
        'map_src': 'https://maps.google.com/maps?q={},{}&z=16&hl={}&output=embed'.format(*branch['geo'], lang) if branch['geo'] else '',
        'page_title': (f"Lap Link {branch['name']} – اكسسوارات لاب توب في {branch['area']}" if lang == 'ar' else
                       f"Lap Link {branch['name']} – Laptop Accessories in {branch['area']}"),
        'page_description': (f"فرع Lap Link: {branch['address']}. اكسسوارات لاب توب وموبايل. الاتجاهات على خرائط جوجل." if lang == 'ar' else
                             f"Lap Link shop at {branch['address']}. Laptop and mobile accessories. Get directions on Google Maps."),
        'jsonld': [seo.branch_ld(request, source, lang)],
    })


def robots_txt(request):
    """Block only endpoints that aren't pages. Pages with noindex must stay crawlable."""
    lines = [
        'User-agent: *',
        'Disallow: /manage_store/',
        'Disallow: /anymail/',
        'Disallow: /healthz',
        'Disallow: /*/search/autocomplete/',
        'Disallow: /*/tech-finder/',
        'Disallow: /*/home-tab/',
        'Disallow: /*/battle/specs/',
        'Disallow: /*/battle/ai-verdict/',
        '',
        f'Sitemap: {seo.site_url(request)}/sitemap.xml',
    ]
    return HttpResponse('\n'.join(lines) + '\n', content_type='text/plain')


from django.db.models import Q
from django.utils import timezone

CATEGORY_ALIASES = {
    'apple': 'APPLE',
    'ipad': 'APPLE',
    'ipad-devices': 'APPLE',
    'bags': 'bags',
    'laptop-bags': 'bags',
    'backpacks': 'bags',
    'sleeves': 'bags',
    'computer-accessories': 'Computer-accessories',
    'computer': 'Computer-accessories',
    'pc-accessories': 'Computer-accessories',
    'mobile-accessories': 'mobile-accessories',
    'mobile': 'mobile-accessories',
    'chargers': 'mobile-accessories',
    'network': 'Network',
    'routers': 'Network',
    'router': 'Network',
    'wifi': 'Network',
    'graphic-tablet': 'graphic-tablet',
    'tablets': 'graphic-tablet',
    'tablet': 'graphic-tablet',
    'drawing-tablet': 'graphic-tablet',
    'bundle': 'bundles',
    'bundles': 'bundles',
    'offers': 'bundles',
}

# Any of these in the URL makes a filtered copy of a page, which stays out of Google.
FILTER_PARAMS = ('q', 'subcategory', 'brand', 'min_price', 'max_price', 'on_sale', 'in_stock', 'min_rating', 'sort')


def find_category(slug):
    """Exact slug first, then a known alias or a different letter case."""
    return (Category.objects.filter(slug=slug).first()
            or Category.objects.filter(slug__iexact=CATEGORY_ALIASES.get(slug.lower(), slug)).first())


def catalog_redirect(request, slug, subcategory_slug):
    """Send old and alternative catalog URLs to the one real URL. None when already there."""
    if slug:
        category = find_category(slug)
        if not category:
            if slug.lower() in CATEGORY_ALIASES:  # a real category that is empty right now
                return redirect('shop:product_list')
            raise Http404
        if subcategory_slug and not category.subcategories.filter(slug=subcategory_slug).exists():
            if subcategory_slug in SUBCATEGORIES:  # a real type with no products right now
                return redirect(category)
            raise Http404
    else:
        category = None

    params = request.GET.copy()
    for key in list(params):  # the filter form also submits its empty fields
        values = [v for v in params.getlist(key) if v.strip()]
        if values:
            params.setlist(key, values)
        else:
            del params[key]

    target = None
    if slug and category.slug != slug:
        target = reverse('shop:product_list_by_subcategory', args=[category.slug, subcategory_slug]) \
            if subcategory_slug else category.get_absolute_url()

    # ?category=bags -> /catalog/bags/
    if not slug and 'category' in params:
        category = find_category(params.pop('category')[-1])
        if category:
            target = category.get_absolute_url()

    # ?subcategory=power-banks -> /catalog/mobile-accessories/power-banks/
    wanted = params.get('subcategory', '')
    if wanted and ',' not in wanted and not subcategory_slug:
        matches = SubCategory.objects.filter(slug=wanted).select_related('category')
        subcategory = (matches.filter(category=category) if category else matches).first()
        if subcategory:
            del params['subcategory']
            target = subcategory.get_absolute_url()

    # ?brand=anker on its own -> /brand/anker/
    brands = params.getlist('brand')
    if not category and len(brands) == 1 and not (set(params) - {'brand', 'page'}):
        brand = Brand.objects.filter(slug=brands[0], products__available=True).first()
        if brand:
            del params['brand']
            target = brand.get_absolute_url()

    if target:
        query = params.urlencode()
        return redirect(f'{target}?{query}' if query else target, permanent=True)


def product_list(request, category_slug=None, subcategory_slug=None, brand_slug=None):
    """List products by category, subcategory or brand, with optional GET filters."""
    if not brand_slug:
        response = catalog_redirect(request, category_slug, subcategory_slug)
        if response:
            return response
    category = None
    categories = Category.objects.prefetch_related('subcategories', 'brands').all()
    from django.db.models import Avg, Case, DecimalField, F, IntegerField, Sum, When
    now = timezone.now()
    effective_price_expr = Case(
        When(
            sale_price__isnull=False,
            sale_start__lte=now,
            sale_end__gte=now,
            then=F('sale_price'),
        ),
        default=F('price'),
        output_field=DecimalField(max_digits=10, decimal_places=2),
    )
    products = (
        Product.objects.filter(available=True)
        .select_related('category', 'subcategory', 'brand')
        .annotate(avg_rating=Avg('reviews__rating'), effective_price=effective_price_expr)
    )

    page_brand = None
    if brand_slug:
        page_brand = get_object_or_404(Brand.objects.filter(products__available=True).distinct(), slug=brand_slug)
    if category_slug:
        category = Category.objects.get(slug=category_slug)
        products = products.filter(category=category)

    # Subcategory Filter (supports comma-separated multi-subcategory slugs e.g. ?subcategory=mice,keyboards)
    selected_subcategory = subcategory_slug or request.GET.get('subcategory', '').strip()
    selected_subcategories = [s.strip() for s in selected_subcategory.split(',') if s.strip()]
    active_subcategory_obj = None
    if selected_subcategories and not category:
        first_sub = SubCategory.objects.filter(slug__in=selected_subcategories).select_related('category').first()
        if first_sub:
            category = first_sub.category
            products = products.filter(category=category)
    if len(selected_subcategories) == 1:
        sub_qs = SubCategory.objects.filter(slug=selected_subcategories[0])
        if category:
            sub_qs = sub_qs.filter(category=category)
        active_subcategory_obj = sub_qs.first()

    # 1. Search Query (smart hybrid search)
    query = request.GET.get('q', '').strip()
    search_scope_expanded = False
    if query:
        from .search import search as smart_search
        result = smart_search(
            query,
            category=category,
            subcategory_slug=selected_subcategories[0] if len(selected_subcategories) == 1 else None
        )
        if result.scope_expanded:
            # Re-base queryset on the whole store (dropping initial category filter)
            products = (
                Product.objects.filter(available=True)
                .select_related('category', 'subcategory', 'brand')
                .annotate(avg_rating=Avg('reviews__rating'), effective_price=effective_price_expr)
            )
            search_scope_expanded = True
        products = products.filter(id__in=result.ids)
        relevance_order = result.ids
    else:
        relevance_order = None

    # 2. Subcategory Filter
    if selected_subcategories and not search_scope_expanded:
        products = products.filter(subcategory__slug__in=selected_subcategories)

    # 3. Brands List (Multi-select - ignore empty values)
    selected_brands = [brand_slug] if brand_slug else [b for b in request.GET.getlist('brand') if b and b.strip()]
    if selected_brands:
        products = products.filter(brand__slug__in=selected_brands)

    # 3. Price Range
    min_price = parse_price(request.GET.get('min_price'))
    max_price = parse_price(request.GET.get('max_price'))
    if min_price is not None:
        products = products.filter(effective_price__gte=min_price)
    if max_price is not None:
        products = products.filter(effective_price__lte=max_price)

    # 4. Flags (On Sale, In Stock)
    if request.GET.get('on_sale') == 'true':
        products = products.filter(
            sale_price__isnull=False,
            sale_start__lte=now,
            sale_end__gte=now
        )

    if request.GET.get('in_stock') == 'true':
        products = products.filter(stock_quantity__gt=0)

    # 5. Rating Filter
    min_rating = parse_int(request.GET.get('min_rating'))
    if min_rating is not None:
        products = products.filter(avg_rating__gte=min_rating)

    # 6. Sorting
    sort_by = request.GET.get('sort', '')
    if sort_by == 'price_asc':
        products = products.order_by('effective_price')
    elif sort_by == 'price_desc':
        products = products.order_by('-effective_price')
    elif sort_by == 'newest':
        products = products.order_by('-created')
    elif sort_by == 'rating':
        products = products.order_by('-avg_rating', '-created')
    elif relevance_order:
        preserved = Case(
            *[When(id=pid, then=pos) for pos, pid in enumerate(relevance_order)],
            output_field=IntegerField()
        )
        products = products.order_by(preserved)
    else:
        products = products.order_by('-id') # Default ordering

    brands_qs = Brand.objects.filter(products__available=True)
    if category:
        brands_qs = brands_qs.filter(products__category=category)
    if selected_subcategories and not search_scope_expanded:
        brands_qs = brands_qs.filter(products__subcategory__slug__in=selected_subcategories)
    brands = brands_qs.distinct().order_by('name')

    # Calculate total quantity of items currently in stock without review JOIN inflation
    total_stock_count = (
        Product.objects.filter(id__in=products.values('id'), stock_quantity__gt=0)
        .aggregate(total=Sum('stock_quantity'))['total']
        or 0
    )

    # 7. Pagination (12 products per page for optimal performance)
    from django.core.paginator import Paginator, InvalidPage
    paginator = Paginator(products, 12)
    try:
        products_page = paginator.page(request.GET.get('page') or 1)
    except InvalidPage:
        raise Http404

    # Filtered, empty and very small listings stay out of Google
    request.seo_noindex = (
        any(request.GET.get(p, '').strip() for p in FILTER_PARAMS)
        or not paginator.count
        or bool(page_brand and paginator.count < seo.MIN_BRAND_PRODUCTS)
    )
    lang = request.LANGUAGE_CODE
    page_subcategory = active_subcategory_obj if subcategory_slug else None
    if page_subcategory:
        list_url = page_subcategory.get_absolute_url()
    elif category:
        list_url = category.get_absolute_url()
    else:
        list_url = reverse('shop:product_list')

    return render(request, 'shop/product/list.html', {
        **seo.listing_meta(lang, category, active_subcategory_obj, page_brand, paginator.count, products_page.number),
        'jsonld': [seo.breadcrumb_ld(request, seo.catalog_crumbs(lang, category, active_subcategory_obj, page_brand))],
        'list_url': list_url,
        'page_brand': page_brand,
        'page_subcategory': page_subcategory,
        'category': category,
        'categories': categories,
        'brands': brands,
        'products': products_page,
        'selected_brands': selected_brands,
        'selected_subcategory': selected_subcategory,
        'selected_subcategories': selected_subcategories,
        'active_subcategory_obj': active_subcategory_obj,
        'wishlisted_product_ids': wishlisted_ids(request),
        'total_stock_count': total_stock_count,
        'search_query': query,
        'search_scope_expanded': search_scope_expanded,
    })


def product_detail(request, id, slug):
    """Display a single product with add-to-cart form."""
    product = get_object_or_404(
        Product.objects.select_related('category', 'subcategory', 'brand').prefetch_related('images', 'bundle_items__product'),
        id=id, available=True
    )
    if product.slug != slug:
        return redirect('shop:product_detail', id=product.id, slug=product.slug, permanent=True)
    # Import here to avoid circular imports
    from cart.forms import CartAddProductForm
    cart_product_form = CartAddProductForm()

    in_wishlist = False
    if request.user.is_authenticated:
        in_wishlist = Wishlist.objects.filter(user=request.user, product=product).exists()

    # Verified buyers (exclude cancelled orders)
    from orders.models import OrderItem
    verified_user_ids = set(
        OrderItem.objects.filter(product=product, order__user__isnull=False)
        .exclude(order__status='cancelled')
        .values_list('order__user_id', flat=True)
    )
    can_review = request.user.id in verified_user_ids

    from .forms import ReviewForm
    review_form = ReviewForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST':
        if not can_review:
            messages.error(request, _('Only customers who bought this product can review it.'))
            return redirect(product)
        if review_form.is_valid():
            from .models import Review
            Review.objects.get_or_create(product=product, user=request.user, defaults=review_form.cleaned_data)
            return redirect(product)

    reviews = product.reviews.select_related('user').all()
    user_has_reviewed = False
    if request.user.is_authenticated:
        user_has_reviewed = reviews.filter(user=request.user).exists()

    # Rating breakdown calculation
    from django.db.models import Count
    rating_counts = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
    counts_qs = reviews.values('rating').annotate(c=Count('id'))
    for row in counts_qs:
        rating_counts[row['rating']] = row['c']
        
    total_reviews = reviews.count()
    rating_percentages = {}
    for r in range(1, 6):
        pct = (rating_counts[r] / total_reviews * 100) if total_reviews > 0 else 0
        rating_percentages[r] = round(pct)

    lang = request.LANGUAGE_CODE
    return render(request, 'shop/product/detail.html', {
        **seo.product_meta(product, lang),
        'jsonld': [
            seo.product_ld(request, product, total_reviews, product.average_rating),
            seo.breadcrumb_ld(request, seo.catalog_crumbs(lang, product.category, product.subcategory, product=product)),
        ],
        'page_image': seo.site_url(request) + product.image.url if product.image else '',
        'recommended_products': get_recommended(product),
        'product': product,
        'cart_product_form': cart_product_form,
        'in_wishlist': in_wishlist,
        'review_form': review_form,
        'reviews': reviews,
        'user_has_reviewed': user_has_reviewed,
        'total_reviews': total_reviews,
        'rating_percentages': rating_percentages,
        'verified_user_ids': verified_user_ids,
        'can_review': can_review,
    })


def get_recommended(product):
    """Products bought in the same orders, or from the same category when there are none."""
    from orders.models import OrderItem
    from django.db.models import Count
    
    recommended = []

    # 1. Find all orders that contain this product
    order_ids = OrderItem.objects.filter(product=product).values_list('order_id', flat=True)
    
    if order_ids:
        # 2. Find other products in those exact same orders, sort by frequency
        frequently_bought = OrderItem.objects.filter(order_id__in=order_ids)\
            .exclude(product=product)\
            .values('product_id')\
            .annotate(purchase_count=Count('product_id'))\
            .order_by('-purchase_count')[:6]
            
        if frequently_bought:
            pids = [item['product_id'] for item in frequently_bought]
            # Fetch products
            recommended_qs = list(Product.objects.filter(id__in=pids, available=True).select_related('category', 'brand'))
            # Sort them by their frequency rank
            recommended_qs.sort(key=lambda p: pids.index(p.id))
            recommended = recommended_qs

    if not recommended:
        # Fallback: if no co-purchase history exists, show products from same category
        recommended = list(
            Product.objects.filter(
                category=product.category, available=True
            ).select_related('category', 'brand').exclude(id=product.id)[:6]
        )
    return recommended


def product_recommender(request, product_id):
    product = get_object_or_404(Product, id=product_id, available=True)
    recommended = get_recommended(product)
    return render(request, 'shop/product/partials/recommender.html', {
        'recommended_products': recommended,
        'product': product,
    })


# --- Authentication Views ---
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import PasswordResetView
from django.contrib import messages
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.utils.http import url_has_allowed_host_and_scheme
from .forms import UserRegistrationForm
from .logins import blocked_message, login_blocked
import json
import logging

logger = logging.getLogger(__name__)


def user_login(request):
    if request.user.is_authenticated:
        return redirect('shop:home')

    next_url = request.GET.get('next', '')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = ''
    status = 200
    if request.method == 'POST' and login_blocked(request):
        form, status = AuthenticationForm(request, initial={'username': request.POST.get('username')}), 429
        messages.error(request, blocked_message())
    elif request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect(next_url or 'shop:home')
    else:
        form = AuthenticationForm(request)

    return render(request, 'shop/login.html', {'form': form, 'next_url': next_url}, status=status)


class PasswordReset(PasswordResetView):
    """Forgotten password, step 1. Says the same thing whether or not the email has an account."""
    template_name = 'shop/password_reset.html'
    email_template_name = 'emails/password_reset.txt'
    subject_template_name = 'emails/password_reset_subject.txt'
    success_url = reverse_lazy('shop:password_reset_done')
    extra_context = {'step': 'request'}

    def post(self, request, *args, **kwargs):
        if not allow(f'reset:{client_ip(request)}', 5, 3600):
            messages.error(request, _('Too many attempts. Please wait an hour and try again.'))
            return self.render_to_response(self.get_context_data(form=self.get_form_class()()), status=429)
        return super().post(request, *args, **kwargs)


def user_register(request):
    if request.user.is_authenticated:
        return redirect('shop:home')
        
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            
            # Send welcome email
            try:
                from emails.services import NotificationService
                NotificationService.send_welcome_email(user)
            except Exception:
                logger.exception('Welcome email could not be sent')
                
            login(request, user)
            return redirect('shop:home')
    else:
        form = UserRegistrationForm()
        
    return render(request, 'shop/register.html', {'form': form})


@login_required
def user_dashboard(request):
    """User dashboard showing account details and order history."""
    orders = request.user.orders.prefetch_related('items__product').all()
    return render(request, 'shop/dashboard.html', {'orders': orders})


@require_POST
def user_logout(request):
    logout(request)
    return redirect('shop:home')


# --- Wishlist Views ---
@login_required
def wishlist_detail(request):
    """Display the user's wishlist."""
    wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product__category', 'product__brand')
    return render(request, 'shop/wishlist.html', {'wishlist_items': wishlist_items})


@require_POST
def wishlist_toggle(request, product_id):
    """
    Toggle a product in the wishlist. HTMX gets the updated heart, the counter badge and a toast.
    """
    from urllib.parse import urlencode

    came_from = request.headers.get('HX-Current-URL') or request.META.get('HTTP_REFERER', '')
    if not url_has_allowed_host_and_scheme(came_from, allowed_hosts={request.get_host()}):
        came_from = reverse('shop:product_list')
    is_htmx = request.headers.get('HX-Request')

    if not request.user.is_authenticated:
        login_url = f"{reverse('shop:login')}?{urlencode({'next': came_from})}"
        if is_htmx:
            response = HttpResponse()
            response['HX-Redirect'] = login_url
            return response
        return redirect(login_url)

    product = get_object_or_404(Product, id=product_id, available=True)
    wishlist_item, in_wishlist = Wishlist.objects.get_or_create(user=request.user, product=product)
    if in_wishlist:
        message = _('"%(name)s" added to your wishlist.')
    else:
        wishlist_item.delete()
        message = _('"%(name)s" removed from your wishlist.')

    if not is_htmx:
        return redirect(came_from)

    response = render(request, 'shop/partials/wishlist_response.html', {
        'product': product,
        'in_wishlist': in_wishlist,
        'heart_size': 'sm' if request.GET.get('size') == 'sm' else 'lg',
        'remove_card': request.GET.get('source') == 'wishlist_page',  # the whole card goes away
        'wishlist_count': Wishlist.objects.filter(user=request.user).count(),
    })
    response['HX-Trigger'] = json.dumps(
        {'toast': {'message': message % {'name': product.display_name}, 'type': 'success'}})
    return response


def search_autocomplete(request):
    """HTMX view for fast local live search dropdown auto-suggest (no external API calls)."""
    query = request.GET.get('q', '').strip()
    products = []
    if len(query) >= 2:
        from django.db.models import Case, When, IntegerField
        from .search.engine import _load_index
        from .search.keyword import keyword_rank

        index = _load_index()
        ranked = keyword_rank(query, index)[:5]
        matched_ids = [pid for pid, _score in ranked]

        if matched_ids:
            preserved = Case(
                *[When(id=pid, then=pos) for pos, pid in enumerate(matched_ids)],
                output_field=IntegerField()
            )
            products = Product.objects.filter(
                id__in=matched_ids,
                available=True
            ).select_related('category', 'brand').order_by(preserved)
        else:
            products = (
                Product.objects.filter(available=True)
                .filter(Q(name__icontains=query) | Q(brand__name__icontains=query))
                .select_related('category', 'brand')[:5]
            )
    return render(request, 'shop/partials/search_dropdown.html', {'products': products, 'query': query})


# --- Custom 404 Error Handler & Preview ---
def custom_404_view(request, exception=None):
    """Render the 404 page."""
    return render(request, 'shop/404.html', status=404)


def preview_404(request):
    """Development preview route for 404 page."""
    if not settings.DEBUG:
        raise Http404
    return render(request, 'shop/404.html', status=404)


# --- Product Battle / Duel Mode ---
from django.http import JsonResponse
import re

def extract_numeric_spec_score(name, value, existing_numeric=None):
    if existing_numeric and float(existing_numeric) > 0:
        return float(existing_numeric)
    if not value:
        return 0.0
    val_lower = str(value).lower()
    
    # 1. Check direct numbers (e.g. 18 GB, 16GB, 8GB, 14.2 Inch, 120Hz, 8+ Hours)
    match = re.search(r'(\d+(?:\.\d+)?)', val_lower)
    if match:
        num = float(match.group(1))
        if 'ram' in name.lower() or 'gb' in val_lower:
            return num
        if 'tb' in val_lower:
            return num * 1024
        if 'core' in val_lower or 'نواة' in val_lower:
            return num * 8
        if 'hz' in val_lower:
            return num
        if num > 0 and num < 5000:
            return num
            
    # 2. Benchmark qualitative keywords
    score = 50.0
    if any(k in val_lower for k in ['m3', 'm2 pro', 'i9', 'ryzen 9', 'rtx 40', 'retina', 'oled', '4k', 'liquid retina']):
        score = 95.0
    elif any(k in val_lower for k in ['m2', 'm1', 'i7', 'ryzen 7', 'rtx 30', 'qhd', '2k', '144hz']):
        score = 80.0
    elif any(k in val_lower for k in ['i5', 'ryzen 5', 'rtx 20', 'gtx 16', 'fhd', '1080p', 'ips']):
        score = 65.0
    elif any(k in val_lower for k in ['i3', 'ryzen 3', 'celeron', 'hd']):
        score = 45.0
    return score

def _format_currency(amount):
    from django.utils.translation import get_language
    currency = 'ج.م' if (get_language() or '').startswith('ar') else 'EGP'
    return f"{amount:,.2f} {currency}"


def serialize_product_battle(product):
    if not product:
        return None
    specs_data = []
    for spec in product.specs.all():
        num_val = extract_numeric_spec_score(spec.name, spec.value, spec.numeric_value)
        specs_data.append({
            'name': spec.name,
            'value': spec.value,
            'numeric_value': num_val,
            'unit': spec.unit or '',
            'icon': spec.icon or '⚡',
        })
    image_url = product.image.url if product.image else ''
    return {
        'id': product.id,
        'name': product.name,
        'image': image_url,
        'price': str(product.current_price),
        'formatted_price': _format_currency(product.current_price),
        'rating': product.average_rating,
        'url': product.get_absolute_url(),
        'specs': specs_data,
    }


def product_battle(request):
    """
    Display the interactive Product Battle Arena page.
    Strictly restricts comparisons to products within the same selected category.
    """
    from django.core.cache import cache
    from django.db.models import Count
    from .models import Category

    # Get all categories with available products (multi-product categories first)
    categories = (
        Category.objects.filter(products__available=True)
        .annotate(available_count=Count('products', filter=Q(products__available=True)))
        .order_by('-available_count', 'name')
    )

    cat_id = request.GET.get('category')
    selected_category = None
    if parse_int(cat_id):
        selected_category = categories.filter(id=parse_int(cat_id)).first()
    if not selected_category and categories.exists():
        selected_category = categories.first()

    category_products = Product.objects.filter(category=selected_category, available=True).select_related('category', 'brand').order_by('name') if selected_category else Product.objects.none()

    product_a_id = parse_int(request.GET.get('a'))
    product_b_id = parse_int(request.GET.get('b'))

    product_a = category_products.filter(id=product_a_id).prefetch_related('specs').first() if product_a_id else None
    product_b = category_products.filter(id=product_b_id).prefetch_related('specs').first() if product_b_id else None

    # Defaults if none selected within category
    if not product_a and category_products.exists():
        product_a = category_products.first()
    if not product_b and category_products.count() > 1:
        product_b = category_products[1]
    elif not product_b and category_products.exists():
        product_b = category_products.first()

    # Load cached verdict only (non-blocking); live AI verdict is fetched asynchronously by battle.html
    initial_verdict = None
    if product_a and product_b and product_a.id != product_b.id:
        initial_verdict = cache.get(f"battle:duel:v1:{product_a.id}:{product_b.id}")

    return render(request, 'shop/battle.html', {
        'categories': categories,
        'selected_category': selected_category,
        'products': category_products,
        'product_a': product_a,
        'product_b': product_b,
        'product_a_json': json.dumps(serialize_product_battle(product_a)),
        'product_b_json': json.dumps(serialize_product_battle(product_b)),
        'ai_verdict_json': json.dumps(initial_verdict),
    })


def battle_specs_api(request, product_id):
    """Return JSON spec data for a single product to power live HTMX/Alpine battle updates."""
    product = get_object_or_404(Product.objects.prefetch_related('specs'), id=product_id, available=True)
    return JsonResponse(serialize_product_battle(product))


@require_POST
def battle_ai_verdict(request):
    """AI verdict for two products. POST only, because every call can cost AI quota."""
    from .ai_service import evaluate_product_duel

    if not ai_allowed(request, 'battle_verdict', 20):
        return JsonResponse({'error': _('Too many AI requests. Please wait a moment.')}, status=429)
    try:
        data = json.loads(request.body)
        product_a_id, product_b_id = parse_int(data['product_a_id']), parse_int(data['product_b_id'])
    except (ValueError, TypeError, KeyError):
        product_a_id = product_b_id = None
    if not product_a_id or not product_b_id:
        return JsonResponse({'error': 'Invalid product IDs'}, status=400)

    result = evaluate_product_duel(product_a_id, product_b_id)
    if not result.get('success'):
        return JsonResponse({'error': result.get('error', 'Could not evaluate duel')}, status=400)
    return JsonResponse(result)


@require_POST
def tech_finder_chat(request):
    """
    Handle natural language queries for AI Tech Finder and return matched product JSON payload.
    """
    from .ai_service import ask_ai_tech_finder

    if not ai_allowed(request, 'tech_finder', 15):
        return JsonResponse({'error': _('Too many AI requests. Please wait a moment.')}, status=429)

    try:
        data = json.loads(request.body.decode('utf-8'))
        prompt = data.get('prompt', '').strip()
    except Exception:
        prompt = request.POST.get('prompt', '').strip()

    if not prompt:
        return JsonResponse({'error': 'Prompt is required'}, status=400)

    ai_result = ask_ai_tech_finder(prompt)
    if not ai_result.get('success'):
        return JsonResponse({'error': ai_result.get('error', 'Could not find a match')}, status=400)

    rec_data = ai_result['data']
    product_ids = rec_data.get('product_ids', [])
    if not product_ids and rec_data.get('product_id'):
        product_ids = [rec_data['product_id']]

    db_products = {p.id: p for p in Product.objects.filter(id__in=product_ids, available=True).select_related('category', 'brand').prefetch_related('specs')}

    products_list = []
    for pid in product_ids:
        if pid in db_products:
            p = db_products[pid]
            specs_list = [{'name': s.name, 'value': s.value, 'icon': s.icon} for s in p.specs.all()[:3]]
            products_list.append({
                'id': p.id,
                'name': p.name,
                'image': p.image.url if p.image else '',
                'price': float(p.current_price),
                'formatted_price': _format_currency(p.current_price),
                'is_on_sale': p.is_on_sale,
                'original_price': _format_currency(p.price) if p.is_on_sale else None,
                'url': p.get_absolute_url(),
                'brand': p.brand.name if p.brand else '',
                'specs': specs_list
            })

    return JsonResponse({
        'success': True,
        'product': products_list[0] if products_list else None,
        'products': products_list,
        'is_multi': len(products_list) > 1,
        'ai_message': rec_data.get('ai_message') or _("We couldn't find a match in stock. Try other words."),
        'is_ai': ai_result.get('is_ai', False)
    })

