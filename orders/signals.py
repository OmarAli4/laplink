from django.db import transaction
from django.db.models import F
from django.db.models.signals import pre_save
from django.dispatch import receiver

from emails.services import NotificationService
from .models import Order

@receiver(pre_save, sender=Order)
def order_status_changed(sender, instance, **kwargs):
    """
    A paid pending order moves to processing, a cancelled order gives its coupon use back,
    and the customer gets an email when the status changes.
    """
    old_order = Order.objects.filter(id=instance.id).first() if instance.id else None
    if instance.paid and instance.status == 'pending' and not (old_order and old_order.paid):
        instance.status = 'processing'
    if not old_order or old_order.status == instance.status:
        return

    if instance.coupon_id and 'cancelled' in (old_order.status, instance.status):
        from coupons.models import Coupon
        coupons = Coupon.objects.filter(id=instance.coupon_id)
        if instance.status == 'cancelled':
            coupons.filter(times_used__gt=0).update(times_used=F('times_used') - 1)
        else:  # reopened
            coupons.update(times_used=F('times_used') + 1)

    transaction.on_commit(lambda: NotificationService.send_order_status(instance))
