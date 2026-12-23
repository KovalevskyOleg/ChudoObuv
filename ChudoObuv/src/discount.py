from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP


def get_previous_month_bounds(reference_date=None):
    """Возвращает первую и последнюю дату предыдущего календарного месяца."""
    if reference_date is None:
        reference_date = date.today()
    first_of_current_month = reference_date.replace(day=1)
    last_of_previous_month = first_of_current_month - timedelta(days=1)
    first_of_previous_month = last_of_previous_month.replace(day=1)
    return first_of_previous_month, last_of_previous_month


def calculate_discounted_price(base_price, has_orders_prev_month):
    """Начисляет скидку 25%, если за прошлый календарный месяц не было заказов."""
    price_decimal = Decimal(str(base_price))
    if has_orders_prev_month:
        discount_percent = 0
        final_price = price_decimal
    else:
        discount_percent = 25
        final_price = (price_decimal * Decimal("0.75")).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )
    return final_price, discount_percent