from django.db import models
from django.utils.translation import gettext as _
from django.conf import settings
from decimal import Decimal
from django.core.validators import MinValueValidator
from shop.models import Product, optimize_image_to_webp
from coupons.models import Coupon


class Order(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending Payment'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    )

    DISCOUNT_CHOICES = (
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed Amount'),
    )

    PAYMENT_METHOD_CHOICES = (
        ('cod', 'Cash on Delivery (الدفع عند الاستلام)'),
        ('instapay', 'InstaPay (انستا باي)'),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='orders',
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100, blank=True, default='')
    email = models.EmailField(blank=True, default='')
    phone = models.CharField(max_length=30, blank=True, default='')
    address = models.CharField(max_length=250)
    postal_code = models.CharField(max_length=20, blank=True, default='')
    city = models.CharField(max_length=100)
    delivery_notes = models.TextField(blank=True, default='')

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        default='cod'
    )
    shipping_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )
    instapay_reference = models.CharField(
        max_length=120,
        blank=True,
        default='',
        help_text="Sender InstaPay handle, mobile number, or transaction reference"
    )
    payment_proof = models.ImageField(
        upload_to='orders/payment_proofs/%Y/%m/%d',
        blank=True,
        null=True
    )

    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    paid = models.BooleanField(default=False)
    coupon = models.ForeignKey(
        Coupon, related_name='orders',
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    discount_type = models.CharField(max_length=20, choices=DISCOUNT_CHOICES, default='percentage')
    discount = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0)],
    )
    tracking_number = models.CharField(max_length=100, blank=True)
    shipping_provider = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ['-created']
        indexes = [
            models.Index(fields=['user', '-created']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f'Order {self.id}'

    @property
    def status_label(self):
        """The status in the customer's language. A cash order isn't waiting for a payment."""
        if self.status == 'pending' and self.payment_method == 'cod':
            return _('Awaiting confirmation')
        return {
            'pending': _('Pending Payment'), 'processing': _('Processing'), 'shipped': _('Shipped'),
            'delivered': _('Delivered'), 'cancelled': _('Cancelled'),
        }[self.status]

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def save(self, *args, **kwargs):
        if self.payment_proof:
            optimize_image_to_webp(self.payment_proof, max_dimension=1200, quality=82)
        super().save(*args, **kwargs)

    def get_items_subtotal(self):
        return sum((item.get_cost() for item in self.items.all()), Decimal('0'))

    def get_discount_amount(self):
        from coupons.strategies import get_discount_strategy
        subtotal = self.get_items_subtotal()
        strategy = get_discount_strategy(self.discount_type)
        return strategy.calculate_discount(subtotal, Decimal(self.discount))

    def get_total_cost(self):
        subtotal = self.get_items_subtotal()
        discount_amt = self.get_discount_amount()
        shipping = Decimal(self.shipping_cost or 0)
        return max(Decimal('0.00'), subtotal - discount_amt) + shipping


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='order_items', on_delete=models.CASCADE)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return str(self.id)

    def get_cost(self):
        return self.price * self.quantity


class ReturnRequest(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('refunded', 'Refunded'),
    )

    order = models.ForeignKey(Order, related_name='returns', on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='returns', on_delete=models.CASCADE)
    reason = models.TextField(help_text="Customer reason for return")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return f"Return #{self.id} for Order #{self.order.id}"
