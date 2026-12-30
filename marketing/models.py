from decimal import Decimal
from django.db import models
from django.db.models import Q
from django.db.models.signals import m2m_changed, pre_delete
from django.dispatch import receiver
from django.utils import timezone
from shop.models import Product, Category
from coupons.models import Coupon
from django.utils.crypto import get_random_string

class FlashSale(models.Model):
    name = models.CharField(max_length=200, help_text="e.g. Black Friday Cyber Sale")
    discount_percentage = models.PositiveIntegerField(help_text="e.g. 15 for 15% off")
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    categories = models.ManyToManyField(Category, blank=True, related_name='flash_sales')
    specific_products = models.ManyToManyField(Product, blank=True, related_name='flash_sales')
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.discount_percentage}%)"

    def linked_products(self):
        if not self.pk:
            return Product.objects.none()
        return Product.objects.filter(
            Q(id__in=self.specific_products.values('id')) | Q(category__in=self.categories.all()))

    def apply_to_products(self, products=None):
        """Copy the discount to the linked products' own sale fields."""
        if not self.is_active or not self.pk:
            return
        multiplier = (Decimal('100') - min(self.discount_percentage, 100)) / Decimal('100')
        for product in self.linked_products() if products is None else products:
            product.sale_price = (product.price * multiplier).quantize(Decimal('0.01'))
            product.sale_start = self.start_time
            product.sale_end = self.end_time
            product.save(update_fields=['sale_price', 'sale_start', 'sale_end'])

    def remove_from_products(self, products):
        """
        End this sale on the given products, then put back any other active sale they belong to.
        The sale dates show whether a product's current sale came from here.
        """
        for product in products:
            if (product.sale_start, product.sale_end) != (self.start_time, self.end_time):
                continue
            product.sale_price = product.sale_start = product.sale_end = None
            product.save(update_fields=['sale_price', 'sale_start', 'sale_end'])
            other = (FlashSale.objects.filter(is_active=True, end_time__gt=timezone.now())
                     .filter(Q(specific_products=product) | Q(categories=product.category_id))
                     .exclude(pk=self.pk).order_by('-pk').first())
            if other:
                other.apply_to_products([product])

    def save(self, *args, **kwargs):
        old = FlashSale.objects.filter(pk=self.pk).first() if self.pk else None
        super().save(*args, **kwargs)
        if old:
            old.remove_from_products(list(old.linked_products()))
            self.apply_to_products()


@receiver(m2m_changed, sender=FlashSale.categories.through)
@receiver(m2m_changed, sender=FlashSale.specific_products.through)
def update_flash_sale_products(sender, instance, action, **kwargs):
    if not isinstance(instance, FlashSale):
        return
    if action in ('pre_remove', 'pre_clear'):
        instance._linked_before = list(instance.linked_products())
    elif action in ('post_remove', 'post_clear'):
        still_linked = set(instance.linked_products().values_list('id', flat=True))
        instance.remove_from_products([p for p in instance._linked_before if p.id not in still_linked])
    elif action == 'post_add':
        instance.apply_to_products()


@receiver(pre_delete, sender=FlashSale)
def end_deleted_flash_sale(sender, instance, **kwargs):
    instance.remove_from_products(list(instance.linked_products()))


class CouponBatch(models.Model):
    name = models.CharField(max_length=100, help_text="e.g. Summer Influencer Batch")
    prefix = models.CharField(max_length=10, help_text="e.g. SUM for SUM-XXXXX")
    quantity = models.PositiveIntegerField(default=100, help_text="How many codes to generate")
    discount_percentage = models.PositiveIntegerField(default=10)
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()
    generated = models.BooleanField(default=False)

    def __str__(self):
        return f"Batch: {self.name} ({self.quantity} codes)"

    def generate_codes(self):
        if not self.generated:
            existing_codes = set(
                Coupon.objects.filter(code__startswith=f"{self.prefix}-").values_list('code', flat=True)
            )
            coupons_to_create = []
            attempts = 0
            max_attempts = self.quantity * 5 + 20
            while len(coupons_to_create) < self.quantity and attempts < max_attempts:
                attempts += 1
                code = f"{self.prefix}-{get_random_string(length=6).upper()}"
                if code in existing_codes:
                    continue
                existing_codes.add(code)
                coupons_to_create.append(Coupon(
                    code=code,
                    valid_from=self.valid_from,
                    valid_to=self.valid_to,
                    discount=self.discount_percentage,
                    active=True
                ))
            Coupon.objects.bulk_create(coupons_to_create, ignore_conflicts=True)
            self.generated = True
            self.save(update_fields=['generated'])
