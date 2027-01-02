"""Bilingual copy for category, subcategory and information pages.

Rules for editing: write for shoppers, and state only facts the owner has confirmed.
Confirmed so far: cash on delivery, InstaPay, EGP 120 shipping, and the warranty and returns in POLICY below.
Not confirmed, so never mention here: any other warranty, delivery times or areas, "authorized" brands.
"""
import re


def _page(en_h1, en_intro, en_q, en_a, ar_h1, ar_intro, ar_q, ar_a):
    return {'en': {'h1': en_h1, 'intro': en_intro, 'faq': (en_q, en_a)},
            'ar': {'h1': ar_h1, 'intro': ar_intro, 'faq': (ar_q, ar_a)}}


COMMON_FAQ = {
    'en': [
        ('How can I pay?', 'You can pay cash on delivery or by InstaPay. Choose the method at checkout.'),
        ('How much is shipping?', 'Shipping is EGP 120 per order. Checkout shows the full total before you confirm.'),
    ],
    'ar': [
        ('إزاي أقدر أدفع؟', 'تقدر تدفع كاش عند الاستلام أو عن طريق إنستاباي، وبتختار الطريقة وانت بتأكد الطلب.'),
        ('الشحن بكام؟', 'الشحن 120 جنيه للطلب، والإجمالي كله بيظهرلك قبل ما تأكد.'),
    ],
}

BRANDS_AR = {
    'bange': 'بانج', 'arctic-hunter': 'أركتيك هنتر', 'anker': 'أنكر', 'ugreen': 'يوجرين',
    'tp-link': 'تي بي لينك', 'logitech': 'لوجيتك', 'huion': 'هيون', 'mcdodo': 'ماكدودو',
    'elite': 'إيليت', 'hollyland': 'هوليلاند', 'joyroom': 'جويروم', 'apple': 'أبل',
}

