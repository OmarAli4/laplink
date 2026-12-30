import re
import time
import uuid
from decimal import Decimal
from urllib.parse import quote

from django.contrib import messages
from django.core.cache import cache
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from cart.cart import Cart
from cart.views import _build_cart_context, session_coupon
from shop.models import Product
from shop.utils import add_hit, client_ip, hits, parse_int
from .forms import EGYPT_GOVERNORATES, OrderCreateForm
from .models import Order
from .services import CheckoutFacade, CouponUnavailableError, InsufficientStockError
from .shipping import shipping_cost_for

STORE_INSTAPAY_NUMBER = '01009019079'
STORE_WHATSAPP_INTL = '201009019079'


def _build_whatsapp_order_url(order):
    """Generates a pre-filled WhatsApp confirmation URL for 01009019079."""
    payment_label = "انستا باي (InstaPay)" if order.payment_method == 'instapay' else "الدفع عند الاستلام (COD)"
    items_text = "\n".join(
        f"• {item.quantity}x {item.product.name} ({item.get_cost()} ج.م)" for item in order.items.all())

    msg = (
        f"أهلاً Lap Link 👋\n"
        f"أرغب في تأكيد طلبي رقم #{order.id}\n\n"
        f"👤 الاسم: {order.full_name}\n"
        f"📱 الموبايل: {order.phone}\n"
        f"📍 المحافظة: {order.city}\n"
        f"🏠 العنوان: {order.address}\n"
        f"💳 طريقة الدفع: {payment_label}\n"
    )
    if order.payment_method == 'instapay':
        if order.instapay_reference:
            msg += f"🔖 مرجع انستا باي: {order.instapay_reference}\n"
        msg += "📸 (مرفق إيصال تحويل InstaPay)\n"

    msg += (
        f"\n📦 المنتجات:\n{items_text}\n"
        f"🚚 الشحن: {order.shipping_cost} ج.م\n"
        f"💰 الإجمالي النهائي: {order.get_total_cost()} ج.م"
    )
    return f"https://wa.me/{STORE_WHATSAPP_INTL}?text={quote(msg)}"


def _remember_order_in_session(request, order_id):
    recent = [i for i in request.session.get('recent_order_ids', []) if i != order_id]
    request.session['recent_order_ids'] = (recent + [order_id])[-20:]


class ExpressCart(list):
    """One product bought directly, without touching the shopping cart."""
    def clear(self):
        pass


def _place_order(request, form, cart, express_product):
    """Create the order. Raises InsufficientStockError or CouponUnavailableError."""
    order = form.save(commit=False)
    user = request.user if request.user.is_authenticated else None
    if express_product:
        price = express_product.current_price
        order.shipping_cost = shipping_cost_for(price)
        items = ExpressCart([{'product': express_product, 'price': price, 'quantity': 1}])
        CheckoutFacade.process_checkout(order=order, cart=items, user=user)
    else:
        coupon = session_coupon(request)
        subtotal = cart.get_total_price()
        discount = coupon.get_discount_amount(subtotal) if coupon else Decimal('0.00')
        order.shipping_cost = shipping_cost_for(subtotal - discount, coupon)
        CheckoutFacade.process_checkout(order=order, cart=cart, user=user, coupon=coupon)
        request.session['coupon_id'] = None
    return order


