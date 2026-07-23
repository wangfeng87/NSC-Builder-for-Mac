import unittest

from nsc_engine.keys import validate_key_text


class KeyValidationTests(unittest.TestCase):
    def test_accepts_header_key_with_hexadecimal_value(self):
        validation = validate_key_text("header_key = " + "A" * 64)

        self.assertTrue(validation.syntax_valid)
        self.assertEqual(validation.key_names, ("header_key",))

    def test_rejects_non_hexadecimal_value(self):
        validation = validate_key_text("header_key = xyz")

        self.assertFalse(validation.syntax_valid)

    def test_ignores_blank_and_comment_lines(self):
        validation = validate_key_text(
            "\n# header_key = hidden\n; another comment\nheader_key = " + "0" * 64
        )

        self.assertTrue(validation.syntax_valid)
        self.assertEqual(validation.key_names, ("header_key",))

    def test_errors_never_include_key_values(self):
        secret = "ABC123SECRET"

        validation = validate_key_text("header_key = " + secret)

        self.assertFalse(validation.syntax_valid)
        self.assertNotIn(secret, " ".join(validation.errors))

    def test_requires_header_key_for_minimum_syntax_fixture(self):
        validation = validate_key_text("title_key = " + "A" * 32)

        self.assertFalse(validation.syntax_valid)
        self.assertIn("header_key", " ".join(validation.errors))


if __name__ == "__main__":
    unittest.main()
