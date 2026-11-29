"""Failure timeout shared by SDK tests."""

import math
import os


def seconds() -> float:
    """Return 30 seconds times MHS_TEST_TIME_SCALE.

    The scale defaults to 1. A missing, empty, non-numeric, non-finite,
    or non-positive value also uses 1; a scale above 120 counts as 120.
    """
    raw = os.environ.get("MHS_TEST_TIME_SCALE", "")
    try:
        scale = float(raw) if raw.strip() else 1.0
    except ValueError:
        scale = 1.0
    if not math.isfinite(scale) or scale <= 0.0:
        scale = 1.0
    # A wait longer than an hour is not a failure timeout any more, and a huge
    # product overflows the timeout a threading wait accepts.
    return 30.0 * min(scale, 120.0)
