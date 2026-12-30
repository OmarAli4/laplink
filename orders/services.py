from django.db import transaction
from django.db.models import F, Q
from django.utils.translation import gettext as _

from emails.services import NotificationService
from shop.services import InventoryService
from .models import OrderItem


class InsufficientStockError(Exception):
    """Raised when a product has insufficient stock at checkout time."""


class CouponUnavailableError(Exception):
    """Raised when the coupon's last use was taken by another order."""


class CheckoutFacade:
    """
    Facade orchestrating the checkout process and decoupling the view
    from the various subsystems.
    """

    @staticmethod
    def process_checkout(order, cart, user=None, coupon=None):
        from coupons.models import Coupon
        from inventory.models import InventoryLog
        from shop.models import Product

        with transaction.atomic():
            # 1. Attach user and coupon, save order
            if user and user.is_authenticated:
                order.user = user

            if coupon:
                order.coupon = coupon
                order.discount = coupon.discount
                order.discount_type = coupon.discount_type
                # A coupon use is counted here and only here. Cancelling the order gives it back.
                counted = (Coupon.objects.filter(id=coupon.id)
                           .filter(Q(usage_limit=0) | Q(times_used__lt=F('usage_limit')))
                           .update(times_used=F('times_used') + 1))
                if not counted:
                    raise CouponUnavailableError(_('This coupon has reached its usage limit.'))

            order.save()

            # 2. Iterate cart, validate stock, and create order items
            for item in cart:
                # Lock the product row to prevent concurrent modifications
                product = Product.objects.select_for_update().get(id=item['product'].id)

                if product.stock_quantity < item['quantity']:
                    raise InsufficientStockError(
                        _('Only %(count)s of "%(name)s" left in stock. Please update your cart.')
                        % {'count': product.stock_quantity, 'name': product.display_name}
                    )

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    price=item['price'],
                    quantity=item['quantity'],
                )
                # 3. Securely deduct stock via InventoryService
                InventoryService.deduct_stock(product, item['quantity'])
                InventoryLog.objects.create(
                    product=product,
                    quantity_change=-item['quantity'],
                    reason='sale',
                    user=order.user,
                    note=f"Order #{order.id}",
                )

        # 4. Clear the cart (outside transaction — order is committed)
        cart.clear()

        # 5. Send Order Confirmation Email
        NotificationService.send_order_confirmation(order)

        # 6. Log User Activity
        if user and user.is_authenticated:
            from actions.utils import create_action
            create_action(user, 'placed an order for', order)
