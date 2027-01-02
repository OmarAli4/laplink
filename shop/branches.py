"""The shops customers can visit. One entry here updates every place branches appear:
the home page cards, header, footer, About, branch pages, sitemap and LocalBusiness data.

Leave 'phone' and 'hours' out until they are confirmed: pages simply don't show them.
Keep name, address and phone identical to the Google Business Profile.

    'phone': '+20...',     # main number
    'mobile': '+20...',    # second number, shown on the shop's page
    'hours': [(['Saturday', 'Sunday'], '10:00', '22:00')],
    'geo': (30.00000, 31.00000),   # at least 5 decimals
"""

BRANCHES = [
    {
        'slug': 'heliopolis',
        'name': {'en': 'Souq El-Asr Mall', 'ar': 'مول سوق العصر'},
        'street': {'en': '50 El-Khalifa El-Maamoun St., 1st Floor, Shop 115',
                   'ar': '50 شارع الخليفة المأمون، الدور الأول، محل 115'},
        'area': {'en': 'Heliopolis', 'ar': 'مصر الجديدة'},
        'governorate': {'en': 'Cairo', 'ar': 'القاهرة'},
        'maps_url': 'https://www.google.com/search?kgmid=/g/11fplpmm86',
        'geo': (30.0924472, 31.3147667),
        'phone': '+20222576109',
        'mobile': '+201013314576',
        'hours': [(['Saturday', 'Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'], '12:00', '00:00')],
    },
    {
        'slug': 'computer-mall',
        'name': {'en': 'Computer Mall', 'ar': 'كمبيوتر مول'},
        'street': {'en': 'Seven Stars Mall', 'ar': 'سفن ستارز مول'},
        'area': {'en': 'New Cairo', 'ar': 'القاهرة الجديدة'},
        'governorate': {'en': 'Cairo', 'ar': 'القاهرة'},
        'maps_url': 'https://www.google.com/search?kgmid=/g/11m9jvdq9h',
        'phone': '+20226199713',
        'mobile': '+201023055655',
    },
    {
        'slug': 'al-bostan-2',
        'name': {'en': 'Al Bostan 2 Mall', 'ar': 'مول البستان 2'},
        'area': {'en': 'New Cairo', 'ar': 'القاهرة الجديدة'},
        'governorate': {'en': 'Cairo', 'ar': 'القاهرة'},
        'maps_url': 'https://www.google.com/search?kgmid=/g/11zcgxvhxf',
        'phone': '+201009019079',
    },
]


def localized(branch, lang):
    """One branch as plain text in the visitor's language."""
    street = branch.get('street', {}).get(lang, '')
    area, governorate = branch['area'][lang], branch['governorate'][lang]
    comma = '، ' if lang == 'ar' else ', '
    return {
        'slug': branch['slug'], 'name': branch['name'][lang], 'area': area, 'street': street,
        'address': comma.join(filter(None, [street, branch['name'][lang], area, governorate])),
        'maps_url': branch['maps_url'], 'phone': branch.get('phone'), 'mobile': branch.get('mobile'),
        'geo': branch.get('geo'),
    }
