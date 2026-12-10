MAX_DISCOUNT = 40


def final_discount(coupon):
    """Total discount percent at checkout, capped at the maximum."""
    total = coupon
    return min(total, MAX_DISCOUNT)


def is_eligible(age):
    """Eligible if age is 18 or above."""
    if age >= 18:
        return True
    return False