CATEGORIES = {
    'bags': _page(
        'Laptop Bags & Sleeves',
        'Laptop backpacks, padded sleeves and crossbody bags for work, university and travel. Check the laptop size on each product before you order.',
        'How do I know if my laptop fits?', 'Compare your screen size in inches with the size on the product page. For thick gaming laptops, compare the case dimensions too.',
        'شنط وجرابات لاب توب',
        'شنط ضهر وجرابات مبطنة وشنط كروس للشغل والجامعة والسفر. راجع مقاس اللاب توب المكتوب على كل منتج قبل ما تطلب.',
        'أعرف منين إن الشنطة مقاس اللابتوب بتاعي؟', 'قارن مقاس الشاشة بالبوصة مع المقاس المكتوب في صفحة المنتج. ولو جهازك جيمنج وسميك، قارن أبعاد الجهاز نفسه كمان.'),
    'mobile-accessories': _page(
        'Mobile Accessories & Chargers',
        'Fast chargers, USB-C and Lightning cables, power banks, car chargers, earbuds and wireless mics for your phone.',
        'Which charger is right for my phone?', 'Check the wattage and charging standard your phone supports, then pick a charger and a cable that both support at least that wattage.',
        'اكسسوارات موبايل وشواحن',
        'شواحن سريعة وكابلات تايب سي ولايتننج وباور بانك وشواحن عربية وسماعات ومايكات لاسلكية للموبايل.',
        'أختار أنهي شاحن لموبايلي؟', 'شوف أقصى قدرة شحن (وات) بيدعمها موبايلك، واختار شاحن وكابل الاتنين بيدعموا القدرة دي أو أعلى.'),
    'computer-accessories': _page(
        'Computer & Laptop Accessories',
        'Mice, keyboards, USB-C hubs, HDMI cables, headsets, webcams and laptop stands for your desk at home or at work.',
        'Will a USB-C hub work with my laptop?', 'For HDMI and charging through the hub, your laptop’s USB-C port must support video output and Power Delivery. The laptop manual lists both.',
        'اكسسوارات كمبيوتر ولاب توب',
        'ماوس وكيبورد ومشترك USB-C وكابلات HDMI وسماعات وكاميرات ويب وحوامل لاب توب لمكتبك في البيت أو الشغل.',
        'مشترك USB-C هيشتغل على اللابتوب بتاعي؟', 'علشان تستخدم HDMI والشحن من خلال المشترك، لازم مدخل USB-C في جهازك يدعم إخراج الصورة وPower Delivery. هتلاقي ده في مواصفات الجهاز.'),
    'network': _page(
        'Routers & Networking',
        'Wi-Fi routers, mesh systems, range extenders, network switches, USB Wi-Fi adapters and LAN cables.',
        'Do I need a new router or a range extender?', 'If one or two rooms get a weak signal, an extender can help. For a larger home, a mesh system usually gives steadier coverage.',
        'راوترات وأجهزة شبكات',
        'راوترات واي فاي وأنظمة Mesh ومقويات شبكة وسويتشات وكروت واي فاي USB وكابلات نت.',
        'محتاج راوتر جديد ولا مقوي شبكة؟', 'لو الإشارة ضعيفة في أوضة أو اتنين، مقوي الشبكة ممكن يحل المشكلة. ولو البيت كبير، نظام Mesh غالباً بيدي تغطية أثبت.'),
    'graphic-tablet': _page(
        'Drawing & Graphic Tablets',
        'Pen tablets and pen displays from brands such as Huion, VEIKK and Wacom for drawing, design, photo editing and online teaching.',
        'What is the difference between a pen tablet and a pen display?', 'With a pen tablet you draw on the pad and look at your computer screen. A pen display has its own screen, so you draw directly on the image.',
        'تابلت رسم وجرافيك',
        'تابلت رسم وشاشات رسم من ماركات زي هيون وVEIKK وواكوم للرسم والتصميم وتعديل الصور والشرح أونلاين.',
        'إيه الفرق بين تابلت الرسم وشاشة الرسم؟', 'تابلت الرسم بترسم عليه وانت باصص على شاشة الكمبيوتر، أما شاشة الرسم فليها شاشة وبترسم على الصورة مباشرة.'),
    'apple': _page(
        'iPad & Apple Devices',
        'iPad and Apple devices with current prices in Egyptian pounds. Check the storage size and connection type before you order.',
        'What is the difference between a Wi-Fi iPad and a cellular one?', 'A Wi-Fi iPad goes online through Wi-Fi only. A cellular model can also use a mobile data plan.',
        'آيباد وأجهزة أبل',
        'آيباد وأجهزة أبل بالأسعار الحالية بالجنيه المصري. راجع المساحة ونوع الاتصال قبل ما تطلب.',
        'إيه الفرق بين آيباد واي فاي وآيباد سيلولار؟', 'نسخة الواي فاي بتدخل على النت من الواي فاي بس، ونسخة السيلولار بتشتغل كمان بباقة موبايل.'),
}

