from decimal import Decimal

FLAT_SHIPPING_COST = Decimal('120.00')
FREE_SHIPPING_THRESHOLD = Decimal('5000.00')


def shipping_cost_for(subtotal_after_discount, coupon=None):
    if (coupon and coupon.is_free_shipping) or subtotal_after_discount >= FREE_SHIPPING_THRESHOLD:
        return Decimal('0.00')
    return FLAT_SHIPPING_COST
