"""쿠폰 할인 계산 (테스트 생성 연습용 가상 코드)."""


def apply_coupon(price: int, percent: int, max_discount: int) -> int:
    """정가에서 percent% 를 할인한 금액을 돌려준다. 할인액은 max_discount 를 넘지 않고, 원 단위 미만은 버린다."""
    if price < 0 or not 0 <= percent <= 100 or max_discount < 0:
        raise ValueError("invalid arguments")
    discount = min(price * percent // 100, max_discount)
    return price - discount
