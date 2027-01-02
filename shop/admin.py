from decimal import Decimal
from django.contrib import admin
from django.db.models import Count
from unfold.admin import ModelAdmin, TabularInline
from .models import Category, SubCategory, Product, Bundle, BundleItem, Banner, Brand, ProductImage, ProductSpec, Announcement


from django.utils.html import format_html


class SubCategoryInline(TabularInline):
    model = SubCategory
    extra = 2
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ['name', 'name_ar', 'slug', 'subcategories_count']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name', 'name_ar', 'slug']
    inlines = [SubCategoryInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_subcategories_count=Count('subcategories'))

    def subcategories_count(self, obj):
        return getattr(obj, '_subcategories_count', obj.subcategories.count())
    subcategories_count.short_description = "Subcategories"


@admin.register(SubCategory)
class SubCategoryAdmin(ModelAdmin):
    list_display = ['icon_display', 'name', 'name_ar', 'category', 'slug', 'order', 'products_count']
    list_display_links = ['icon_display', 'name']
    list_editable = ['order']
    list_filter = ['category']
    search_fields = ['name', 'name_ar', 'category__name']
    prepopulated_fields = {'slug': ('name',)}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_products_count=Count('products'))

    def icon_display(self, obj):
        return format_html('<span class="text-xl">{}</span>', obj.icon or '⚡')
    icon_display.short_description = "Icon"

    def products_count(self, obj):
        return getattr(obj, '_products_count', obj.products.count())
    products_count.short_description = "Products"


@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    list_display = ['logo_preview', 'name', 'slug']
    list_display_links = ['logo_preview', 'name']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name']

    def logo_preview(self, obj):
        if obj.logo:
            return format_html('<img src="{}" class="w-8 h-8 rounded-lg object-cover border border-slate-200 dark:border-slate-700 shadow-sm" />', obj.logo.url)
        return "—"
    logo_preview.short_description = "Logo"


class ProductImageInline(TabularInline):
    model = ProductImage
    extra = 3


class ProductSpecInline(TabularInline):
    model = ProductSpec
    extra = 4


