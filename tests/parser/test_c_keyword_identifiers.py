import unittest

from syncode.parsers import create_base_parser
from syncode.parsers.c_parser import CParser
from syncode.parsers.grammars import Grammar


def accepts(code):
    """True if the C parser accepts `code` as a valid prefix of a C program."""
    base_parser = create_base_parser(Grammar("c"), cache_filename=None)
    parser = CParser(base_parser)
    try:
        parser.get_acceptable_next_terminals(code)
    except Exception:
        return False
    return True


class TestCKeywordIdentifiers(unittest.TestCase):
    """Identifiers that merely start with a C keyword must stay identifiers.

    Keyword terminals used to have priority over IDENTIFIER with no word
    boundary, so names like `done` (starts with `do`) or `format` (starts with
    `for`) were split into a keyword plus a leftover identifier and rejected.
    """

    KEYWORD_PREFIXED_NAMES = [
        "done", "dot", "double_val", "doubled", "format", "forward",
        "interval", "integer", "ifx", "iffy", "elsewhere", "whiley",
        "returns", "constant", "signedness", "shorty", "autos", "enumx",
        "structure", "unions", "sizeof_x", "staticx", "switchx", "caseload",
        "breaker", "continued", "gotox", "externx", "registerx", "inlinex",
        "volatilex", "voidx", "charx", "floatx", "longx", "intx",
    ]

    def test_keyword_prefixed_names_are_valid_identifiers(self):
        for name in self.KEYWORD_PREFIXED_NAMES:
            with self.subTest(name=name):
                code = f"int f(void) {{\n  int {name} = 1;\n  return {name};\n}}\n"
                self.assertTrue(accepts(code))

    def test_partial_keywords_are_accepted_mid_generation(self):
        # A model typing `double` or `unsigned` passes through these prefixes.
        prefixes = [
            "typedef dou",
            "typedef doub",
            "typedef unsi",
            "double g(dou",
            "double g(in",
            "int main(void) {\n  dou",
            "int main(void) {\n  retu",
            "int main(void) {\n  whi",
        ]
        for prefix in prefixes:
            with self.subTest(prefix=prefix):
                self.assertTrue(accepts(prefix))

    def test_real_keywords_are_still_keywords(self):
        # Fixing the prefix case must not let keywords be used as names.
        for keyword in ["int", "return", "while", "double", "struct"]:
            with self.subTest(keyword=keyword):
                code = f"int f(void) {{\n  int {keyword} = 1;\n}}\n"
                self.assertFalse(accepts(code))

    def test_ordinary_keyword_use_still_parses(self):
        code = (
            "int f(int n) {\n"
            "  int sum = 0;\n"
            "  for (int i = 0; i < n; i++) { sum += i; }\n"
            "  while (sum > 100) { sum -= 100; }\n"
            "  return sum;\n"
            "}\n"
        )
        self.assertTrue(accepts(code))


if __name__ == "__main__":
    unittest.main()
