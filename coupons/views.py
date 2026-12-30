import json

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .forms import CouponApplyForm
from .models import Coupon


def _perks(coupon):
    if coupon.discount_type == 'fixed':
        text = _('%(amount)s EGP off') % {'amount': coupon.discount}
    else:
        text = _('%(pct)s%% off') % {'pct': coupon.discount}
    return f"{text} + {_('Free Shipping')}" if coupon.is_free_shipping else text


@require_POST
def coupon_apply(request):
    """
    Apply a coupon code. HTMX requests get the updated totals back (cart or checkout summary)
    plus a toast; plain form posts are redirected to where they came from.
    """
    from cart.cart import Cart
    from cart.views import _build_cart_context

    now = timezone.now()
    form = CouponApplyForm(request.POST)
    coupon = Coupon.objects.filter(
        code__iexact=form.cleaned_data['code'], valid_from__lte=now, valid_to__gte=now, active=True,
    ).first() if form.is_valid() else None

    if coupon and coupon.can_be_used():
        request.session['coupon_id'] = coupon.id
        applied = True
        message = _('Coupon "%(code)s" applied — %(perk)s!') % {'code': coupon.code, 'perk': _perks(coupon)}
    else:
        request.session['coupon_id'] = None
        applied = False
        message = _('This coupon has reached its usage limit.') if coupon else _('Invalid or expired coupon code.')

    at_checkout = 'checkout' in request.POST
    if not request.headers.get('HX-Request'):
        (messages.success if applied else messages.error)(request, message)
        return redirect('orders:order_create' if at_checkout else 'cart:cart_detail')

    context = _build_cart_context(request, Cart(request))
    context['coupon_message' if applied else 'coupon_error'] = message
    context['swap_totals'] = at_checkout
    template = 'orders/order/partials/summary.html' if at_checkout else 'cart/partials/cart_summary.html'
    response = render(request, template, context)
    response['HX-Trigger'] = json.dumps({'toast': {'message': message, 'type': 'success' if applied else 'error'}})
    return response
