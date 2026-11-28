"""Boundaries of every value object: the smallest and largest accepted value, one step past each, the error code.

Written after mutation testing: mutants that turned `<=` into `<` at the upper bound (or 1 into 2 at the lower)
survived because no test sat exactly on a boundary.
"""

from collections.abc import Callable
from decimal import Decimal

import pytest

from marketplace.application.order.daily_revenue import MAX_REPORT_DAYS, ReportDays
from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import InvalidValue
from marketplace.domain.entities.category.value_objects import CATEGORY_NAME_MAX_LENGTH, CategoryName
from marketplace.domain.entities.product.value_objects import (
    DESCRIPTION_MAX_LENGTH,
    PRODUCT_NAME_MAX_LENGTH,
    ProductDescription,
    ProductName,
    StockQuantity,
)
from marketplace.domain.entities.seller.value_objects import (
    SHOP_TEXT_MAX_LENGTH,
    STORE_NAME_MAX_LENGTH,
    ShopText,
    StoreName,
)
from marketplace.domain.entities.user.value_objects import (
    PASSWORD_MAX_LENGTH,
    PASSWORD_MIN_LENGTH,
    Password,
    PasswordHash,
)
from marketplace.domain.value_objects import (
    EMAIL_MAX_LENGTH,
    MONEY_MAX,
    NAME_MAX_LENGTH,
    QUANTITY_MAX,
    DiscountPercent,
    Email,
    Money,
    PersonName,
    Phone,
    Quantity,
)

type Make = Callable[[], object]


def _email(length: int) -> str:
    domain = "@example.com"
    return "a" * (length - len(domain)) + domain


BOUNDARIES: list[tuple[str, Make, Make, ErrorCode]] = [
    # (name, the extreme accepted value, one step beyond it, error code)
    (
        "email max",
        lambda: Email(_email(EMAIL_MAX_LENGTH)),
        lambda: Email(_email(EMAIL_MAX_LENGTH + 1)),
        ErrorCode.DOMAIN_EMAIL_INVALID,
    ),
    ("person name min", lambda: PersonName("A"), lambda: PersonName(" "), ErrorCode.DOMAIN_NAME_INVALID),
    (
        "person name max",
        lambda: PersonName("A" * NAME_MAX_LENGTH),
        lambda: PersonName("A" * (NAME_MAX_LENGTH + 1)),
        ErrorCode.DOMAIN_NAME_INVALID,
    ),
    (
        "password min",
        lambda: Password("p" * PASSWORD_MIN_LENGTH),
        lambda: Password("p" * (PASSWORD_MIN_LENGTH - 1)),
        ErrorCode.DOMAIN_PASSWORD_INVALID,
    ),
    (
        "password max",
        lambda: Password("p" * PASSWORD_MAX_LENGTH),
        lambda: Password("p" * (PASSWORD_MAX_LENGTH + 1)),
        ErrorCode.DOMAIN_PASSWORD_INVALID,
    ),
    ("password hash", lambda: PasswordHash("h"), lambda: PasswordHash(""), ErrorCode.DOMAIN_PASSWORD_INVALID),
    ("phone min", lambda: Phone("12345678"), lambda: Phone("1234567"), ErrorCode.DOMAIN_PHONE_INVALID),
    ("phone max", lambda: Phone("+" + "1" * 20), lambda: Phone("1" * 21), ErrorCode.DOMAIN_PHONE_INVALID),
    ("money min", lambda: Money(Decimal("0.00")), lambda: Money(Decimal("-0.01")), ErrorCode.DOMAIN_MONEY_INVALID),
    ("money max", lambda: Money(MONEY_MAX), lambda: Money(MONEY_MAX + Decimal("0.01")), ErrorCode.DOMAIN_MONEY_INVALID),
    ("money cents", lambda: Money(Decimal("0.01")), lambda: Money(Decimal("0.001")), ErrorCode.DOMAIN_MONEY_INVALID),
    ("quantity min", lambda: Quantity(1), lambda: Quantity(0), ErrorCode.DOMAIN_QUANTITY_INVALID),
    (
        "quantity max",
        lambda: Quantity(QUANTITY_MAX),
        lambda: Quantity(QUANTITY_MAX + 1),
        ErrorCode.DOMAIN_QUANTITY_INVALID,
    ),
    ("discount min", lambda: DiscountPercent(0), lambda: DiscountPercent(-1), ErrorCode.DOMAIN_DISCOUNT_INVALID),
    ("discount max", lambda: DiscountPercent(100), lambda: DiscountPercent(101), ErrorCode.DOMAIN_DISCOUNT_INVALID),
    ("stock min", lambda: StockQuantity(0), lambda: StockQuantity(-1), ErrorCode.DOMAIN_STOCK_INVALID),
    (
        "stock max",
        lambda: StockQuantity(QUANTITY_MAX),
        lambda: StockQuantity(QUANTITY_MAX + 1),
        ErrorCode.DOMAIN_STOCK_INVALID,
    ),
    ("product name min", lambda: ProductName("P"), lambda: ProductName("  "), ErrorCode.DOMAIN_PRODUCT_NAME_INVALID),
    (
        "product name max",
        lambda: ProductName("P" * PRODUCT_NAME_MAX_LENGTH),
        lambda: ProductName("P" * (PRODUCT_NAME_MAX_LENGTH + 1)),
        ErrorCode.DOMAIN_PRODUCT_NAME_INVALID,
    ),
    (
        "description min",
        lambda: ProductDescription("d"),
        lambda: ProductDescription(" "),
        ErrorCode.DOMAIN_DESCRIPTION_INVALID,
    ),
    (
        "description max",
        lambda: ProductDescription("d" * DESCRIPTION_MAX_LENGTH),
        lambda: ProductDescription("d" * (DESCRIPTION_MAX_LENGTH + 1)),
        ErrorCode.DOMAIN_DESCRIPTION_INVALID,
    ),
    ("category name min", lambda: CategoryName("C"), lambda: CategoryName(""), ErrorCode.DOMAIN_CATEGORY_NAME_INVALID),
    (
        "category name max",
        lambda: CategoryName("C" * CATEGORY_NAME_MAX_LENGTH),
        lambda: CategoryName("C" * (CATEGORY_NAME_MAX_LENGTH + 1)),
        ErrorCode.DOMAIN_CATEGORY_NAME_INVALID,
    ),
    ("store name min", lambda: StoreName("S"), lambda: StoreName(" "), ErrorCode.DOMAIN_STORE_NAME_INVALID),
    (
        "store name max",
        lambda: StoreName("S" * STORE_NAME_MAX_LENGTH),
        lambda: StoreName("S" * (STORE_NAME_MAX_LENGTH + 1)),
        ErrorCode.DOMAIN_STORE_NAME_INVALID,
    ),
    ("shop text min", lambda: ShopText("t"), lambda: ShopText(""), ErrorCode.DOMAIN_SHOP_TEXT_INVALID),
    (
        "shop text max",
        lambda: ShopText("t" * SHOP_TEXT_MAX_LENGTH),
        lambda: ShopText("t" * (SHOP_TEXT_MAX_LENGTH + 1)),
        ErrorCode.DOMAIN_SHOP_TEXT_INVALID,
    ),
    ("report days min", lambda: ReportDays(1), lambda: ReportDays(0), ErrorCode.APP_REPORT_DAYS_INVALID),
    (
        "report days max",
        lambda: ReportDays(MAX_REPORT_DAYS),
        lambda: ReportDays(MAX_REPORT_DAYS + 1),
        ErrorCode.APP_REPORT_DAYS_INVALID,
    ),
]


