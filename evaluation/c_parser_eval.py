"""Parser-level evaluation of SynCode's C grammar against gcc.

Runs three experiments and prints the numbers used in the report:

  1. Prefix replay: every character-level prefix of each stub file must be
     accepted by the parser (a rejected prefix would block the model).
  2. gcc comparison: hand-written C snippets, with `gcc -fsyntax-only` as the
     reference for valid / invalid.
  3. Keyword-prefixed identifiers: names such as `done` or `format` must parse.

Usage (from the repository root):
    python evaluation/c_parser_eval.py                  # all three
    python evaluation/c_parser_eval.py --only replay    # one of: replay gcc keywords
    PYTHONPATH=/path/to/other/checkout python evaluation/c_parser_eval.py   # other tree
"""
import argparse
import glob
import logging
import os
import subprocess
import tempfile
import warnings

warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)

from syncode.parsers import create_parser
from syncode.parsers.grammars import Grammar


def parser_accepts(code):
    """True if the C parser accepts `code` as a valid prefix of a C program."""
    parser = create_parser(Grammar("c"))
    try:
        parser.get_acceptable_next_terminals(code)
        return True
    except Exception:
        return False


def gcc_accepts(code):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "t.c")
        with open(path, "w") as f:
            f.write(code)
        result = subprocess.run(
            ["gcc", "-fsyntax-only", "-w", "-std=c11", path],
            capture_output=True, text=True,
        )
    return result.returncode == 0


# ---------------------------------------------------------------- 1. replay
def prefix_replay(stub_glob):
    files = sorted(glob.glob(stub_glob, recursive=True))
    parser = create_parser(Grammar("c"))
    ok_files, total, rejected, failures = 0, 0, 0, []
    for path in files:
        with open(path) as f:
            src = f.read()
        first_bad = None
        for i in range(1, len(src) + 1):
            total += 1
            try:
                parser.get_acceptable_next_terminals(src[:i])
            except Exception:
                rejected += 1
                if first_bad is None:
                    first_bad = repr(src[max(0, i - 14):i])
        if first_bad is None:
            ok_files += 1
        else:
            failures.append((os.path.basename(path), first_bad))
    print(f"[replay] files fully accepted: {ok_files}/{len(files)}; "
          f"prefixes rejected: {rejected}/{total} ({100 * rejected / max(total, 1):.1f}%)")
    for name, snippet in failures:
        print(f"         first rejected prefix in {name}: {snippet}")


# ------------------------------------------------------------------- 2. gcc
W = "int f(int x, int y) {\n%s\n}\n"
CASES = [
    ("typedef a; a * x * y;", "typedef int a;\n" + W % "  a * x * y;"),
    ("a is a parameter: a * x * y;", "int f(int a, int x, int y) {\n  a * x * y;\n}\n"),
    ("typedef a; a * x; (redeclares parameter x)", "typedef int a;\n" + W % "  a * x;"),
    ("typedef name reused as variable", "typedef int a;\nint f(void) {\n  int a = 1;\n  return a * 2;\n}\n"),
    ("typedef used before declaration", "T x;\ntypedef int T;\n"),
    ("local typedef used out of scope", "int f(void) {\n  { typedef int T; T v; }\n  T w;\n  return 0;\n}\n"),
    ("struct, pointer, member access", "struct S { int a; struct S *next; };\nint f(struct S *p) { return p->next->a; }\n"),
    ("function pointer declarator", "int (*fp)(int, int);\nint g(int a, int b) { return fp(a, b); }\n"),
    ("enum, switch, ternary", "enum E { A, B = 3 };\nint f(enum E e) { switch (e) { case A: return 1; default: return e ? 2 : 3; } }\n"),
    ("unsigned long long, const, static inline", "static inline unsigned long long f(const char *s) { return 0ULL; }\n"),
    ("for, while, do, goto", "int f(int n) { int s = 0; for (int i = 0; i < n; i++) s += i; while (n--) s++; do { s--; } while (s > 5); goto end; end: return s; }\n"),
    ("designated init, compound literal", "struct P { int x, y; };\nint f(void) { struct P p = {.x = 1, .y = 2}; struct P *q = &(struct P){3, 4}; return p.x + q->y; }\n"),
    ("array, sizeof, cast", "int f(void) { int a[4] = {1,2,3,4}; return (int)(sizeof(a) / sizeof(a[0])); }\n"),
    ("typedef struct, typedef of typedef", "typedef unsigned char Byte;\ntypedef Byte Octet;\ntypedef struct { Octet d[8]; } Buf;\nOctet f(const Buf *b) { return b->d[0]; }\n"),
    ("_Bool and string literal concatenation", "int f(void) { _Bool b = 1; const char *s = \"a\" \"b\"; return b; }\n"),
    ("missing semicolon", "int f(void) { int x = 1 return x; }\n"),
    ("unbalanced brace (valid prefix)", "int f(void) { return 0;\n"),
    ("union and bitfield", "union U { int i; float f; };\nstruct B { unsigned a : 3; unsigned b : 5; };\n"),
    ("variadic declaration", "int printf2(const char *fmt, ...);\n"),
    ("K&R-style definition", "int f(a, b) int a; int b; { return a + b; }\n"),
    ("_Static_assert and _Alignof", "_Static_assert(sizeof(int) == 4, \"x\");\nint f(void) { return _Alignof(int); }\n"),
    ("GNU statement expression", "int f(void) { int x = ({ int y = 1; y; }); return x; }\n"),
]