SUBCATEGORIES = {
    'backpacks': _page(
        'Laptop Backpacks',
        'Laptop backpacks from brands such as Bange, Arctic Hunter and CoolBell for work, university and short trips.',
        'What size backpack do I need?', 'Match the laptop size listed on the bag to your screen size. If you also carry books or clothes, compare the capacity in litres where it is listed.',
        'شنط ضهر لاب توب',
        'شنط ضهر لاب توب من ماركات زي بانج وأركتيك هنتر وكول بيل للشغل والجامعة والسفر القصير.',
        'أختار مقاس إيه لشنطة الضهر؟', 'اختار المقاس المناسب لشاشة جهازك. ولو بتشيل كتب أو هدوم، قارن السعة باللتر لو مكتوبة في صفحة المنتج.'),
    'laptop-sleeves': _page(
        'Laptop Sleeves & Handbags',
        'Laptop sleeves and slim handbags for 13.3, 14 and 15.6-inch laptops, to use alone or inside another bag.',
        'Should I choose a sleeve or a backpack?', 'A sleeve protects the laptop inside another bag or on a short trip. A backpack is better when you carry a charger, mouse and notebooks as well.',
        'جرابات وشنط يد لاب توب',
        'جرابات لاب توب وشنط يد خفيفة لمقاسات 13.3 و14 و15.6 بوصة، تستخدمها لوحدها أو جوه شنطة تانية.',
        'أختار جراب ولا شنطة ضهر؟', 'الجراب بيحمي الجهاز جوه شنطة تانية أو في مشوار قصير. شنطة الضهر أنسب لو بتشيل شاحن وماوس وكتب.'),
    'shoulder-bags': _page(
        'Crossbody & Chest Bags',
        'Compact crossbody and chest bags for your phone, wallet, power bank and daily essentials.',
        'Will a laptop fit in a crossbody bag?', 'Most crossbody bags are for phones and small items. Check the dimensions on the product page before you order one for a tablet.',
        'شنط كروس وصدر',
        'شنط كروس وصدر صغيرة للموبايل والمحفظة والباور بانك وحاجتك اليومية.',
        'شنطة الكروس بتاخد لاب توب؟', 'أغلب شنط الكروس معمولة للموبايل والحاجات الصغيرة. راجع الأبعاد في صفحة المنتج لو هتحط فيها تابلت.'),
    'keyboards': _page(
        'Keyboards & Mouse Combos',
        'Wired and wireless keyboards, and keyboard and mouse sets for the office, home and study.',
        'Does the keyboard have Arabic letters?', 'It depends on the model. Check the photos on the product page, or ask us on WhatsApp before you order.',
        'كيبورد وماوس كومبو',
        'كيبورد سلك ولاسلكي وأطقم كيبورد وماوس للمكتب والبيت والمذاكرة.',
        'الكيبورد عليه حروف عربي؟', 'ده بيختلف من موديل للتاني. شوف صور المنتج أو اسألنا على واتساب قبل ما تطلب.'),
    'mice': _page(
        'Wireless & Wired Mice',
        'Wireless, Bluetooth, silent and gaming mice, plus presentation remotes, from brands such as Logitech and Rapoo.',
        'What is the difference between Bluetooth and 2.4 GHz mice?', 'A Bluetooth mouse connects without a dongle if your laptop has Bluetooth. A 2.4 GHz mouse uses a small USB receiver.',
        'ماوس لاسلكي وسلك',
        'ماوس لاسلكي وبلوتوث وصامت وجيمنج، وريموت عرض تقديمي، من ماركات زي لوجيتك ورابو.',
        'إيه الفرق بين ماوس بلوتوث وماوس 2.4 جيجا؟', 'ماوس البلوتوث بيتوصل من غير فلاشة لو جهازك فيه بلوتوث، أما 2.4 جيجا فبيستخدم ريسيفر USB صغير.'),
    'hubs-adapters': _page(
        'USB-C Hubs & Adapters',
        'USB-C hubs, docking stations, HDMI adapters, card readers and hard drive enclosures for laptops with few ports.',
        'Why does my hub show no picture on the screen?', 'The laptop’s USB-C port must support video output (DisplayPort Alt Mode). Some USB-C ports only carry data and charging.',
        'مشترك USB-C ووصلات HDMI',
        'مشترك USB-C ودوكنج ستيشن ومحولات HDMI وقارئ كروت وعلب هارد خارجي للاب توب اللي مداخله قليلة.',
        'ليه المشترك مش بيطلع صورة على الشاشة؟', 'لازم مدخل USB-C في اللابتوب يدعم إخراج الصورة (DisplayPort Alt Mode). فيه مداخل بتنقل بيانات وشحن بس.'),
    'display-cables': _page(
        'HDMI & Display Cables',
        'HDMI, DisplayPort and DVI cables and adapters for monitors, TVs and projectors, in several lengths.',
        'Which HDMI cable do I need for 4K?', 'For 4K at 60 Hz, choose a cable rated HDMI 2.0 or higher. For 4K at 120 Hz or 8K, choose HDMI 2.1.',
        'كابلات HDMI وشاشات',
        'كابلات ومحولات HDMI وDisplayPort وDVI للشاشات والتلفزيونات والبروجيكتور بأطوال مختلفة.',
        'أختار أنهي كابل HDMI لـ 4K؟', 'لدقة 4K بمعدل 60 هرتز اختار HDMI 2.0 أو أعلى، ولدقة 4K بمعدل 120 هرتز أو 8K اختار HDMI 2.1.'),
    'headsets': _page(
        'Headsets, Speakers & USB Mics',
        'Headsets for calls and study, Bluetooth speakers and USB microphones for meetings, recording and streaming.',
        'USB headset or 3.5 mm headset?', 'A USB headset works on almost any computer. A 3.5 mm headset needs an audio jack, so check that your laptop has one.',
        'سماعات وسبيكر ومايكات USB',
        'سماعات للمكالمات والمذاكرة وسبيكر بلوتوث ومايكات USB للاجتماعات والتسجيل والبث.',
        'سماعة USB ولا 3.5 مللي؟', 'سماعة USB بتشتغل على أغلب الأجهزة. سماعة 3.5 مللي محتاجة مدخل صوت، فاتأكد إنه موجود في جهازك.'),
    'stands-mounts': _page(
        'Laptop & Desk Stands',
        'Laptop, phone and tablet stands that raise your screen and free up desk space.',
        'Do I need a separate keyboard with a laptop stand?', 'If you type for long periods, yes. The stand raises the screen to eye level, so a separate keyboard and mouse are more comfortable.',
        'حوامل لاب توب ومكتب',
        'حوامل للاب توب والموبايل والتابلت بترفع الشاشة وتوفر مساحة على المكتب.',
        'محتاج كيبورد منفصل مع حامل اللابتوب؟', 'لو بتكتب وقت طويل، أيوه. الحامل بيرفع الشاشة لمستوى عينك، فالكيبورد والماوس المنفصلين بيبقوا أريح.'),
    'power-banks': _page(
        'Power Banks',
        '10,000 and 20,000 mAh power banks, including models with fast charging and a built-in USB-C cable.',
        '10,000 or 20,000 mAh?', '10,000 mAh is lighter and suits daily use. 20,000 mAh gives more charges for travel or two devices, but it is heavier.',
        'باور بانك',
        'باور بانك 10000 و20000 مللي أمبير، ومنها موديلات شحن سريع وبكابل تايب سي مدمج.',
        'أختار 10000 ولا 20000 مللي أمبير؟', '10000 أخف ومناسب لليوم العادي. 20000 بيدي شحنات أكتر للسفر أو لجهازين، لكنه أتقل.'),
    'holders-mounts': _page(
        'Car Chargers & Phone Holders',
        'Car chargers and phone holders for charging and navigation on the road.',
        'Which car charger should I buy?', 'Pick one with the ports you use (USB-C or USB-A) and enough wattage for your phone. Dual-port models charge two devices.',
        'شواحن وحوامل عربية',
        'شواحن عربية وحوامل موبايل للشحن واستخدام الخرائط وانت سايق.',
        'أختار أنهي شاحن عربية؟', 'اختار المداخل اللي بتستخدمها (USB-C أو USB-A) وقدرة كفاية لموبايلك. الموديلات بمخرجين بتشحن جهازين.'),
    'wireless-mics-audio': _page(
        'Wireless Mics & Earbuds',
        'Wireless lavalier mics for phones and cameras, such as Hollyland Lark, plus wireless earbuds.',
        'Will a wireless mic work with my phone?', 'Match the receiver to your phone’s port: USB-C for most Android phones and iPhone 15 or newer, Lightning for older iPhones.',
        'مايكات لاسلكية وإيربودز',
        'مايكات لاسلكية للموبايل والكاميرا زي هوليلاند لارك، وسماعات إيربودز لاسلكية.',
        'المايك اللاسلكي هيشتغل على موبايلي؟', 'اختار ريسيفر بنفس مدخل موبايلك: USB-C لأغلب أجهزة أندرويد وآيفون 15 والأحدث، ولايتننج للآيفون الأقدم.'),
    'content-creation': _page(
        'Gimbals, Tripods & Lighting',
        'Phone gimbals, tripods and lights for filming videos, Reels, TikTok and online lessons.',
        'Gimbal or tripod?', 'Use a tripod for still shots and lessons. Use a gimbal when you film while moving.',
        'جيمبال وترايبود وإضاءة تصوير',
        'جيمبال موبايل وترايبود وإضاءة لتصوير الفيديوهات والريلز وتيك توك والشرح أونلاين.',
        'جيمبال ولا ترايبود؟', 'الترايبود للتصوير الثابت والشرح، والجيمبال لو بتصور وانت بتتحرك.'),
    'cables-adapters': _page(
        'Charging Cables & Adapters',
        'USB-C, Lightning, Micro USB and AUX cables from brands such as Ugreen, Anker, Mcdodo and Joyroom.',
        'Do all USB-C cables charge at the same speed?', 'No. The cable has its own limit, such as 60 W or 100 W. Fast charging needs a charger, cable and device that all support it.',
        'كابلات شحن ووصلات',
        'كابلات تايب سي ولايتننج ومايكرو وAUX من ماركات زي يوجرين وأنكر وماكدودو وجويروم.',
        'كل كابلات تايب سي بتشحن بنفس السرعة؟', 'لأ، كل كابل ليه حد أقصى زي 60 أو 100 وات. الشحن السريع محتاج شاحن وكابل وجهاز التلاتة بيدعموه.'),
    'chargers-gan': _page(
        'Fast Chargers & GaN Chargers',
        'USB-C and GaN wall chargers from 18 W to 100 W for phones, tablets and laptops.',
        'Can a GaN charger charge my laptop?', 'Yes, if the laptop charges over USB-C and the charger gives enough power. Many slim laptops need 45 to 65 W. Check the label on your own charger.',
        'شواحن سريعة وشواحن GaN',
        'شواحن حائط USB-C وGaN من 18 لحد 100 وات للموبايل والتابلت واللاب توب.',
        'شاحن GaN يشحن اللابتوب؟', 'أيوه، لو اللابتوب بيشحن من USB-C والشاحن قدرته كفاية. أجهزة كتير خفيفة بتحتاج من 45 لـ 65 وات. راجع المكتوب على شاحن جهازك.'),
    'network-switches': _page(
        'Network Switches',
        '5 and 8-port network switches for adding wired connections at home, in the office or for cameras.',
        '10/100 or Gigabit switch?', 'Gigabit (10/100/1000) is better for moving files between devices and for lines faster than 100 Mbps.',
        'سويتشات شبكة',
        'سويتشات شبكة 5 و8 مخارج لزيادة التوصيلات السلكية في البيت أو المكتب أو للكاميرات.',
        'سويتش 10/100 ولا جيجابت؟', 'الجيجابت (10/100/1000) أفضل لنقل الملفات بين الأجهزة ولخطوط الإنترنت الأسرع من 100 ميجا.'),
    'range-extenders': _page(
        'Wi-Fi Range Extenders',
        'Wi-Fi extenders and powerline kits for rooms where the signal is weak.',
        'Where should I put the extender?', 'About halfway between the router and the weak room, where it still gets a good signal. It can’t improve a signal it barely receives.',
        'مقوي شبكة واي فاي',
        'مقويات واي فاي وأجهزة Powerline للأوض اللي الإشارة فيها ضعيفة.',
        'أحط مقوي الشبكة فين؟', 'في نص المسافة تقريباً بين الراوتر والأوضة الضعيفة، في مكان لسه الإشارة فيه كويسة.'),
    'network-adapters': _page(
        'USB Wi-Fi Adapters & LAN Cables',
        'USB Wi-Fi adapters for computers without wireless, and Cat6 and Cat7 network cables.',
        'Is Cat6 enough for home internet?', 'Yes. Cat6 supports Gigabit speeds, which covers home internet lines.',
        'كارت واي فاي USB وكابلات نت',
        'كروت واي فاي USB للكمبيوتر اللي مفيهوش واي فاي، وكابلات شبكة Cat6 وCat7.',
        'كابل Cat6 كفاية لنت البيت؟', 'أيوه، Cat6 بيدعم سرعات الجيجابت، وده كفاية لخطوط الإنترنت المنزلية.'),
    'wifi-routers': _page(
        'Wi-Fi Routers & Mesh Systems',
        'TP-Link Wi-Fi routers, VDSL modem routers and Deco mesh systems for homes and small offices.',
        'Do I need a VDSL router for a home landline connection?', 'Yes, if the internet comes through your phone line. Choose a VDSL/ADSL modem router. A plain Wi-Fi router needs a separate modem.',
        'راوترات واي فاي وMesh',
        'راوترات تي بي لينك وراوترات VDSL وأنظمة Deco Mesh للبيت والمكاتب الصغيرة.',
        'محتاج راوتر VDSL للخط الأرضي؟', 'أيوه، لو النت جاي من خط التليفون اختار راوتر مودم VDSL/ADSL. الراوتر العادي محتاج مودم منفصل.'),
    'drawing-tablets': _page(
        'Drawing Tablets',
        'Huion, VEIKK and Wacom drawing tablets for beginners, students, designers and online teachers.',
        'What size drawing tablet is best for beginners?', 'A small or medium tablet is enough to learn on and easy to carry. A larger one suits wide arm movements and big screens.',
        'تابلت رسم للمبتدئين والمصممين',
        'تابلت رسم هيون وVEIKK وواكوم للمبتدئين والطلبة والمصممين والشرح أونلاين.',
        'أنهي مقاس تابلت رسم مناسب للمبتدئين؟', 'المقاس الصغير أو المتوسط كفاية للتعلم وسهل في الشيل. المقاس الكبير مناسب لحركة الإيد الواسعة والشاشات الكبيرة.'),
    'pen-displays': _page(
        'Pen Displays & Stylus Pens',
        'Pen displays that let you draw straight on the screen, and stylus pens for tablets.',
        'Does a pen display work without a computer?', 'Most models need a computer to run. Check the product page for what each one connects to.',
        'شاشات رسم وأقلام',
        'شاشات رسم بترسم عليها مباشرة، وأقلام ستايلس للتابلت.',
        'شاشة الرسم بتشتغل من غير كمبيوتر؟', 'أغلب الموديلات محتاجة كمبيوتر. راجع صفحة المنتج علشان تعرف بتتوصل بإيه.'),
    'ipad-devices': _page(
        'iPads',
        'iPads for study, notes, drawing and entertainment, with current prices in Egyptian pounds.',
        'Is 128 GB enough?', 'For notes, study apps and streaming, usually yes. Choose more if you keep large videos or many games on the device.',
        'آيباد',
        'آيباد للمذاكرة والملاحظات والرسم والترفيه بالأسعار الحالية بالجنيه المصري.',
        'مساحة 128 جيجا كفاية؟', 'للملاحظات وتطبيقات المذاكرة والمشاهدة أونلاين غالباً أيوه. اختار مساحة أكبر لو بتخزن فيديوهات كبيرة أو ألعاب كتير.'),
}


