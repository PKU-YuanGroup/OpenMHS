"""A schema pattern's ``$`` is the end of the input (ECMA-262), not Python's "end, or before a final line feed"."""
from __future__ import annotations

import unittest

from mhs.schema import validate
from mhs.schema.validator import _ecma_pattern


class PatternAnchorTest(unittest.TestCase):
    def test_a_final_line_feed_does_not_match_an_end_anchor(self) -> None:
        schema = {"type": "string", "pattern": "^[a-z]+$"}
        self.assertEqual(validate("abc", schema), [])
        for value in ("abc\n", "abc\n\n", "\nabc", "ab\nc"):
            self.assertTrue(validate(value, schema), repr(value))

    def test_property_names_and_pattern_properties_use_the_same_anchor(self) -> None:
        schema = {"type": "object", "propertyNames": {"pattern": "^[A-Z]+$"},
                  "patternProperties": {"^[A-Z]+$": {"type": "integer"}}, "additionalProperties": False}
        self.assertEqual(validate({"NAME": 1}, schema), [])
        self.assertTrue(validate({"NAME\n": 1}, schema))
        # Without propertyNames the name with a line feed is an additional property, not a pattern match.
        del schema["propertyNames"]
        self.assertTrue(validate({"NAME\n": 1}, schema))

    def test_only_an_anchor_is_rewritten(self) -> None:
        self.assertEqual(_ecma_pattern(r"^a$"), r"^a\Z")
        self.assertEqual(_ecma_pattern(r"^(?!X$)a$"), r"^(?!X\Z)a\Z")
        self.assertEqual(_ecma_pattern(r"^[$]\$x$"), r"^[$]\$x\Z")       # a class member and an escaped sign stay
        self.assertEqual(_ecma_pattern(r"^[]$]+$"), r"^[]$]+\Z")         # a leading ] does not close the class
        self.assertEqual(_ecma_pattern(r"^[^]$]+$"), r"^[^]$]+\Z")
        self.assertEqual(_ecma_pattern(r"a\\$"), r"a\\\Z")               # an escaped backslash, then an anchor
        self.assertEqual(_ecma_pattern("no anchor"), "no anchor")

    def test_a_literal_dollar_sign_still_matches(self) -> None:
        self.assertEqual(validate("5$", {"type": "string", "pattern": r"^[0-9]+\$$"}), [])
        self.assertEqual(validate("$", {"type": "string", "pattern": r"^[$]$"}), [])
        self.assertTrue(validate("$\n", {"type": "string", "pattern": r"^[$]$"}))


if __name__ == "__main__":
    unittest.main()