class BundleItemInline(TabularInline):
    model = BundleItem
    fk_name = 'bundle'
    extra = 3
    fields = ['product', 'item_name', 'item_name_ar', 'quantity', 'order']
    autocomplete_fields = ['product']


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = ['product_preview', 'name', 'category', 'subcategory', 'brand', 'price', 'stock_quantity', 'availability_badge', 'featured_badge']
    list_display_links = ['product_preview', 'name']
    list_editable = ['price', 'stock_quantity']
    list_filter = ['available', 'is_featured', 'is_bundle', 'category', 'subcategory', 'brand', 'created']
    search_fields = ['name', 'name_ar', 'description']
    @admin.action(description="✨ Standardize Titles with AI (Clean English Format)")
    def standardize_titles_with_ai(self, request, queryset):
        from .ai_service import batch_standardize_product_titles
        from django.utils.text import slugify

        products_list = list(queryset.select_related('category', 'brand').prefetch_related('specs'))
        batch_size = 15
        total_updated = 0

        for i in range(0, len(products_list), batch_size):
            batch = products_list[i:i + batch_size]
            payload = []
            for p in batch:
                specs_dict = {s.name: s.value for s in p.specs.all()[:5]}
                payload.append({
                    'id': p.id,
                    'name': p.name,
                    'category': p.category.name if p.category else '',
                    'brand': p.brand.name if p.brand else '',
                    'description': p.description[:200] if p.description else '',
                    'specs': specs_dict
                })
            
            title_map = batch_standardize_product_titles(payload)
            for p in batch:
                new_title = title_map.get(p.id)
                if new_title and new_title != p.name:
                    p.name = new_title
                    new_slug = slugify(new_title)
                    if new_slug:
                        p.slug = new_slug[:190]
                    p.save(update_fields=['name', 'slug'])
                    total_updated += 1

        self.message_user(request, f"Successfully standardized {total_updated} product titles into clean English format.")

    @admin.action(description="🤖 Run AI Vision Tagging (Extract Colors & Specs)")
    def run_ai_vision_tagging(self, request, queryset):
        from .ai_service import analyze_product_images_with_vision
        success_count = 0
        for product in queryset:
            res = analyze_product_images_with_vision(product.id)
            if res.get('success'):
                success_count += 1
        self.message_user(request, f"AI Vision successfully analyzed and tagged {success_count} products.")

    @admin.action(description="Decrease Price by 10%% (Sale)")
    def apply_10_percent_discount(self, request, queryset):
        for product in queryset:
            product.price = (product.price * Decimal('0.90')).quantize(Decimal('0.01'))
            product.save(update_fields=['price'])
        self.message_user(request, "10% discount applied to selected products.")

    @admin.action(description="Increase Price by 10%%")
    def increase_10_percent_price(self, request, queryset):
        for product in queryset:
            product.price = (product.price * Decimal('1.10')).quantize(Decimal('0.01'))
            product.save(update_fields=['price'])
        self.message_user(request, "Price increased by 10% for selected products.")

    @admin.action(description="🙈 Hide selected products from the store")
    def hide_products(self, request, queryset):
        count = 0
        for product in queryset.filter(available=True):
            product.available = False
            product.save(update_fields=['available'])
            count += 1
        self.message_user(request, f"{count} products hidden. Their past orders are unchanged.")

    def has_delete_permission(self, request, obj=None):
        """
        Deleting a sold product would delete its lines in past orders and change their totals.
        Django also asks this for every product when a category is deleted.
        """
        if obj and obj.order_items.exists():
            return False
        return super().has_delete_permission(request, obj)

    def change_view(self, request, object_id, form_url='', extra_context=None):
        product = self.get_object(request, object_id)
        if request.method == 'GET' and product and product.order_items.exists():
            self.message_user(request, "This product is part of past orders, so it can't be deleted. "
                                       "Untick “available” to hide it.", level='WARNING')
        return super().change_view(request, object_id, form_url, extra_context)

    actions = [hide_products, standardize_titles_with_ai, run_ai_vision_tagging, apply_10_percent_discount, increase_10_percent_price]
    inlines = [BundleItemInline, ProductImageInline, ProductSpecInline]
    readonly_fields = ['search_indexed_at']
    
    fieldsets = (
        ('General Information', {
            'fields': ('category', 'subcategory', 'brand', 'name', 'name_ar', 'slug', 'image', 'description', 'description_ar')
        }),
        ('Pricing & Stock', {
            'fields': ('price', 'compare_at_price', 'sale_price', 'sale_start', 'sale_end', 'stock_quantity', 'available')
        }),
        ('Display Settings', {
            'fields': ('is_featured', 'is_bundle')
        }),
        ('Smart Search', {
            'classes': ('collapse',),
            'fields': ('search_tags', 'search_indexed_at')
        }),
    )

    def product_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" class="w-10 h-10 rounded-lg object-contain bg-slate-100 dark:bg-slate-800 p-1 border border-slate-200 dark:border-slate-700 shadow-sm" />', obj.image.url)
        return "📦"
    product_preview.short_description = "Image"

    @admin.display(description="Status")
    def availability_badge(self, obj):
        if not obj.available:
            return "Hidden"
        return "Visible" if obj.stock_quantity else "Visible, out of stock"

    @admin.display(description="Featured")
    def featured_badge(self, obj):
        return "Featured" if obj.is_featured else "Standard"