def gcc_comparison():
    valid_total = invalid_total = valid_accepted = invalid_rejected = 0
    for name, code in CASES:
        ref, got = gcc_accepts(code), parser_accepts(code)
        if ref:
            valid_total += 1
            valid_accepted += got
        else:
            invalid_total += 1
            invalid_rejected += (not got)
        note = "match" if ref == got else ("parser rejects valid" if ref else "parser accepts gcc-invalid")
        print(f"[gcc] {name[:46]:46} gcc={'valid' if ref else 'invalid':7} parser={'accept' if got else 'reject':6} {note}")
    agree = valid_accepted + invalid_rejected
    print(f"[gcc] valid accepted: {valid_accepted}/{valid_total}; "
          f"invalid rejected: {invalid_rejected}/{invalid_total}; agree: {agree}/{len(CASES)}")


# -------------------------------------------------------------- 3. keywords
KEYWORD_PREFIXED = [
    "done", "dot", "double_val", "doubled", "format", "forward", "interval", "integer",
    "ifx", "iffy", "elsewhere", "whiley", "returns", "constant", "signedness", "shorty",
    "autos", "enumx", "structure", "unions", "sizeof_x", "staticx", "switchx", "caseload",
    "breaker", "continued", "gotox", "externx", "registerx", "inlinex", "volatilex",
    "voidx", "charx", "floatx", "longx", "intx",
]
CONTROL_NAMES = ["count", "sum", "result", "value", "x1"]  # no keyword prefix


def keyword_names():
    bad = []
    for name in KEYWORD_PREFIXED + CONTROL_NAMES:
        code = f"int f(void) {{\n  int {name} = 1;\n  return {name};\n}}\n"
        if parser_accepts(code) != gcc_accepts(code):
            bad.append(name)
    total = len(KEYWORD_PREFIXED) + len(CONTROL_NAMES)
    print(f"[keywords] names tested: {total} ({len(KEYWORD_PREFIXED)} keyword-prefixed, "
          f"{len(CONTROL_NAMES)} ordinary); wrongly handled: {len(bad)}")
    if bad:
        print("           " + ", ".join(bad))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["replay", "gcc", "keywords"])
    ap.add_argument("--stubs", default="c_stubs/**/*.c", help="glob for the replay files")
    args = ap.parse_args()
    if args.only in (None, "replay"):
        prefix_replay(args.stubs)
    if args.only in (None, "gcc"):
        gcc_comparison()
    if args.only in (None, "keywords"):
        keyword_names()
