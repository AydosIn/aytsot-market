from django import template
from django.utils import timezone

from market.services import som as _som

register = template.Library()


@register.filter
def som(n):
    return _som(n or 0)


@register.filter
def stars(r):
    if not r:
        return ""
    return f"★ {r:.1f}"


@register.filter
def is_new(p):
    return (timezone.now() - p.created_at).total_seconds() < 3 * 3600


@register.filter
def pct(value, total):
    return int(100 * (value or 0) / total) if total else 0


@register.filter
def mul(value, n):
    return (value or 0) * (n or 0)


@register.filter
def monthly_of(total):
    import math
    return math.ceil((total or 0) / 12 / 100) * 100
