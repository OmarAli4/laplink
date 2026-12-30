from django.db.models import F
from django.utils.translation import gettext as _


class InventoryService:
    """
    Handles inventory and stock-related business logic.
    """

    @staticmethod
    def deduct_stock(product, quantity):
        """
        Securely deducts stock using atomic DB-level F expressions and refreshes the instance.
        """
        ProductModel = type(product)
        updated = ProductModel.objects.filter(
            id=product.id,
            stock_quantity__gte=quantity,
        ).update(stock_quantity=F('stock_quantity') - quantity)
        product.refresh_from_db(fields=['stock_quantity'])
        if not updated:
            from orders.services import InsufficientStockError
            raise InsufficientStockError(
                _('Only %(count)s of "%(name)s" left in stock. Please update your cart.')
                % {'count': product.stock_quantity, 'name': product.display_name}
            )
        from inventory.signals import check_low_stock
        check_low_stock(sender=ProductModel, instance=product, created=False)
