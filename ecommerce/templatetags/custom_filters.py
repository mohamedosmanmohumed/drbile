from django import template

register = template.Library()

@register.filter
def subtract(value, arg):
    """Subtract the arg from the value"""
    try:
        return float(value) - float(arg)
    except (ValueError, TypeError):
        return 0

@register.filter
def discount_percentage(original_price, current_price):
    """Calculate discount percentage"""
    try:
        original = float(original_price)
        current = float(current_price)
        if original > 0:
            return int(((original - current) / original) * 100)
        return 0
    except (ValueError, TypeError):
        return 0

@register.filter
def add_commas(value):
    """Add comma separators to numbers"""
    try:
        # Convert to float first to handle decimal values
        num = float(value)
        # Format with commas, removing trailing .00 for whole numbers
        if num.is_integer():
            return f"{int(num):,}"
        else:
            return f"{num:,.2f}"
    except (ValueError, TypeError):
        return value