@pytest.mark.parametrize(("accepted", "beyond", "code"), [b[1:] for b in BOUNDARIES], ids=[b[0] for b in BOUNDARIES])
def test_boundary(accepted: Make, beyond: Make, code: ErrorCode) -> None:
    accepted()
    with pytest.raises(InvalidValue) as error:
        beyond()
    assert error.value.code == code
    assert error.value.message, "a rejected value explains itself"


@pytest.mark.parametrize(
    ("make", "stored"),
    [
        (lambda: Email("  Name@EXAMPLE.Com  "), "Name@example.com"),
        (lambda: PersonName("  Ann  "), "Ann"),
        (lambda: Phone(" +380501112233 "), "+380501112233"),
        (lambda: ProductName("  Widget "), "Widget"),
        (lambda: ProductDescription("  long text "), "long text"),
        (lambda: CategoryName(" Books "), "Books"),
        (lambda: StoreName(" Shop "), "Shop"),
        (lambda: ShopText(" call us "), "call us"),
    ],
)
def test_text_values_are_stored_trimmed(make: Callable[[], object], stored: str) -> None:
    assert getattr(make(), "value") == stored


def test_money_and_quantity_print_as_plain_values() -> None:
    assert str(Money(Decimal("9.9"))) == "9.90"
    assert str(Quantity(3)) == "3"
    assert str(DiscountPercent(15)) == "15%"


def test_secrets_never_show_in_repr() -> None:
    assert "hunter22" not in repr(Password("hunter22")) and "***" in repr(Password("hunter22"))
    assert "$2b$secret" not in repr(PasswordHash("$2b$secret")) and "***" in repr(PasswordHash("$2b$secret"))
