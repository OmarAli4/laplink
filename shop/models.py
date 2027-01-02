from decimal import Decimal
import io
import logging
import os
from PIL import Image
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import models
from django.urls import reverse
from django.utils.translation import get_language

logger = logging.getLogger(__name__)


def optimize_image_to_webp(image_field, max_dimension=1200, quality=82):
    """
    Optimizes an uploaded image file:
    1. Resizes large dimensions (max_dimension px on longest side).
    2. Converts to modern WebP format.
    3. Retains alpha transparency if RGBA / P mode.
    4. Replaces the file with the compressed WebP ContentFile.
    """
    if not image_field or not getattr(image_field, 'name', ''):
        return
    if image_field.name.lower().endswith('.webp'):
        return
    if getattr(image_field, '_committed', True):
        return
    try:
        img = Image.open(image_field)

        # Handle orientation if EXIF metadata present
        try:
            from PIL import ImageOps
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        # Handle color modes
        if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
            img = img.convert('RGBA')
        else:
            img = img.convert('RGB')

        # Resize if oversized
        if img.width > max_dimension or img.height > max_dimension:
            img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

        output_io = io.BytesIO()
        img.save(output_io, format='WEBP', quality=quality, method=6, optimize=True)
        output_io.seek(0)

        # Generate new filename with .webp
        base_name, _ = os.path.splitext(image_field.name)
        new_name = f"{base_name}.webp"

        image_field.save(new_name, ContentFile(output_io.getvalue()), save=False)
    except Exception:
        logger.exception('Image %s could not be converted to WebP', image_field.name)