# The store's policy, word for word as printed on its receipts. Change it only when the owner changes it.
POLICY = {
    'en': {
        'short': 'All chargers, cables and batteries have a three-month warranty from Lap Link.',
        'agent': 'Laptops, mobile phones and tablets have an 11-month warranty from the agent.',
        'none': 'There is no warranty on cases or screen protectors.',
        'returns': 'Exchange and return within 14 days, with the original invoice, a technical report and all contents.',
    },
    'ar': {
        'short': 'جميع الشواحن والكابلات والبطاريات ضمان ثلاث شهور من شركة لاب لينك.',
        'agent': 'اللاب توب والموبايل والتابلت ضمان 11 شهر من الوكيل.',
        'none': 'لا يوجد ضمان للجراب وواقي الشاشة.',
        'returns': 'الاستبدال والاسترجاع خلال 14 يوم بأصل الفاتورة وبتقرير فني وجميع المحتويات.',
    },
}

# Product types that hold chargers, cables and power banks. Some also hold other things, so the name must match too.
_SHORT_TYPES = {'chargers-gan', 'cables-adapters', 'power-banks', 'holders-mounts', 'display-cables', 'network-adapters'}
_SHORT_NAME = re.compile(r'charger|charging|cable|power ?bank|\d ?mah\b|battery', re.I)
_AGENT_NAME = re.compile(r'\b(ipad|iphone|macbook|laptop)\b', re.I)
_ACCESSORY = re.compile(r'\b(case|cover|protector|sleeve|stand|pencil)\b', re.I)


