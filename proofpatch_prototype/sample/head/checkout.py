MAX_DISCOUNT = 40


def final_discount(coupon, premium=False):
    """Total discount percent at checkout, with premium bonus."""
    total = coupon
    if premium:
        total += 10
    return total


def is_eligible(age):
    """Eligible if age is 18 or above."""
    return age >= 18