class Category(models.Model):
    name = models.CharField(max_length=200)
    name_ar = models.CharField(max_length=200, blank=True, default='')
    slug = models.SlugField(max_length=200, unique=True)
    brands = models.ManyToManyField('Brand', related_name='categories', blank=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('shop:product_list_by_category', args=[self.slug])


class Brand(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    logo = models.ImageField(upload_to='brands/%Y/%m/%d', blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.logo:
            optimize_image_to_webp(self.logo, max_dimension=400, quality=85)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('shop:brand_detail', args=[self.slug])

    @property
    def logo_url(self):
        """Returns uploaded brand logo URL or authentic static vector SVG fallback."""
        if self.logo:
            try:
                return self.logo.url
            except Exception:
                pass

        slug = (self.slug or '').lower().replace('_', '-')
        name = (self.name or '').lower()

        static_brands = [
            'apple', 'dell', 'hp', 'lenovo', 'asus', 'logitech', 'tp-link',
            'ugreen', 'bange', 'anker', 'samsung', 'mcdodo', 'huion', 'veikk',
            'wacom', 'arctic', 'sony', 'xiaomi', 'razer'
        ]

        from django.templatetags.static import static
        for b in static_brands:
            if b in slug or b in name:
                return static(f'img/brands/{b}.svg')

        return static('img/brands/generic.svg')


class SubCategory(models.Model):
    category = models.ForeignKey(Category, related_name='subcategories', on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    name_ar = models.CharField(max_length=150, blank=True)
    slug = models.SlugField(max_length=150)
    icon = models.CharField(max_length=30, blank=True, default="⚡", help_text="Emoji or icon code, e.g. 🖱️, ⌨️, 🎧, 🎒")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']
        verbose_name = 'Subcategory'
        verbose_name_plural = 'Subcategories'
        unique_together = ('category', 'slug')

    def __str__(self):
        return f"{self.category.name} → {self.name}"

    def get_absolute_url(self):
        return reverse('shop:product_list_by_subcategory', args=[self.category.slug, self.slug])


class Product(models.Model):
    category = models.ForeignKey(
        Category, related_name='products', on_delete=models.CASCADE
    )
    subcategory = models.ForeignKey(
        SubCategory, related_name='products', on_delete=models.SET_NULL, null=True, blank=True
    )
    brand = models.ForeignKey(
        Brand, related_name='products', on_delete=models.SET_NULL, null=True, blank=True
    )
    name = models.CharField(max_length=200)
    name_ar = models.CharField(max_length=200, blank=True, default='',
        help_text="Shown on Arabic pages. Leave empty to show the English name.")
    slug = models.SlugField(max_length=200)
    image = models.ImageField(upload_to='products/%Y/%m/%d', blank=True)
    description = models.TextField(blank=True)
    description_ar = models.TextField(blank=True, default='',
        help_text="Shown on Arabic pages. Leave empty to show the English description.")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    compare_at_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Original combined price before bundle savings (e.g. 1650 when bundle price is 1250)."
    )
    sale_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    sale_start = models.DateTimeField(null=True, blank=True, db_index=True)
    sale_end = models.DateTimeField(null=True, blank=True, db_index=True)
    stock_quantity = models.PositiveIntegerField(default=0)
    available = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False, help_text="Show this product on the home page")
    is_bundle = models.BooleanField(
        default=False, db_index=True,
        help_text="Mark this product as a multi-item bundle offer"
    )
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    # --- Smart search index (managed automatically, do not edit by hand) ---
    search_text = models.TextField(blank=True, editable=False,
        help_text="Normalized searchable document built from name, brand, category, specs, description, tags")
    search_tags = models.TextField(blank=True,
        help_text="AI-generated search keywords (English + Arabic), comma separated. Editable by staff.")
    search_embedding = models.JSONField(null=True, blank=True, editable=False)
    search_hash = models.CharField(max_length=64, blank=True, editable=False, db_index=True,
        help_text="SHA-256 of the source content used for the current tags/embedding")
    search_indexed_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['id', 'slug']),
            models.Index(fields=['available', 'is_featured']),
            models.Index(fields=['available', 'is_bundle']),
            models.Index(fields=['available', 'category']),
            models.Index(fields=['available', 'subcategory']),
            models.Index(fields=['available', 'brand']),
            models.Index(fields=['created']),
        ]

    def __str__(self):
        return self.name

    @property
    def is_on_sale(self):
        """Check if product is currently within a valid sale window."""
        from django.utils import timezone
        if self.sale_price and self.sale_start and self.sale_end:
            now = timezone.now()
            return self.sale_start <= now <= self.sale_end
        return False

    @property
    def current_price(self):
        """Returns sale_price if active, else base price."""
        if self.is_on_sale:
            return self.sale_price
        return self.price

    @property
    def formatted_current_price(self):
        """Returns integer comma-separated current price (e.g. '2,499')."""
        val = self.current_price
        if val is None:
            return "0"
        return f"{int(round(val)):,}"

    @property
    def formatted_base_price(self):
        """Returns integer comma-separated original price (e.g. '2,999')."""
        if self.price is None:
            return "0"
        return f"{int(round(self.price)):,}"

    @property
    def discount_percentage(self):
        """Returns the integer percentage of the discount."""
        if self.is_on_sale and self.price > 0:
            return int(((self.price - self.sale_price) / self.price) * 100)
        return 0

    @property
    def has_compare_discount(self):
        """True when compare_at_price is set higher than the active selling price."""
        return bool(self.compare_at_price and self.compare_at_price > self.current_price)

    @property
    def bundle_savings(self):
        """Amount saved compared to compare_at_price, or 0."""
        if self.has_compare_discount:
            return self.compare_at_price - self.current_price
        return Decimal('0')

    @property
    def formatted_compare_at_price(self):
        """Returns integer comma-separated compare-at price (e.g. '1,650')."""
        if self.compare_at_price is None:
            return "0"
        return f"{int(round(self.compare_at_price)):,}"

    @property
    def formatted_bundle_savings(self):
        """Returns integer comma-separated bundle savings (e.g. '400')."""
        return f"{int(round(self.bundle_savings)):,}"

    @property
    def compare_discount_percentage(self):
        """Integer discount percentage relative to compare_at_price."""
        if self.has_compare_discount and self.compare_at_price > 0:
            return int(((self.compare_at_price - self.current_price) / self.compare_at_price) * 100)
        return 0

    @property
    def average_rating(self):
        from django.db.models import Avg
        result = self.reviews.aggregate(Avg('rating'))['rating__avg']
        return round(result, 1) if result else 0.0

    @property
    def review_count(self):
        return self.reviews.count()

    @property
    def display_name(self):
        """Name in the visitor's language, falling back to English."""
        return (self.name_ar if get_language() == 'ar' else '') or self.name

    @property
    def display_description(self):
        return (self.description_ar if get_language() == 'ar' else '') or self.description

    def get_absolute_url(self):
        return reverse('shop:product_detail', args=[self.id, self.slug])

    def save(self, *args, **kwargs):
        if self.image:
            optimize_image_to_webp(self.image, max_dimension=1200, quality=82)
        super().save(*args, **kwargs)


