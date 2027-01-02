from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from django.db import connection
from django.urls import reverse
from django.utils.translation import gettext, gettext as _, gettext_noop, override
from .models import EmailLog
import logging
import uuid
import threading

logger = logging.getLogger(__name__)

STATUS_MESSAGES = {
    'processing': gettext_noop('We are preparing your order #%(id)s'),
    'shipped': gettext_noop('Your order #%(id)s is on its way'),
    'delivered': gettext_noop('Your order #%(id)s was delivered'),
    'cancelled': gettext_noop('Your order #%(id)s was cancelled'),
}

def _deliver(email, to_email, subject):
    """Send in a background thread and record the result, including failures, in EmailLog."""
    try:
        email.send()
        status = getattr(email, 'anymail_status', None)
        message_id, result = (status and status.message_id) or str(uuid.uuid4()), 'sent'
    except Exception:
        logger.exception('Email "%s" could not be sent', subject)
        message_id, result = f'failed-{uuid.uuid4()}', 'failed'
    try:
        EmailLog.objects.create(recipient=to_email, subject=subject, message_id=message_id, status=result)
    except Exception:
        logger.exception('Email "%s" was %s but could not be logged', subject, result)
    finally:
        connection.close()  # this thread's own database connection


def _send(subject, text, to_email, html=None):
    to_email = (to_email or '').strip()
    if not to_email:
        return
    email = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to_email])
    if html:
        email.attach_alternative(html, 'text/html')
    threading.Thread(target=_deliver, args=(email, to_email, subject), daemon=True).start()


def _link(view_name, *args):
    """Full link for an email, or '' when the site address isn't configured (local development)."""
    return f'{settings.SITE_URL}{reverse(view_name, args=args)}' if settings.SITE_URL else ''


class NotificationService:
    """
    Handles all outbound email notifications asynchronously.
    """

    @staticmethod
    def send_order_confirmation(order):
        """In the language the customer is shopping in."""
        track_url = _link('orders:order_track', order.id)
        returns_url = _link('shop:returns')
        html = render_to_string('emails/order_confirmation.html', {'order': order, 'track_url': track_url, 'returns_url': returns_url})
        subject = _('Your Lap Link order #%(id)s') % {'id': order.id}
        lines = [
            _('Hi %(name)s,') % {'name': order.first_name},
            _('Thank you for your order. We will let you know when it ships.'),
            f"{_('Total')}: {order.get_total_cost():.2f} {_('EGP')}",
            track_url,
            returns_url and f"{_('Warranty & Returns')}: {returns_url}",
        ]
        _send(subject, '\n\n'.join(filter(None, lines)), order.email, html)

    @staticmethod
    def send_welcome_email(user):
        html = render_to_string('emails/welcome.html', {'user': user, 'shop_url': _link('shop:home')})
        text = f"{_('Welcome, %(name)s!') % {'name': user.first_name or user.username}}\n\n{_('Your Lap Link account is ready.')}"
        _send(_('Welcome to Lap Link'), text, user.email, html)

    @staticmethod
    def send_order_status(order):
        """
        Staff change the status in the admin, where the customer's language isn't known,
        so these short emails carry both languages. Arabic comes first.
        """
        message = STATUS_MESSAGES.get(order.status)
        if not message:
            return
        subjects, bodies = [], []
        for language in ('ar', 'en'):
            with override(language):
                subjects.append(gettext(message) % {'id': order.id})
                bodies.append('\n'.join(filter(None, [subjects[-1], _link('orders:order_track', order.id)])))
        _send(' | '.join(subjects), '\n\n'.join(bodies) + '\n\nLap Link\nhttps://wa.me/201009019079', order.email)
