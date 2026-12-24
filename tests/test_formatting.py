from __future__ import annotations

import ast
import io
import tokenize
import unittest

from contractledger.format_policy import physical_line_width
from contractledger.formatting import wrap_contract_expression


def token_signature(expression: str) -> tuple[tuple[int, str], ...]:
    ignored = {
        tokenize.DEDENT,
        tokenize.ENDMARKER,
        tokenize.INDENT,
        tokenize.NEWLINE,
        tokenize.NL,
    }
    return tuple(
        (token.type, token.string)
        for token in tokenize.generate_tokens(io.StringIO(expression).readline)
        if token.type not in ignored
    )


def assert_expression_unchanged(
    test: unittest.TestCase, original: str, candidate_clause: str, prefix: str
) -> None:
    candidate = candidate_clause[len(prefix) :]
    test.assertEqual(
        ast.dump(ast.parse(original, mode="eval"), include_attributes=False),
        ast.dump(ast.parse(candidate, mode="eval"), include_attributes=False),
    )
    candidate_tokens = token_signature(candidate)
    test.assertEqual(candidate_tokens[1:-1], token_signature(original))


class FormattingTests(unittest.TestCase):
    def test_exact_width_is_left_unchanged(self):
        prefix = "    post[value, count]: "
        expression = "value >= minimum"

        result = wrap_contract_expression(
            expression,
            prefix=prefix,
            continuation_prefix="        ",
            closing_prefix="    ",
            line_length=len(prefix) + len(expression),
        )

        self.assertEqual(result, prefix + expression)

    def test_nested_expression_wrap_preserves_tokens_and_identity(self):
        prefix = "    post[result]: "
        expression = "all(item > threshold for item in values) and mapping.get(key, 0) >= minimum"

        result = wrap_contract_expression(
            expression,
            prefix=prefix,
            continuation_prefix="        ",
            closing_prefix="    ",
            line_length=36,
        )

        self.assertIsNotNone(result)
        self.assertNotEqual(result, prefix + expression)
        assert_expression_unchanged(self, expression, result or "", prefix)
        self.assertTrue(
            all(physical_line_width(line) <= 36 for line in (result or "").splitlines())
        )

    def test_comments_and_literal_spelling_survive_wrapping(self):
        prefix = "    post[]: "
        expression = """("line\\n" == value and # retain this comment
 other is not None)"""

        result = wrap_contract_expression(
            expression,
            prefix=prefix,
            continuation_prefix="        ",
            closing_prefix="    ",
            line_length=32,
        )

        self.assertIsNotNone(result)
        assert_expression_unchanged(self, expression, result or "", prefix)
        self.assertIn('"line\\n"', result or "")
        self.assertIn("# retain this comment", result or "")
        self.assertTrue(
            all(physical_line_width(line) <= 32 for line in (result or "").splitlines())
        )

    def test_unicode_width_is_used_for_wrapped_lines(self):
        prefix = "    pre: "
        expression = 'mapping["界é"] == expected and ready'

        result = wrap_contract_expression(
            expression,
            prefix=prefix,
            continuation_prefix="        ",
            closing_prefix="    ",
            line_length=25,
        )

        self.assertIsNotNone(result)
        assert_expression_unchanged(self, expression, result or "", prefix)
        self.assertTrue(
            all(physical_line_width(line) <= 25 for line in (result or "").splitlines())
        )

    def test_fstring_token_spelling_survives_wrapping(self):
        prefix = "    post: "
        expression = (
            'self.label == f"{self.name}:{self.scope}" and ready and '
            "self.count > minimum and self.active"
        )

        result = wrap_contract_expression(
            expression,
            prefix=prefix,
            continuation_prefix="        ",
            closing_prefix="    ",
            line_length=50,
        )

        self.assertIsNotNone(result)
        self.assertIn('f"{self.name}:{self.scope}"', result or "")
        assert_expression_unchanged(self, expression, result or "", prefix)
        self.assertTrue(
            all(physical_line_width(line) <= 50 for line in (result or "").splitlines())
        )

    def test_unbreakable_string_and_name_tokens_are_refused(self):
        for expression in (
            'value == "' + "x" * 40 + '"',
            "a_single_identifier_that_is_far_too_long",
        ):
            with self.subTest(expression=expression):
                result = wrap_contract_expression(
                    expression,
                    prefix="post: ",
                    continuation_prefix="    ",
                    closing_prefix="",
                    line_length=24,
                )
                self.assertIsNone(result)

    def test_unbreakable_comment_is_refused(self):
        expression = "(value == 1 and # " + "comment" * 8 + "\n other == 2)"

        result = wrap_contract_expression(
            expression,
            prefix="post: ",
            continuation_prefix="    ",
            closing_prefix="",
            line_length=24,
        )

        self.assertIsNone(result)

    def test_wrapping_is_idempotent(self):
        prefix = "    post[]: "
        expression = "value > 0 and result <= ceiling and ready"
        first = wrap_contract_expression(
            expression,
            prefix=prefix,
            continuation_prefix="        ",
            closing_prefix="    ",
            line_length=30,
        )
        self.assertIsNotNone(first)

        second = wrap_contract_expression(
            (first or "")[len(prefix) :],
            prefix=prefix,
            continuation_prefix="        ",
            closing_prefix="    ",
            line_length=30,
        )

        self.assertEqual(second, first)

    def test_wrapping_preserves_requested_crlf_style(self):
        prefix = "post: "
        expression = "alpha > 0 and beta < 10 and ready"

        result = wrap_contract_expression(
            expression,
            prefix=prefix,
            continuation_prefix="    ",
            closing_prefix="",
            line_length=18,
            newline="\r\n",
        )

        self.assertIsNotNone(result)
        self.assertIn("\r\n", result or "")
        self.assertNotIn("\n", (result or "").replace("\r\n", ""))
        self.assertEqual(
            ast.dump(ast.parse(expression, mode="eval"), include_attributes=False),
            ast.dump(
                ast.parse((result or "")[len(prefix) :], mode="eval"), include_attributes=False
            ),
        )

    def test_invalid_expression_and_nonpositive_limit_are_handled(self):
        self.assertIsNone(
            wrap_contract_expression(
                "value and",
                prefix="post: ",
                continuation_prefix="    ",
                closing_prefix="",
                line_length=24,
            )
        )
        with self.assertRaisesRegex(ValueError, "positive integer"):
            wrap_contract_expression(
                "value",
                prefix="post: ",
                continuation_prefix="    ",
                closing_prefix="",
                line_length=0,
            )
