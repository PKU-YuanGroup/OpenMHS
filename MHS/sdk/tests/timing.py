"""Failure timeout shared by SDK tests."""

import math
import os


def seconds() -> float:
    """Return 30 seconds times MHS_TEST_TIME_SCALE.

    The scale defaults to 1. A missing, empty, non-numeric, non-finite,
    or non-positive value also uses 1.
    """
    raw = os.environ.get("MHS_TEST_TIME_SCALE", "")
    try:
        scale = float(raw) if raw.strip() else 1.0
    except ValueError:
        scale = 1.0
    if not math.isfinite(scale) or scale <= 0.0:
        scale = 1.0
    return 30.0 * scale
