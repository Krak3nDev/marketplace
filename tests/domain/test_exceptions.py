"""The legacy domain exceptions carry the caller's message and their catch-all code to the problem response.

Mutation testing showed their default messages were dead code (every caller passes one), so the defaults were
removed instead of being labelled "equivalent"; what is left is checked here.
"""

from marketplace.common.error_codes import ErrorCode
from marketplace.domain.exceptions import DomainError, EntityNotFound


def test_a_domain_error_keeps_the_message_it_was_raised_with() -> None:
    error = DomainError("Only 2 of Kettle left in stock.")
    assert (error.code, error.message, str(error)) == (
        ErrorCode.DOMAIN_RULE_VIOLATED,
        "Only 2 of Kettle left in stock.",
        "Only 2 of Kettle left in stock.",
    )


def test_entity_not_found_names_the_field_and_the_id() -> None:
    error = EntityNotFound("product_id", 5)
    assert (error.code, error.message) == (ErrorCode.DOMAIN_ENTITY_NOT_FOUND, "product_id with ID 5 not found")
