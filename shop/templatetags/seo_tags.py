import json

from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def jsonld(blocks):
    """Render dicts as JSON-LD scripts. '<', '>' and '&' are escaped so data can't close the tag."""
    escapes = {ord('<'): '\\u003C', ord('>'): '\\u003E', ord('&'): '\\u0026'}
    return mark_safe('\n'.join(
        '<script type="application/ld+json">{}</script>'.format(
            json.dumps(block, ensure_ascii=False).translate(escapes))
        for block in blocks or []))
