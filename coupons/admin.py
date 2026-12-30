from django.contrib import admin
from django.utils import timezone
from unfold.admin import ModelAdmin
from .admin_forms import PercentageForm
from .models import Coupon


@admin.register(Coupon)
class CouponAdmin(ModelAdmin):
    form = PercentageForm
    list_display = ['code', 'discount_display', 'free_shipping_badge', 'valid_from', 'valid_to', 'usage_limit', 'times_used', 'status_badge']
    list_filter = ['active', 'is_free_shipping', 'valid_from', 'valid_to']
    search_fields = ['code', 'description']
    readonly_fields = ['times_used']
    
    fieldsets = (
        ('Coupon Details', {
            'fields': ('code', 'description', 'active')
        }),
        ('Discount & Perks', {
            'fields': ('discount_type', 'discount', 'is_free_shipping')
        }),
        ('Rules & Limits', {
            'fields': ('valid_from', 'valid_to', 'usage_limit')
        }),
        ('Analytics', {
            'fields': ('times_used',),
            'classes': ('collapse',),
        }),
    )

    @admin.display(description="Status")
    def status_badge(self, obj):
        now = timezone.now()
        if not obj.active:
            return "Turned off"
        if now < obj.valid_from:
            return "Scheduled"
        if now > obj.valid_to:
            return "Expired"
        return "Active" if obj.can_be_used() else "Used up"

    @admin.display(description="Discount", ordering='discount')
    def discount_display(self, obj):
        return f"{obj.discount} EGP" if obj.discount_type == 'fixed' else f"{obj.discount}%"

    @admin.display(description="Free Shipping")
    def free_shipping_badge(self, obj):
        return "Free Shipping" if obj.is_free_shipping else "Standard Shipping"
