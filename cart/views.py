import json

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from shop.models import Product
from .cart import MAX_QUANTITY, Cart
from .forms import CartAddProductForm


def _quantity_error(product, quantity):
    """Why this quantity can't be in the cart, or None."""
    if quantity > product.stock_quantity:
        return _('Cannot add. Only %(count)s left in stock.') % {'count': product.stock_quantity}
    if quantity > MAX_QUANTITY:
        return _('You can order up to %(count)s of each product.') % {'count': MAX_QUANTITY}


def _with_toast(response, message, kind):
    response['HX-Trigger'] = json.dumps({'toast': {'message': message, 'type': kind}})
    return response


@require_POST
def cart_add(request, product_id):
    """
    Add a product to the cart.

    HTMX: returns the cart counter and a toast. Otherwise redirects to the cart,
    or to checkout for "Buy now".
    """
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id, available=True)
    form = CartAddProductForm(request.POST)
    in_cart = cart.cart.get(str(product.id), {}).get('quantity', 0)
    buy_now = 'true' in (request.POST.get('buy_now'), request.GET.get('buy_now'))
    is_htmx = request.headers.get('HX-Request')

    if not form.is_valid():
        error = _('Choose a quantity between 1 and %(count)s.') % {'count': MAX_QUANTITY}
    else:
        quantity, override = form.cleaned_data['quantity'], form.cleaned_data['override']
        error = _quantity_error(product, quantity if override else in_cart + quantity)
        if not error and not cart.add(product, quantity, override):
            error = _('Maximum cart limit (50 items) reached.')

    if error and not (buy_now and in_cart):  # "Buy now" on something already in the cart just checks out
        if is_htmx:
            return _with_toast(HttpResponse(status=204), error, 'error')
        messages.error(request, error)
        return redirect('cart:cart_detail')

    if buy_now:
        if is_htmx:
            response = HttpResponse()
            response['HX-Redirect'] = reverse('orders:order_create')
            return response
        return redirect('orders:order_create')

    if is_htmx:
        response = render(request, 'cart/partials/cart_counter.html', {'cart': cart})
        return _with_toast(response, _('"%(name)s" added to cart!') % {'name': product.display_name}, 'success')
    return redirect('cart:cart_detail')


@require_POST
def cart_update(request, product_id):
    """Set the quantity of a product already in the cart. HTMX gets the cart content back."""
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    form = CartAddProductForm(request.POST)

    if not form.is_valid():
        error = _('Choose a quantity between 1 and %(count)s.') % {'count': MAX_QUANTITY}
    else:
        error = _quantity_error(product, form.cleaned_data['quantity'])
        if not error:
            cart.add(product, form.cleaned_data['quantity'], override_quantity=True)

    if request.headers.get('HX-Request'):
        response = render(request, 'cart/partials/cart_content.html', _build_cart_context(request, cart))
        return _with_toast(response, error, 'error') if error else response
    if error:
        messages.error(request, error)
    return redirect('cart:cart_detail')


@require_POST
def cart_remove(request, product_id):
    """Remove a product from the cart. HTMX gets the cart content back."""
    cart = Cart(request)
    cart.remove(get_object_or_404(Product, id=product_id))
    if request.headers.get('HX-Request'):
        return render(request, 'cart/partials/cart_content.html', _build_cart_context(request, cart))
    return redirect('cart:cart_detail')


def cart_detail(request):
    """Display the full cart page."""
    return render(request, 'cart/detail.html', _build_cart_context(request, Cart(request)))


def session_coupon(request):
    """The coupon in the session if it can still be used. Clears it otherwise."""
    from coupons.models import Coupon
    coupon_id = request.session.get('coupon_id')
    if not coupon_id:
        return None
    now = timezone.now()
    coupon = Coupon.objects.filter(id=coupon_id, valid_from__lte=now, valid_to__gte=now, active=True).first()
    if coupon and coupon.can_be_used():
        return coupon
    request.session['coupon_id'] = None
    return None


def _build_cart_context(request, cart):
    """Totals and coupon data shared by the cart, its partials and checkout."""
    from coupons.models import Coupon
    from orders.shipping import FREE_SHIPPING_THRESHOLD, shipping_cost_for

    now = timezone.now()
    coupon = session_coupon(request)
    subtotal = cart.get_total_price()
    discount_amount = coupon.get_discount_amount(subtotal) if coupon else 0
    total = subtotal - discount_amount
    shipping_cost = shipping_cost_for(total, coupon)

    return {
        'cart': cart,
        'is_htmx': bool(request.headers.get('HX-Request')),
        'coupon': coupon,
        'coupon_code': coupon.code if coupon else None,
        'discount': coupon.discount if coupon else 0,
        'discount_amount': discount_amount,
        'total_before_discount': subtotal,
        'total_after_discount': total,
        'shipping_cost': shipping_cost,
        'free_shipping_left': max(FREE_SHIPPING_THRESHOLD - total, 0) if shipping_cost else 0,
        'grand_total': total + shipping_cost,
        'active_coupons': [
            c for c in Coupon.objects.filter(active=True, valid_from__lte=now, valid_to__gte=now)[:6]
            if c.can_be_used()
        ],
    }
