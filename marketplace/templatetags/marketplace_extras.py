from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


def _to_int(value):
    if value in (None, ''):
        return 0
    try:
        return int(Decimal(str(value)))
    except (InvalidOperation, ValueError, TypeError):
        return 0


@register.filter(name='indian_commas')
def indian_commas(value):
    """Format an integer with Indian comma grouping: 1,85,00,000."""
    n = _to_int(value)
    sign = '-' if n < 0 else ''
    s = str(abs(n))
    if len(s) <= 3:
        return f'{sign}{s}'
    last3 = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    return f'{sign}{",".join(reversed(groups))},{last3}'


@register.filter(name='indian_rupees')
def indian_rupees(value):
    """Prefix Indian-comma number with the rupee sign."""
    return f'₹{indian_commas(value)}'


@register.filter(name='rupees_crore')
def rupees_crore(value):
    """Render a rupee value as crores / lakh for headline display."""
    n = _to_int(value)
    if n >= 10_000_000:
        return f'₹{n / 10_000_000:.2f} Cr'
    if n >= 100_000:
        return f'₹{n / 100_000:.2f} L'
    return f'₹{indian_commas(n)}'