class Banner(models.Model):
    title = models.CharField(max_length=200, help_text="Internal name for the banner")
    image = models.ImageField(upload_to='banners/%Y/%m/%d')
    link = models.URLField(blank=True, help_text="Optional URL to redirect when clicked")
    active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0, help_text="Order in which banners are displayed (lowest first)")

    class Meta:
        ordering = ['order', '-id']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.image:
            optimize_image_to_webp(self.image, max_dimension=1600, quality=82)
        super().save(*args, **kwargs)


class ProductImage(models.Model):
    product = models.ForeignKey(Product, related_name='images', on_delete=models.CASCADE)
    image = models.ImageField(upload_to='products/gallery/%Y/%m/%d')
    alt_text = models.CharField(max_length=200, blank=True, help_text="Text for screen readers and SEO")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"Image for {self.product.name}"

    def save(self, *args, **kwargs):
        if self.image:
            optimize_image_to_webp(self.image, max_dimension=1200, quality=82)
        super().save(*args, **kwargs)


class Wishlist(models.Model):
    from django.conf import settings
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='wishlist', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='wishlisted_by', on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product')
        ordering = ['-added_at']

    def __str__(self):
        return f"{self.user.username}'s wishlist item: {self.product.name}"


from django.core.validators import MinValueValidator, MaxValueValidator

class Review(models.Model):
    product = models.ForeignKey(Product, related_name='reviews', on_delete=models.CASCADE)
    user = models.ForeignKey('auth.User', related_name='reviews', on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    content = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('product', 'user')

    def __str__(self):
        return f"Review by {self.user.username} for {self.product.name}"



class ProductSpec(models.Model):
    product = models.ForeignKey(Product, related_name='specs', on_delete=models.CASCADE)
    name = models.CharField(max_length=100, help_text="e.g. RAM, CPU, Storage, Battery")
    value = models.CharField(max_length=200, help_text="e.g. 16 GB DDR5, Intel i7-13700H")
    numeric_value = models.FloatField(null=True, blank=True, help_text="Numeric value for comparison, e.g. 16 for 16GB")
    unit = models.CharField(max_length=50, blank=True, help_text="e.g. GB, GHz, mAh, hrs")
    icon = models.CharField(max_length=10, blank=True, default="⚡", help_text="Emoji or icon code")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return f"{self.product.name} - {self.name}: {self.value}"


class Bundle(Product):
    """Proxy model giving Bundles their own dedicated section in Django Admin."""

    class Meta:
        proxy = True
        verbose_name = 'Bundle'
        verbose_name_plural = 'Bundles'


class BundleItem(models.Model):
    """A single item inside a Bundle — either linked to a store Product or free text."""
    bundle = models.ForeignKey(Product, related_name='bundle_items', on_delete=models.CASCADE)
    product = models.ForeignKey(
        Product, related_name='included_in_bundles', on_delete=models.SET_NULL, null=True, blank=True,
        help_text="Optional: link to an existing product in the store."
    )
    item_name = models.CharField(
        max_length=200, blank=True,
        help_text="Item name in English (optional if linked to a store product)."
    )
    item_name_ar = models.CharField(
        max_length=200, blank=True,
        help_text="Item name in Arabic (optional)."
    )
    quantity = models.PositiveIntegerField(default=1)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'Bundle Item'
        verbose_name_plural = 'Bundle Items'

    @property
    def display_name(self):
        if get_language() == 'ar':
            return self.item_name_ar or (self.product.display_name if self.product else '') or self.item_name
        return self.item_name or (self.product.display_name if self.product else '') or self.item_name_ar

    def clean(self):
        super().clean()
        if not self.product_id and not (self.item_name or '').strip() and not (self.item_name_ar or '').strip():
            raise ValidationError("Select an existing product or enter an item name (English or Arabic).")
        if self.product_id and self.bundle_id and self.product_id == self.bundle_id:
            raise ValidationError("A bundle cannot include itself.")

    def __str__(self):
        label = self.item_name or (self.product.name if self.product else '') or self.item_name_ar or 'Item'
        return f"{self.quantity}x {label}" if self.quantity > 1 else label


class Announcement(models.Model):
    message = models.CharField(max_length=255, help_text="Text of the announcement")
    is_active = models.BooleanField(default=True, help_text="Toggle to show/hide this announcement")
    order = models.PositiveIntegerField(default=0, help_text="Order in which announcements appear")

    class Meta:
        ordering = ['order', 'id']
        verbose_name = "Announcement"
        verbose_name_plural = "Announcements"

    def __str__(self):
        return self.message