def order_create(request):
    cart = Cart(request)
    express_product = None
    express_product_id = request.POST.get('express_product_id') or request.GET.get('express_product_id')
    if express_product_id:
        express_product = get_object_or_404(Product, id=parse_int(express_product_id), available=True)

    # Each checkout page carries a one-time token, so a double click or a resend can't order twice.
    token = re.sub(r'[^0-9a-f-]', '', request.POST.get('checkout_token', ''))[:36]
    token_key = f'checkout:{token}'
    if request.method == 'POST' and token:
        order_id = cache.get(token_key)
        if isinstance(order_id, int):
            return redirect('orders:order_created', order_id)

    if not express_product:
        cart.get_total_price()  # drops products that are no longer sold
        if len(cart) == 0:
            if request.method == 'POST':
                messages.error(request, _('Your cart is empty.'))
            return redirect('cart:cart_detail')

    if request.method == 'POST':
        form = OrderCreateForm(request.POST, request.FILES)
        if form.is_valid():
            if token and not cache.add(token_key, 'busy', timeout=60):
                for _attempt in range(40):  # the first click is still being processed
                    order_id = cache.get(token_key)
                    if order_id != 'busy':
                        break
                    time.sleep(0.25)
                if isinstance(order_id, int):
                    return redirect('orders:order_created', order_id)
                messages.error(request, _('Your order could not be confirmed. Please try again.'))
                return redirect('cart:cart_detail')
            try:
                order = _place_order(request, form, cart, express_product)
            except (InsufficientStockError, CouponUnavailableError) as error:
                cache.delete(token_key)
                if not express_product:
                    messages.error(request, str(error))
                    return redirect('cart:cart_detail')
                form.add_error(None, str(error))
            except Exception:
                cache.delete(token_key)
                raise
            else:
                _remember_order_in_session(request, order.id)
                request.session.save()  # before a second click is let through
                if token:
                    cache.set(token_key, order.id, timeout=86400)
                return redirect('orders:order_created', order.id)
    else:
        initial = {'payment_method': 'cod'}
        if request.user.is_authenticated:
            initial['first_name'] = request.user.get_full_name() or request.user.username
            initial['email'] = request.user.email
        form = OrderCreateForm(initial=initial)

    if express_product:
        price = express_product.current_price
        shipping_cost = shipping_cost_for(price)
        context = {
            'cart': [{'product': express_product, 'price': price, 'quantity': 1, 'total_price': price}],
            'total_before_discount': price,
            'total_after_discount': price,
            'shipping_cost': shipping_cost,
            'grand_total': price + shipping_cost,
            'express_product': express_product,
        }
    else:
        context = _build_cart_context(request, cart)

    return render(request, 'orders/order/create.html', {
        **context,
        'order_form': form,
        'checkout_token': uuid.uuid4(),
        'governorates': EGYPT_GOVERNORATES[1:],  # skip empty placeholder
        'instapay_number': STORE_INSTAPAY_NUMBER,
    })


def order_created(request, order_id):
    """Confirmation page, only for orders placed or unlocked in this browser."""
    if order_id not in request.session.get('recent_order_ids', []):
        return redirect('orders:order_track', order_id)
    order = get_object_or_404(Order.objects.prefetch_related('items__product'), id=order_id)
    return render(request, 'orders/order/created.html', {
        'order': order,
        'whatsapp_url': _build_whatsapp_order_url(order),
        'instapay_number': STORE_INSTAPAY_NUMBER,
    })


TRACK_WINDOW = 15 * 60


def order_track(request, order_id=None):
    """
    Order status. Guests enter the order number and the full phone number used on the order.
    A wrong phone and a missing order get the same answer, so order numbers can't be probed.
    """
    posted_phone = request.POST.get('phone', '')
    if order_id is None:
        order_id = parse_int(request.POST.get('order_id'))
    order = Order.objects.prefetch_related('items__product').filter(id=order_id).first() if order_id else None

    allowed = order and (
        request.user.is_staff
        or (request.user.is_authenticated and order.user_id == request.user.id)
        or order.id in request.session.get('recent_order_ids', [])
    )
    if not allowed:
        error, status = None, 200
        if request.method == 'POST':
            ip = client_ip(request)
            keys = [(f'track:{order_id}:{ip}', 5), (f'track-ip:{ip}', 30)]
            phone = OrderCreateForm.normalize_phone(posted_phone)
            if any(hits(key) >= limit for key, limit in keys):
                error, status = _('Too many attempts. Please wait 15 minutes and try again.'), 429
            elif order and phone and phone == OrderCreateForm.normalize_phone(order.phone):
                _remember_order_in_session(request, order.id)
                return redirect('orders:order_track', order.id)
            else:
                for key, _limit in keys:
                    add_hit(key, TRACK_WINDOW)
                error = _('We could not find an order with this number and phone.')
        return render(request, 'orders/order/track.html', {
            'order_locked': True, 'order_id': order_id, 'track_error': error,
        }, status=status)

    return render(request, 'orders/order/track.html', {
        'order': order,
        'order_id': order.id,
        'step': {'processing': 2, 'shipped': 3, 'delivered': 4}.get(order.status, 1),
        'whatsapp_url': _build_whatsapp_order_url(order),
    })


def payment_receipt(request, order_id):
    """Private receipt image. Only reachable through the admin (see OrderAdmin.get_urls)."""
    order = get_object_or_404(Order, id=order_id)
    try:
        return FileResponse(order.payment_proof.open('rb'), headers={'Cache-Control': 'private, no-store'})
    except (ValueError, FileNotFoundError):
        raise Http404