@admin.register(Bundle)
class BundleAdmin(ModelAdmin):
    list_display = [
        'product_preview', 'name', 'items_summary', 'price',
        'compare_at_price', 'savings_display', 'stock_quantity',
        'availability_badge', 'featured_badge',
    ]
    list_display_links = ['product_preview', 'name']
    list_editable = ['price', 'compare_at_price', 'stock_quantity']
    list_filter = ['available', 'is_featured', 'category', 'created']
    search_fields = ['name', 'name_ar', 'description', 'bundle_items__item_name', 'bundle_items__item_name_ar']
    prepopulated_fields = {'slug': ('name',)}
    inlines = [BundleItemInline, ProductImageInline, ProductSpecInline]
    readonly_fields = ['search_indexed_at']

    fieldsets = (
        ('General Information', {
            'fields': ('name', 'name_ar', 'slug', 'category', 'brand', 'image', 'description', 'description_ar')
        }),
        ('Bundle Pricing & Stock', {
            'fields': ('price', 'compare_at_price', 'stock_quantity', 'available', 'is_featured')
        }),
        ('Optional Flash Sale Window', {
            'classes': ('collapse',),
            'fields': ('sale_price', 'sale_start', 'sale_end')
        }),
        ('Smart Search', {
            'classes': ('collapse',),
            'fields': ('search_tags', 'search_indexed_at')
        }),
    )

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .filter(is_bundle=True)
            .select_related('category', 'brand')
            .prefetch_related('bundle_items__product')
        )

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        bundles_cat = Category.objects.filter(slug='bundles').first()
        if bundles_cat:
            initial.setdefault('category', bundles_cat.pk)
        return initial

    def save_model(self, request, obj, form, change):
        obj.is_bundle = True
        if not obj.category_id:
            category, _ = Category.objects.get_or_create(
                slug='bundles',
                defaults={'name': 'Bundles & Offers', 'name_ar': 'باقات وعروض'},
            )
            obj.category = category
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.order_items.exists():
            return False
        return super().has_delete_permission(request, obj)

    def product_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" class="w-10 h-10 rounded-lg object-contain bg-slate-100 dark:bg-slate-800 p-1 border border-slate-200 dark:border-slate-700 shadow-sm" />',
                obj.image.url,
            )
        return "🎁"
    product_preview.short_description = "Image"

    @admin.display(description="Included Items")
    def items_summary(self, obj):
        items = list(obj.bundle_items.all())
        if not items:
            return "—"
        summary = ", ".join(str(item) for item in items[:3])
        if len(items) > 3:
            summary += f" (+{len(items) - 3})"
        return summary

    @admin.display(description="Savings")
    def savings_display(self, obj):
        if obj.has_compare_discount:
            return f"-{obj.formatted_bundle_savings} EGP ({obj.compare_discount_percentage}%)"
        return "—"

    @admin.display(description="Status")
    def availability_badge(self, obj):
        if not obj.available:
            return "Hidden"
        return "Visible" if obj.stock_quantity else "Visible, out of stock"

    @admin.display(description="Featured")
    def featured_badge(self, obj):
        return "Featured" if obj.is_featured else "Standard"


@admin.register(Banner)
class BannerAdmin(ModelAdmin):
    list_display = ['title', 'status_badge', 'order']
    list_filter = ['active']
    search_fields = ['title']

    @admin.display(description="Active")
    def status_badge(self, obj):
        return "Live" if obj.active else "Inactive"


@admin.register(Announcement)
class AnnouncementAdmin(ModelAdmin):
    list_display = ['message', 'is_active', 'order']
    list_editable = ['is_active', 'order']
    list_filter = ['is_active']
    search_fields = ['message']


from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from unfold.admin import TabularInline
from orders.models import Order


class UserOrderInline(TabularInline):
    model = Order
    fields = ['id', 'created', 'paid', 'total_cost']
    readonly_fields = ['id', 'created', 'paid', 'total_cost']
    can_delete = False
    extra = 0

    def total_cost(self, obj):
        return f"{obj.get_total_cost():.2f} EGP"
    total_cost.short_description = 'Total Cost'

    def has_add_permission(self, request, obj=None):
        return False


admin.site.unregister(User)

@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    inlines = [UserOrderInline]

