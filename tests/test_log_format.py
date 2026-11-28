"""The shipped logging.json tags every physical line, also of a multi-line record (a traceback uvicorn logs)."""

import contextvars
import logging

from asgi_correlation_id import correlation_id

from tests.log_capture import formatted_lines, shipped_log_output


def test_every_physical_line_of_a_record_carries_the_business_process_id() -> None:
    with shipped_log_output() as output:
        token = correlation_id.set("multi-line-check")
        try:
            logger = logging.getLogger("uvicorn.error")
            logger.info("first line\nsecond line")
            try:
                raise RuntimeError("start-up failed")
            except RuntimeError:
                logger.exception("Traceback follows")  # what uvicorn does when the lifespan fails
        finally:
            correlation_id.reset(token)
    lines = formatted_lines(output)
    assert len(lines) >= 5, lines  # two lines, then the message and at least a traceback header and frame
    assert all("[bp=multi-line-check]" in line for line in lines), lines
    assert any(line.endswith("| RuntimeError: start-up failed") for line in lines), lines


def test_a_line_outside_any_request_says_so() -> None:
    with shipped_log_output() as output:
        # a fresh context, as uvicorn's own server code has: no business process set in it
        contextvars.Context().run(logging.getLogger("uvicorn.error").info, "Started server process")
    assert formatted_lines(output)[0].count("[bp=-]") == 1