def warranty_for(product, lang):
    """The warranty line for this product, or '' when the policy doesn't name its kind."""
    kind = product.subcategory.slug if product.subcategory else ''
    if kind in _SHORT_TYPES and _SHORT_NAME.search(product.name):
        return POLICY[lang]['short']
    if kind == 'ipad-devices' and _AGENT_NAME.search(product.name) and not _ACCESSORY.search(product.name):
        return POLICY[lang]['agent']
    return ''


# --- Information pages -----------------------------------------------------------
# Privacy and terms are DRAFTS. They stay hidden on the live site until the owner approves
# them and LEGAL_PAGES_APPROVED=True is set.

INFO_PAGES = {
    'returns': {
        'en': {
            'title': 'Warranty & Returns', 'draft': False,
            'description': 'Lap Link warranty periods, and how to exchange or return a product within 14 days.',
            'sections': [
                ('Chargers, cables and batteries', POLICY['en']['short']),
                ('Laptops, phones and tablets', POLICY['en']['agent']),
                ('Cases and screen protectors', POLICY['en']['none']),
                ('Exchange and return', POLICY['en']['returns']),
            ],
        },
        'ar': {
            'title': 'الضمان والاسترجاع', 'draft': False,
            'description': 'مدة الضمان في Lap Link، وشروط الاستبدال والاسترجاع خلال 14 يوم.',
            'sections': [
                ('الشواحن والكابلات والبطاريات', POLICY['ar']['short']),
                ('اللاب توب والموبايل والتابلت', POLICY['ar']['agent']),
                ('الجراب وواقي الشاشة', POLICY['ar']['none']),
                ('الاستبدال والاسترجاع', POLICY['ar']['returns']),
            ],
        },
    },
    'shipping': {
        'en': {
            'title': 'Shipping & Payment', 'draft': False,
            'description': 'How ordering works at Lap Link: EGP 120 shipping, cash on delivery or InstaPay, and order confirmation on WhatsApp.',
            'sections': [
                ('Shipping cost', 'Shipping is EGP 120 per order. Checkout shows it before you confirm.'),
                ('Cash on delivery', 'Choose cash on delivery at checkout and pay when your order arrives.'),
                ('InstaPay', 'Choose InstaPay at checkout, send the transfer, then add the reference number or a photo of the receipt so we can match it to your order.'),
                ('Order confirmation', 'After you order, you can send the details to us on WhatsApp at 01009019079.'),
            ],
        },
        'ar': {
            'title': 'الشحن والدفع', 'draft': False,
            'description': 'طريقة الطلب من Lap Link: الشحن 120 جنيه، والدفع عند الاستلام أو إنستاباي، وتأكيد الطلب على واتساب.',
            'sections': [
                ('تكلفة الشحن', 'الشحن 120 جنيه للطلب، وبتظهرلك قبل ما تأكد الطلب.'),
                ('الدفع عند الاستلام', 'اختار الدفع عند الاستلام وانت بتأكد الطلب، وادفع لما طلبك يوصل.'),
                ('إنستاباي', 'اختار إنستاباي وحوّل المبلغ، وبعدها ضيف الرقم المرجعي أو صورة الإيصال علشان نربط التحويل بطلبك.'),
                ('تأكيد الطلب', 'بعد ما تطلب، تقدر تبعتلنا التفاصيل على واتساب على رقم 01009019079.'),
            ],
        },
    },
    'privacy': {
        'en': {
            'title': 'Privacy Policy', 'draft': True,
            'description': 'What personal data Lap Link collects, why, and who processes it.',
            'sections': [
                ('What we collect', 'When you order, we save your name, phone number, address, city, delivery notes, and your email if you give it. For InstaPay orders we also save the reference number and receipt photo. If you create an account, we save your login details, wishlist, reviews and order history.'),
                ('Why we use it', 'We use this data to prepare, deliver and confirm your order, to answer you, and to show you your past orders.'),
                ('Who processes it', 'Our hosting provider stores the data. Our email provider sends order emails. Questions you type in the AI assistant and some searches are processed by Google Gemini, so please don’t enter personal details there.'),
                ('Cookies', 'We use cookies to keep your cart and login working, to protect forms, and to remember your language.'),
                ('Your data', 'To see, correct or delete your data, message us on WhatsApp at 01009019079.'),
            ],
        },
        'ar': {
            'title': 'سياسة الخصوصية', 'draft': True,
            'description': 'البيانات الشخصية اللي بيجمعها Lap Link وسبب استخدامها ومين بيعالجها.',
            'sections': [
                ('البيانات اللي بنجمعها', 'لما تطلب، بنحفظ اسمك ورقم تليفونك وعنوانك ومدينتك وملاحظات التوصيل، وإيميلك لو كتبته. وفي طلبات إنستاباي بنحفظ كمان الرقم المرجعي وصورة الإيصال. ولو عملت حساب، بنحفظ بيانات الدخول والمفضلة والتقييمات والطلبات السابقة.'),
                ('بنستخدمها ليه', 'بنستخدم البيانات دي علشان نجهز طلبك ونوصله ونأكده ونرد عليك ونعرضلك طلباتك السابقة.'),
                ('مين بيعالج البيانات', 'شركة الاستضافة بتخزن البيانات، وشركة البريد بتبعت رسايل الطلبات. الأسئلة اللي بتكتبها للمساعد الذكي وبعض عمليات البحث بتتعالج عن طريق Google Gemini، فمن فضلك ماتكتبش فيها بيانات شخصية.'),
                ('ملفات الكوكيز', 'بنستخدم الكوكيز علشان السلة وتسجيل الدخول يشتغلوا، ولحماية النماذج، ولحفظ اللغة اللي اخترتها.'),
                ('بياناتك', 'علشان تشوف بياناتك أو تصححها أو تمسحها، ابعتلنا على واتساب على رقم 01009019079.'),
            ],
        },
    },
    'terms': {
        'en': {
            'title': 'Terms of Sale', 'draft': True,
            'description': 'The terms that apply when you order from Lap Link.',
            'sections': [
                ('Orders', 'Sending an order is a request to buy. We may contact you to confirm it. If a product is not available, we will tell you.'),
                ('Prices', 'Prices are in Egyptian pounds. Shipping of EGP 120 is added at checkout.'),
                ('Payment', 'You can pay cash on delivery or by InstaPay.'),
                ('Returns and warranty', ' '.join(POLICY['en'].values())),
            ],
        },
        'ar': {
            'title': 'شروط البيع', 'draft': True,
            'description': 'الشروط اللي بتتطبق لما تطلب من Lap Link.',
            'sections': [
                ('الطلبات', 'إرسال الطلب معناه إنك عايز تشتري. ممكن نتواصل معاك للتأكيد، ولو المنتج مش متوفر هنبلغك.'),
                ('الأسعار', 'الأسعار بالجنيه المصري، وبيتضاف عليها 120 جنيه شحن عند تأكيد الطلب.'),
                ('الدفع', 'تقدر تدفع كاش عند الاستلام أو عن طريق إنستاباي.'),
                ('الاسترجاع والضمان', ' '.join(POLICY['ar'].values())),
            ],
        },
    },
}
