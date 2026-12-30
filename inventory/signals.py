from django.db.models import F
from django.db.models.signals import post_save
from django.dispatch import receiver
from orders.models import Order, ReturnRequest
from shop.models import Product
from .models import InventoryLog, PurchaseOrder


def _order_logs(order):
    """Every stock movement of this order: the sale, a cancellation and any returns."""
    notes = [f"Order #{order.id}", f"Cancelled Order #{order.id}"]
    notes += [f"Return #{pk}" for pk in order.returns.values_list('id', flat=True)]
    return InventoryLog.objects.filter(note__in=notes, reason__in=('sale', 'return'))


def _restock(order, user, note):
    """Put the order's items back once, whether it was cancelled, returned or both."""
    logs = _order_logs(order)
    if not logs.filter(reason='sale').exists() or logs.filter(reason='return').exists():
        return
    for item in order.items.select_related('product'):
        Product.objects.filter(id=item.product_id).update(stock_quantity=F('stock_quantity') + item.quantity)
        InventoryLog.objects.create(
            product=item.product, quantity_change=item.quantity, reason='return', user=user, note=note)


@receiver(post_save, sender=Order)
def log_order_inventory(sender, instance, created, **kwargs):
    if instance.status == 'processing':
        sale_note = f"Order #{instance.id}"
        if not InventoryLog.objects.filter(reason='sale', note=sale_note).exists():
            for item in instance.items.select_related('product').all():
                product = item.product
                Product.objects.filter(id=product.id).update(
                    stock_quantity=F('stock_quantity') - item.quantity
                )
                product.refresh_from_db(fields=['stock_quantity'])
                if product.stock_quantity < 0:
                    product.stock_quantity = 0
                    product.save(update_fields=['stock_quantity'])

                InventoryLog.objects.create(
                    product=product,
                    quantity_change=-item.quantity,
                    reason='sale',
                    user=instance.user,
                    note=sale_note,
                )
    elif instance.status == 'cancelled':
        _restock(instance, instance.user, f"Cancelled Order #{instance.id}")


@receiver(post_save, sender=ReturnRequest)
def process_return_inventory(sender, instance, created, **kwargs):
    if instance.status == 'approved':
        _restock(instance.order, instance.user, f"Return #{instance.id}")


@receiver(post_save, sender=Product)
def check_low_stock(sender, instance, created, **kwargs):
    LOW_STOCK_THRESHOLD = 10
    if not isinstance(instance.stock_quantity, int):
        instance.refresh_from_db(fields=['stock_quantity'])
    if instance.stock_quantity < LOW_STOCK_THRESHOLD:
        po_exists = PurchaseOrder.objects.filter(
            product=instance,
            status__in=['draft', 'sent']
        ).exists()
        if not po_exists:
            PurchaseOrder.objects.create(
                product=instance,
                requested_quantity=50,
                status='draft'
            )
