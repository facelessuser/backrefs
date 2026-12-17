# -*- coding: utf-8 -*-
"""Test `bre` lib."""
import unittest
from backrefs import bre
from backrefs.util import PatternError
import re
import re._constants as _constants
import sys
import pytest
import random
from backrefs import _bre_parse
import copy

PY313_PLUS = (3, 13) <= sys.version_info
PY316_PLUS = (3, 16) <= sys.version_info


class TestSearchTemplate(unittest.TestCase):
    """Search template tests."""

    def test_multi_disable_flag(self):
        """Test when multiple flags are disabled."""

        self.assertTrue(bre.match(r'(?-ix:Test Test)', 'Test Test', flags=bre.IGNORECASE | bre.VERBOSE))
        self.assertTrue(bre.match(r'(?s-ix:Test Test)', 'Test Test', flags=bre.IGNORECASE | bre.VERBOSE))

    def test_inline_unicode(self):
        """Test inline Unicode/ASCII cases."""

        self.assertTrue(bre.match(r'\p{N}', '\uff19', flags=bre.ASCII) is None)
        self.assertTrue(bre.match(r'(?u:\p{N})', '\uff19', flags=bre.ASCII) is not None)
        self.assertTrue(bre.match(r'\p{N}', '\uff19', flags=bre.UNICODE) is not None)
        self.assertTrue(bre.match(r'(?a:\p{N})', '\uff19', flags=bre.UNICODE) is None)

    def test_custom_binary_properties(self):
        """Test new custom binary properties."""

        self.assertEqual(
            bool(
                bre.fullmatch(
                    r'\p{HorizSpace}+',
                    '\t \xA0\u1680\u180E\u2000\u2001\u2002\u2003\u2004'
                    '\u2005\u2006\u2007\u2008\u2009\u200A\u202F\u205F\u3000'
                )
            ),
            True
        )
        self.assertEqual(bool(bre.fullmatch(r'\p{VertSpace}+', '\n\v\f\r\x85\u2028\u2029')), True)

    @unittest.skipIf(PY316_PLUS, "Python 3.16+ treats a range next to a property as an error")
    def test_posix_unicode_and_range(self):
        """POSIX and Unicode classes should not be part of a range."""

        self.assertTrue(bre.match(r'[[:upper:]-[:digit:]]', '-') is not None)
        self.assertTrue(bre.match(r'[[:upper:]-[:digit:]]', 'Z') is not None)
        self.assertTrue(bre.match(r'[[:upper:]-[:digit:]]', '0') is not None)
        self.assertTrue(bre.match(r'[[:upper:]-[:digit:]]', '5') is not None)

        self.assertTrue(bre.match(r'[[:digit:]-[:upper:]]', 'A') is not None)
        self.assertTrue(bre.match(r'[[:digit:]-[:upper:]]', '9') is not None)
        self.assertTrue(bre.match(r'[[:digit:]-[:upper:]]', '-') is not None)
        self.assertTrue(bre.match(r'[[:digit:]-[:upper:]]', 'D') is not None)

        self.assertTrue(bre.match(r'[0-[:upper:]]', '-') is not None)
        self.assertTrue(bre.match(r'[0-[:upper:]]', '0') is not None)
        self.assertTrue(bre.match(r'[0-[:upper:]]', 'A') is not None)
        self.assertTrue(bre.match(r'[0-[:upper:]]', 'D') is not None)

        self.assertTrue(bre.match(r'[[:digit:]-Z]', 'Z') is not None)
        self.assertTrue(bre.match(r'[[:digit:]-Z]', '9') is not None)
        self.assertTrue(bre.match(r'[[:digit:]-Z]', '-') is not None)
        self.assertTrue(bre.match(r'[[:digit:]-Z]', '5') is not None)

        self.assertTrue(bre.match(r'[\p{digit}-Z]', 'Z') is not None)
        self.assertTrue(bre.match(r'[\p{digit}-Z]', '9') is not None)
        self.assertTrue(bre.match(r'[\p{digit}-Z]', '-') is not None)
        self.assertTrue(bre.match(r'[\p{digit}-Z]', '5') is not None)

        self.assertTrue(bre.match(r'[0-\p{upper}]', '-') is not None)
        self.assertTrue(bre.match(r'[0-\p{upper}]', '0') is not None)
        self.assertTrue(bre.match(r'[0-\p{upper}]', 'A') is not None)
        self.assertTrue(bre.match(r'[0-\p{upper}]', 'D') is not None)

        self.assertTrue(bre.match(r'[\p{HorizSpace}-Z]', 'Z') is not None)
        self.assertTrue(bre.match(r'[\p{HorizSpace}-Z]', '\x20') is not None)
        self.assertTrue(bre.match(r'[\p{HorizSpace}-Z]', '-') is not None)

    @unittest.skipIf(PY316_PLUS, "Python 3.16+ treats a range next to a property as an error")
    def test_posix_followed_by_hyphen(self):
        """A `-` after a POSIX class whose expansion ends in a single character should not form a range."""

        for pattern in (r'[[:blank:]-z]', r'[[:space:]-~]'):
            p = bre.compile(pattern)
            self.assertTrue(p.fullmatch(' ') is not None)
            self.assertTrue(p.fullmatch('-') is not None)
            self.assertTrue(p.fullmatch(pattern[-2]) is not None)
            self.assertTrue(p.fullmatch('a') is None)

        p = bre.compile(r'[[:space:]--]')
        self.assertTrue(p.fullmatch(' ') is not None)
        self.assertTrue(p.fullmatch('-') is not None)

    def test_escaped_hyphen_before_property(self):
        """An escaped `-` before a POSIX or Unicode class is a literal, not a range operator."""

        for pattern in (r'[\-\p{N}]', r'[\-[:digit:]]', r'[\Q-\E\p{N}]'):
            p = bre.compile(pattern)
            self.assertTrue(p.fullmatch('-') is not None)
            self.assertTrue(p.fullmatch('1') is not None)
            self.assertTrue(p.fullmatch('\\') is None)
            self.assertTrue(p.fullmatch('A') is None)

    def test_empty_property_before_caret(self):
        """A `^` after a property that resolves to nothing must not negate the set."""

        for pattern in (rb'[\p{Han}^a]', rb'[\N{CJK UNIFIED IDEOGRAPH-4E00}^a]', rb'[^\p{Han}^a]'):
            p = bre.compile(pattern)
            negated = pattern.startswith(b'[^')
            self.assertEqual(p.fullmatch(b'^') is None, negated)
            self.assertEqual(p.fullmatch(b'a') is None, negated)
            self.assertEqual(p.fullmatch(b'b') is not None, negated)

    def test_non_raw_string_unicode(self):
        """Test non raw string Unicode notation."""

        self.assertTrue(bre.compile('\\u0070\\U00000070').match('pp') is not None)
        self.assertTrue(bre.compile('\\Q\\u0070\\U00000070\\E').match('\\u0070\\U00000070') is not None)

    def test_compile_attributes(self):
        """Test compile attributes."""

        p = bre.compile('(?x)test')
        self.assertEqual(p.pattern, p._pattern.pattern)
        self.assertEqual(p.flags, p._pattern.flags)
        self.assertEqual(p.groups, p._pattern.groups)
        self.assertEqual(p.groupindex, p._pattern.groupindex)
        self.assertEqual(p.scanner, p._pattern.scanner)

    def test_compile_passthrough(self):
        """Test conditions where a compile object passes through functions."""

        p = bre.compile('test')
        self.assertTrue(p == bre.compile(p))
        with pytest.raises(ValueError):
            bre.compile(p, bre.X)
        with pytest.raises(ValueError):
            bre.compile(p, auto_compile=False)
        with pytest.raises(ValueError):
            bre.compile_search(p, bre.X)
        self.assertEqual(bre.sub(p, 'success', 'test'), 'success')

    def test_hash(self):
        """Test hashing of search."""

        p1 = bre.compile('test')
        p2 = bre.compile('test')
        p3 = bre.compile('test', bre.X)
        p4 = bre.compile(b'test')

        self.assertTrue(p1 == p2)
        self.assertTrue(p1 != p3)
        self.assertTrue(p1 != p4)

        p5 = copy.copy(p1)
        self.assertTrue(p1 == p5)
        self.assertTrue(p5 in {p1})

    def test_not_flags(self):
        """Test invalid flags."""

        with pytest.raises(_constants.error):
            bre.compile(r'(?-q:test)')

    def test_comment_failures(self):
        """Test comment failures."""

        with pytest.raises(PatternError):
            bre.compile(r'test(?#test')

    def test_inverse_posix_property(self):
        """Test inverse POSIX property."""

        self.assertTrue(bre.compile(r'[[:^xdigit:]]').match('i') is not None)

    def test_inverse_posix_compatibility_property(self):
        """Test that an inverse POSIX class uses the POSIX compatibility form of the class it inverts."""

        # `ARABIC-INDIC DIGIT ZERO`, `FULLWIDTH DIGIT ZERO`, and `FULLWIDTH LATIN CAPITAL LETTER A`
        chars = '0aZ_ $+!\u0660\uff10\uff21'
        for name in ('alnum', 'digit', 'punct', 'xdigit'):
            for flags in (0, re.ASCII):
                p1 = bre.compile(f'[[:^{name}:]]', flags)
                p2 = bre.compile(f'[^[:{name}:]]', flags)
                self.assertEqual(
                    [c for c in chars if p1.fullmatch(c)],
                    [c for c in chars if p2.fullmatch(c)],
                    (name, flags)
                )

        self.assertTrue(bre.fullmatch(r'[[:^digit:]]', '\u0660') is not None)
        self.assertTrue(bre.fullmatch(r'[[:^alnum:]]', '\u0660') is not None)
        self.assertTrue(bre.fullmatch(r'[[:^xdigit:]]', '\uff21') is not None)
        self.assertTrue(bre.fullmatch(r'[[:^punct:]]', '$') is None)
        self.assertTrue(bre.fullmatch(r'[a[:^punct:]]+', 'a+') is None)
        self.assertTrue(bre.fullmatch(r'[[:^punct=yes:]]', '$') is None)
        self.assertTrue(bre.fullmatch(r'[[:^digit=no:]]', '0') is not None)

    def test_inverse_posix_compatibility_property_bytes(self):
        """Test that an inverse POSIX class uses the POSIX compatibility form in a byte string."""

        chars = [bytes([c]) for c in range(0x80)]
        p1 = bre.compile(rb'[[:^punct:]]')
        p2 = bre.compile(rb'[^[:punct:]]')
        self.assertEqual([c for c in chars if p1.fullmatch(c)], [c for c in chars if p2.fullmatch(c)])
        self.assertTrue(p1.fullmatch(b'$') is None)

    def test_posix_property_bad_syntax(self):
        """Test that we ignore an incomplete POSIX syntax."""

        with pytest.warns(FutureWarning):
            self.assertTrue(bre.compile(r'[[:a]]').match('a]') is not None)
        with pytest.warns(FutureWarning):
            self.assertTrue(bre.compile(r'[[:a]').match('a') is not None)
        with pytest.warns(FutureWarning):
            self.assertTrue(bre.compile(r'[[:graph:a]').match('a') is not None)

    def test_bare_letter_after_inner_bracket_is_literal(self):
        """Test that a letter right after an inner `[` is a literal char, not a property."""

        pattern = bre.compile(r'[x[l]]')
        self.assertTrue(pattern.match('[]') is not None)
        self.assertTrue(pattern.match('l]') is not None)
        self.assertTrue(pattern.match('x]') is not None)
        self.assertTrue(pattern.match('a]') is None)
        pattern = bre.compile(r'[}[d]')
        self.assertTrue(pattern.match('[') is not None)
        self.assertTrue(pattern.match('d') is not None)
        self.assertTrue(pattern.match('}') is not None)

    def test_unicode_property_failures(self):
        """Test Unicode property."""

        with pytest.raises(PatternError):
            bre.compile(r'\p')

        with pytest.raises(PatternError):
            bre.compile(r'\p.')

        with pytest.raises(PatternError):
            bre.compile(r'\p{')

        with pytest.raises(PatternError):
            bre.compile(r'\p{A.')

        with pytest.raises(PatternError):
            bre.compile(r'\p{A')

        with pytest.raises(PatternError):
            bre.compile(r'\p{a:}')

        with pytest.raises(PatternError):
            bre.compile(r'\p{a:.')

    def test_named_unicode_failures(self):
        """Test named Unicode failures."""

        with pytest.raises(PatternError):
            bre.compile(r'\N')

        with pytest.raises(PatternError):
            bre.compile(r'\Na')

        with pytest.raises(PatternError):
            bre.compile(r'\N{A.')

        with pytest.raises(PatternError):
            bre.compile(r'\N{A')

        with pytest.raises(PatternError):
            bre.compile(r'\N{Undefined character}')

        with pytest.raises(PatternError):
            bre.compile_replace(re.compile(r'(a)'), r'\N{Undefined character}')

    def test_named_sequence(self):
        """Test that a named character sequence is not accepted as a character name."""

        # `KEYCAP NUMBER SIGN` names the sequence `#\uFE0F\u20E3`, not a character.
        with pytest.raises(PatternError):
            bre.compile(r'\N{KEYCAP NUMBER SIGN}')

        with pytest.raises(PatternError):
            bre.compile(r'[\N{KEYCAP NUMBER SIGN}]')

        with pytest.raises(PatternError):
            bre.compile(rb'\N{KEYCAP NUMBER SIGN}')

    def test_word_boundary(self):
        """Test word boundary."""

        pattern = bre.compile_search(r'\mtest')
        self.assertEqual(
            pattern.pattern,
            r"\b(?=\w)test"
        )
        pattern = bre.compile_search(r'test\M')
        self.assertEqual(
            pattern.pattern,
            r"test\b(?<=\w)"
        )

        with pytest.raises(_constants.error):
            bre.compile_search(r'[\m]test')

    def test_cache(self):
        """Test cache."""

        bre.purge()
        self.assertEqual(bre._get_cache_size(), 0)
        self.assertEqual(bre._get_cache_size(True), 0)
        for _ in range(1000):
            value = str(random.randint(1, 10000))
            p = bre.compile(value)
            p.sub('', value)
            self.assertTrue(bre._get_cache_size() > 0)
            self.assertTrue(bre._get_cache_size() > 0)
        self.assertTrue(bre._get_cache_size() == 500)
        self.assertTrue(bre._get_cache_size(True) == 500)
        bre.purge()
        self.assertEqual(bre._get_cache_size(), 0)
        self.assertEqual(bre._get_cache_size(True), 0)
        self.assertEqual(len(re._cache), 0)

    def test_global_flags_not_at_start(self):
        """Test global flags not at the start."""

        with pytest.raises(PatternError):
            bre.compile_search(r'((?a)(?u))')

        with pytest.raises(PatternError):
            bre.compile_search(r'(?-x:(?x))', re.VERBOSE)

    def test_unicode_ascii_swap(self):
        """Test Unicode ASCII swapping."""

        pattern = bre.compile_search(r'(?u:\w{2})(?a:\w{2})(?u:\w{2})')
        self.assertTrue(pattern.match('ÀÀAAÀÀ') is not None)
        self.assertTrue(pattern.match('ÀÀAÀÀÀ') is None)
        self.assertTrue(pattern.match('ÀÀÀAÀÀ') is None)

    def test_comments_with_scoped_verbose(self):
        """Test scoped verbose with comments (Python 3.6+)."""

        pattern = bre.compile_search(
            r'''(?u)Test # \R(?#\R)(?x:
            Test #\R(?#\R)
            (Test # \R
            )Test #\R
            )Test # \R'''
        )

        self.assertEqual(
            pattern.pattern,
            r'''(?u)Test # (?:\r\n|(?!\r\n)[\n\v\f\r\x85\u2028\u2029])(?#\R)(?x:
            Test #\\R(?#\\R)
            (Test # \\R
            )Test #\\R
            )Test # (?:\r\n|(?!\r\n)[\n\v\f\r\x85\u2028\u2029])'''
        )

        self.assertTrue(pattern.match('Test # \nTestTestTestTest # \r\n') is not None)

    def test_byte_string_named_chars(self):
        """Test byte string named char."""

        pattern = bre.compile_search(br'\N{Latin small letter a}')
        self.assertEqual(
            pattern.pattern,
            br'\141'
        )
        self.assertTrue(pattern.match(b'a') is not None)

        pattern = bre.compile_search(br'[^\N{Latin small letter a}]')
        self.assertEqual(
            pattern.pattern,
            br'[^\141]'
        )
        self.assertTrue(pattern.match(b'b') is not None)

        pattern = bre.compile_search(br'\N{black club suit}')
        self.assertEqual(
            pattern.pattern,
            b'(?!)'
        )
        self.assertTrue(pattern.match(b'a') is None)

        pattern = bre.compile_search(br'[\N{black club suit}]')
        self.assertEqual(
            pattern.pattern,
            b'(?!)'
        )
        self.assertTrue(pattern.match(b'a') is None)

        pattern = bre.compile_search(br'[^\N{black club suit}]')
        self.assertEqual(
            pattern.pattern,
            b'[\x00-\xff]'
        )
        self.assertTrue(pattern.match(b'a') is not None)

    def test_byte_string_named_char_ranges(self):
        """Test ranges in byte strings with named characters beyond the byte range, matching Regex."""

        big = r'\N{CJK UNIFIED IDEOGRAPH-4E00}'
        big2 = r'\N{CJK UNIFIED IDEOGRAPH-4E01}'

        def matches(pattern):
            p = bre.compile(pattern.encode('latin-1'))
            return frozenset(c for c in range(256) if p.fullmatch(bytes([c])))

        # A range that ends beyond the byte range includes everything up to the end of the byte range.
        self.assertEqual(matches(f'[a-{big}]'), frozenset(range(0x61, 0x100)))
        self.assertEqual(matches(f'[a-{big}c]'), frozenset(range(0x61, 0x100)))
        self.assertEqual(matches(f'[^a-{big}]'), frozenset(range(0x61)))
        self.assertEqual(matches(rf'[\N{{LATIN SMALL LETTER E WITH ACUTE}}-{big}]'), frozenset(range(0xE9, 0x100)))

        # A range that starts beyond the byte range matches nothing, if it is a valid range.
        self.assertEqual(matches(f'[{big}-{big2}]'), frozenset())
        self.assertEqual(matches(f'[x{big}-{big2}]'), frozenset(b'x'))
        for pattern in (f'[{big}-a]', f'[{big2}-{big}]', rf'[{big}-\x41]'):
            with pytest.raises(PatternError, match='bad character range'):
                bre.compile(pattern.encode('latin-1'))

        # A `-` that isn't a range operator is a literal, and the named character matches nothing.
        self.assertEqual(matches(f'[{big}-]'), frozenset(b'-'))
        self.assertEqual(matches(f'[-{big}]'), frozenset(b'-'))
        self.assertEqual(matches(f'[x{big}-]'), frozenset(b'-x'))
        self.assertEqual(matches(f'[a-c-{big}]'), frozenset(b'-abc'))
        self.assertEqual(matches(rf'[\x21-\x41-{big}]'), frozenset(range(0x21, 0x42)))

    def test_escapes_in_char_groups(self):
        """Escapes in a character set are single members, so ranges and named characters work with them."""

        esc = '\\'
        self.assertEqual([c for c in 'ABCD' if bre.fullmatch(f'[{esc}u0041-{esc}u0043]', c)], ['A', 'B', 'C'])
        self.assertEqual([c for c in 'ABCD' if bre.fullmatch(r'[\U00000041-\U00000043]', c)], ['A', 'B', 'C'])

        # An octal escape ends at the first character that isn't an octal digit.
        self.assertEqual([c for c in ('\x01', '\x18', '8', '1') if bre.fullmatch(r'[\18]', c)], ['\x01', '8'])

        # The `-` after an octal escape that ends a range is a literal.
        p = bre.compile(rb'[\041-\101-\N{CJK UNIFIED IDEOGRAPH-4E00}]')
        self.assertEqual(frozenset(c for c in range(256) if p.fullmatch(bytes([c]))), frozenset(range(0x21, 0x42)))

        # Escapes with too few digits.
        with pytest.raises(re.error, match='incomplete escape'):
            bre.compile(r'[\x4]')
        for pattern in (r'[\x4', f'[{esc}u004', r'[\10'):
            with pytest.raises(PatternError, match='unterminated character set'):
                bre.compile(pattern)

    def test_uts18_properties(self):
        """Test `Any`, `Assigned`, and `ASCII`, which UTS #18 requires."""

        unassigned = chr(0x0378)
        for pattern, expected in (
            (r'\p{Any}', ['A', 'é', unassigned]),
            (r'\P{Any}', []),
            (r'\p{Assigned}', ['A', 'é']),
            (r'\P{Assigned}', [unassigned]),
            (r'\p{ASCII}', ['A']),
            (r'\p{ASCII=No}', ['é', unassigned]),
            (r'[[:^ascii:]x]', ['é', unassigned]),
        ):
            p = bre.compile(pattern)
            self.assertEqual([c for c in ('A', 'é', unassigned) if p.fullmatch(c)], expected, pattern)

        # `ASCII` is also an alias of the `Basic_Latin` block, with the same characters.
        expected = [chr(c) for c in range(0x100) if c < 0x80]
        for pattern in (r'\p{ASCII}', r'\p{InASCII}', r'\p{Block=ASCII}', r'\p{IsASCII}'):
            p = bre.compile(pattern)
            self.assertEqual([chr(c) for c in range(0x100) if p.fullmatch(chr(c))], expected, pattern)

        # `Any` is every character, even in ASCII mode, as it is in Regex.
        self.assertTrue(bre.fullmatch(r'\p{Any}', 'é', re.ASCII) is not None)
        self.assertTrue(bre.fullmatch(r'\P{Any}', 'é', re.ASCII) is None)
        self.assertTrue(bre.fullmatch(r'\p{Assigned}', 'é', re.ASCII) is None)
        self.assertEqual(len([c for c in range(256) if bre.fullmatch(rb'\p{Any}', bytes([c]))]), 256)
        self.assertEqual(len([c for c in range(256) if bre.fullmatch(rb'\p{ASCII}', bytes([c]))]), 128)

    def test_python_properties(self):
        """Test `Numeric` and `Printable`, which follow Python's `str.isnumeric()` and `str.isprintable()`."""

        numeric = bre.compile(r'\p{Numeric}')
        for c in ('5', chr(0x0663), chr(0x00BD), chr(0x216B), chr(0x5146)):
            self.assertTrue(numeric.fullmatch(c) is not None, c)
        self.assertTrue(numeric.fullmatch('a') is None)

        printable = bre.compile(r'\p{Printable}')
        self.assertTrue(printable.fullmatch('a') is not None)
        self.assertTrue(printable.fullmatch(' ') is not None)
        for c in ('\t', '\n', '\xa0', '\xad', chr(0xE000), chr(0x0378)):
            self.assertTrue(printable.fullmatch(c) is None, c)

        for pattern, expected in ((rb'\p{Numeric}', range(0x30, 0x3A)), (rb'\p{Printable}', range(0x20, 0x7F))):
            self.assertEqual([c for c in range(256) if bre.fullmatch(pattern, bytes([c]))], list(expected), pattern)

    def test_is_prefix(self):
        """An initial `is` is allowed on property names and General Category values, as Unicode allows."""

        for pattern, expected in (
            (r'\p{IsLu}', ['A']),
            (r'\p{Is_Uppercase_Letter}', ['A']),
            (r'\P{IsLu}', ['a', '1']),
            (r'\p{^IsLu}', ['a', '1']),
            (r'[[:IsLu:]]', ['A']),
            (r'[x\p{IsLu}]', ['A']),
            (r'\p{gc=IsLu}', ['A']),
            (r'\p{IsGC=Lu}', ['A']),
            (r'\p{Is_General_Category=IsLu}', ['A']),
            (r'\p{IsAlpha=Yes}', ['A', 'a']),
            (r'\P{IsAlpha=No}', ['A', 'a']),
            (r'\p{IsScript=Latin}', ['A', 'a']),
            # Already supported
            (r'\p{IsLatin}', ['A', 'a']),
            (r'\p{IsAlpha}', ['A', 'a']),
        ):
            p = bre.compile(pattern)
            self.assertEqual([c for c in 'Aa1' if p.fullmatch(c)], expected, pattern)

        # Only removed once
        for pattern in (r'\p{IsIsLu}', r'\p{gc=IsIsLu}', r'\p{IsIsGC=Lu}'):
            with pytest.raises(ValueError):
                bre.compile(pattern)

        # Values that begin with `is` are unchanged.
        self.assertTrue(bre.fullmatch(r'\p{lb=IS}', ',') is not None)
        self.assertTrue(bre.fullmatch(r'\p{ccc=IS}', chr(0x0345)) is not None)
        self.assertTrue(bre.fullmatch(r'\p{dt=Iso}', chr(0xFE80)) is not None)

    def test_cased_letter_ampersand(self):
        """`L&` is a terse form of `Cased_Letter` (`LC`)."""

        # Uppercase, lowercase, and `titlecase` letters are cased letters, other letters and digits are not.
        chars = 'Aaǅª1'
        cased = ['A', 'a', 'ǅ']
        for pattern, expected in (
            (r'\p{L&}', cased),
            (r'\p{l&}', cased),
            (r'\p{gc=L&}', cased),
            (r'\p{General_Category: L&}', cased),
            (r'\p{IsL&}', cased),
            (r'\p{gc=IsL&}', cased),
            (r'[x\p{L&}]', cased),
            (r'[[:L&:]]', cased),
            (r'\P{L&}', ['ª', '1']),
            (r'\p{^L&}', ['ª', '1']),
            (r'[^\p{L&}]', ['ª', '1']),
        ):
            p = bre.compile(pattern)
            self.assertEqual([c for c in chars if p.fullmatch(c)], expected, pattern)

        self.assertEqual(bre.compile(r'\p{L&}').pattern, bre.compile(r'\p{LC}').pattern)
        self.assertEqual(bre.compile(r'\P{L&}').pattern, bre.compile(r'\P{LC}').pattern)
        self.assertEqual(bre.compile(rb'\p{L&}').pattern, bre.compile(rb'\p{LC}').pattern)

    def test_negated_property_ignorecase(self):
        """Negated properties should not match the other case of characters in the property."""

        def matches(pattern, chars='Aa1x', flags=re.IGNORECASE):
            p = bre.compile(pattern, flags)
            return [c for c in chars if p.fullmatch(c)]

        # On their own
        for pattern in (r'\P{Lu}', r'\p{^Lu}', r'\PL', r'[\P{Lu}]', r'[[:^upper:]]', r'[^\p{Lu}]'):
            self.assertEqual(matches(pattern, 'Aa1'), ['1'], pattern)
        self.assertEqual(matches(r'\P{Lu}', 'Aa1', 0), ['a', '1'])

        # With other members of a set
        self.assertEqual(matches(r'[\P{Lu}x]'), ['1', 'x'])
        self.assertEqual(matches(r'[x\P{Lu}\d]'), ['1', 'x'])
        self.assertEqual(matches(r'[\P{Lu}\P{Ll}]'), ['1'])
        self.assertEqual(matches(r'[^\P{Lu}x]'), ['A', 'a'])
        self.assertEqual(matches(r'[^\P{Lu}\P{Ll}]'), ['A', 'a', 'x'])
        self.assertEqual(matches(r'[^\P{Lu}\d]'), ['A', 'a', 'x'])
        self.assertEqual(matches(r'[\P{Lu}x]', flags=0), ['a', '1', 'x'])
        self.assertEqual(matches(r'[^\P{Lu}x]', flags=0), ['A'])

        # A literal `^` after the negating `^`
        self.assertEqual(matches(r'[^^\P{Nd}]', '^1a'), ['1'])

        # Quantifiers and lookbehinds
        self.assertTrue(bre.fullmatch(r'[\P{Lu}x]{2}', 'X1', re.IGNORECASE) is not None)
        self.assertTrue(bre.fullmatch(r'[\P{Lu}x]{2}', 'A1', re.IGNORECASE) is None)
        self.assertTrue(bre.search(r'(?<=[^\P{Lu}x])b', 'ab', re.IGNORECASE) is not None)
        self.assertTrue(bre.search(r'(?<=[^\P{Lu}x])b', 'xb', re.IGNORECASE) is None)
        self.assertTrue(bre.search(r'(?<![\P{Lu}x])b', 'Ab', re.IGNORECASE) is not None)

        # Byte strings
        self.assertEqual([c for c in b'Aa1' if bre.fullmatch(rb'[\P{Lu}x]', bytes([c]), re.IGNORECASE)], [ord('1')])

    def test_negated_property_set_quantifiers(self):
        """Quantifiers apply to the whole negated set when it contains negated properties."""

        # Negated sets with another member and quantifiers
        self.assertIsNone(bre.fullmatch(r'[^A\P{Lu}]+', 'BAAA'))
        self.assertEqual(bre.match(r'[^A\P{Lu}]+', 'BAAA').group(0), 'B')
        self.assertEqual(bre.fullmatch(r'[^A\P{Lu}]+', 'BCD').group(0), 'BCD')
        self.assertIsNone(bre.fullmatch(r'[^A\P{Lu}]{2}', 'BA'))
        self.assertEqual(bre.fullmatch(r'[^A\P{Lu}]{2}', 'BC').group(0), 'BC')
        self.assertEqual(bre.match(r'[^A\P{Lu}]*', 'A').group(0), '')
        self.assertEqual(bre.match(r'[^A\P{Lu}]?', 'A').group(0), '')
        self.assertEqual(bre.match(r'[^A\P{Lu}]{0,2}', 'A').group(0), '')
        self.assertEqual(bre.match(r'[^A\P{Lu}]++', 'BAAA').group(0), 'B')
        self.assertEqual(bre.match(r'[^A\P{Lu}]*+', 'A').group(0), '')
        self.assertEqual(bre.match(r'[^A\P{Lu}]??', 'A').group(0), '')

        # Multiple negated properties in a negated set
        self.assertIsNone(bre.fullmatch(r'[^\P{Lu}\P{ASCII}]+', 'Ba'))
        self.assertIsNone(bre.fullmatch(r'[^\P{Lu}\P{ASCII}]+', 'B123'))
        self.assertEqual(bre.fullmatch(r'[^\P{Lu}\P{ASCII}]+', 'BCD').group(0), 'BCD')
        self.assertEqual(bre.match(r'[^\P{Lu}\P{ASCII}]*', 'a').group(0), '')
        self.assertIsNone(bre.fullmatch(r'[^A\P{Lu}\P{ASCII}]+', 'BA'))
        self.assertIsNone(bre.fullmatch(r'[^A\P{Lu}\P{ASCII}]+', 'Ba'))
        self.assertEqual(bre.fullmatch(r'[^A\P{Lu}\P{ASCII}]+', 'BC').group(0), 'BC')
        self.assertEqual(bre.match(r'[^A\P{Lu}\P{ASCII}]*', 'A').group(0), '')

        # POSIX negated classes and case-insensitive matching
        self.assertIsNone(bre.fullmatch(r'[^A[:^upper:]]+', 'BAAA'))
        self.assertEqual(bre.match(r'[^A[:^upper:]]*', 'A').group(0), '')
        self.assertIsNone(bre.fullmatch(r'[^a\P{Lu}]+', 'Baaa', re.IGNORECASE))
        self.assertEqual(bre.fullmatch(r'[^a\P{Lu}]+', 'BbCc', re.IGNORECASE).group(0), 'BbCc')
        self.assertEqual(bre.match(r'[^a\P{Lu}]*', 'a', re.IGNORECASE).group(0), '')
        self.assertIsNone(bre.fullmatch(r'(?i:[^a\P{Lu}]+)', 'Baaa'))
        self.assertEqual(bre.match(r'(?i:[^a\P{Lu}]*)', 'A').group(0), '')

        # Quantified lookbehinds, verbose mode, and single negated property
        self.assertIsNone(bre.search(r'(?<=[^A\P{Lu}]{2})x', 'BAx'))
        self.assertEqual(bre.search(r'(?<=[^A\P{Lu}]{2})x', 'BCx').group(0), 'x')
        self.assertIsNone(bre.fullmatch(r'[^A\P{Lu}] +', 'BAAA', re.VERBOSE))
        self.assertEqual(bre.fullmatch(r'[^^A\P{Lu}]+', 'BC').group(0), 'BC')
        self.assertIsNone(bre.fullmatch(r'[^^A\P{Lu}]+', 'B^'))
        self.assertEqual(bre.fullmatch(r'[^\P{Lu}]+', 'ABC').group(0), 'ABC')
        self.assertIsNone(bre.fullmatch(r'[^\P{Lu}]+', 'AbC'))

        # Byte strings and capturing group numbering
        self.assertIsNone(bre.fullmatch(rb'[^A\P{Lu}]+', b'BAAA'))
        self.assertEqual(bre.match(rb'[^A\P{Lu}]*', b'A').group(0), b'')
        self.assertIsNone(bre.fullmatch(rb'[^\P{Lu}\P{Hex_Digit}]+', b'BG'))
        self.assertEqual(bre.fullmatch(rb'[^\P{Lu}\P{Hex_Digit}]+', b'BF').group(0), b'BF')
        self.assertEqual(bre.match(rb'[^\P{Lu}\P{Hex_Digit}]*', b'G').group(0), b'')
        self.assertEqual(bre.fullmatch(r'(a)[^A\P{Lu}]+(b)', 'aBCb').groups(), ('a', 'b'))

        # Short octal escapes separated by a property do not merge with following digits
        self.assertEqual(bre.fullmatch(r'[^\10\P{ASCII}1]+', 'BA').group(0), 'BA')
        self.assertIsNone(bre.fullmatch(r'[^\10\P{ASCII}1]+', 'B\x08'))
        self.assertIsNone(bre.fullmatch(r'[^\10\P{ASCII}1]+', 'B1'))
        self.assertEqual(bre.fullmatch(rb'[^\10\P{ASCII}1]+', b'BA').group(0), b'BA')
        self.assertIsNone(bre.fullmatch(rb'[^\10\P{ASCII}1]+', b'B\x08'))
        self.assertIsNone(bre.fullmatch(rb'[^\10\P{ASCII}1]+', b'B1'))
        self.assertEqual(bre.fullmatch(rb'[^\10\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}1]+', b'BA').group(0), b'BA')
        self.assertIsNone(bre.fullmatch(rb'[^\10\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}1]+', b'B\x08'))
        self.assertIsNone(bre.fullmatch(rb'[^\10\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}1]+', b'B1'))
        self.assertEqual(bre.fullmatch(rb'[^\10\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}-1]+', b'B0').group(0), b'B0')
        self.assertIsNone(bre.fullmatch(rb'[^\10\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}-1]+', b'B-'))
        self.assertIsNone(bre.fullmatch(rb'[^\10\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}-1]+', b'B1'))
        self.assertIsNone(bre.fullmatch(rb'[^\10\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}-1]+', b'B\x08'))
        self.assertEqual(bre.fullmatch(rb'[^A\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}-Z]+', b'0B').group(0), b'0B')
        self.assertIsNone(bre.fullmatch(rb'[^A\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}-Z]+', b'0-'))
        self.assertIsNone(bre.fullmatch(rb'[^A\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}-Z]+', b'0A'))
        self.assertIsNone(bre.fullmatch(rb'[^A\P{ASCII}\N{SNOWMAN}-\N{SNOWFLAKE}-Z]+', b'0Z'))
        self.assertIsNone(bre.fullmatch(rb'[-\N{SNOWMAN}-\N{SNOWFLAKE}-Z]', b'0'))
        self.assertIsNotNone(bre.fullmatch(rb'[-\N{SNOWMAN}-\N{SNOWFLAKE}-Z]', b'-'))
        # `--` is a set difference in Python 3.16+, and was a range starting with `-` before that.
        self.assertEqual(bre.fullmatch(rb'[-\N{SNOWMAN}-\N{SNOWFLAKE}--Z]', b'0') is None, PY316_PLUS)
        self.assertIsNotNone(bre.fullmatch(rb'[-\N{SNOWMAN}-\N{SNOWFLAKE}--Z]', b'-'))
        self.assertEqual(bre.fullmatch(r'[^\0\P{ASCII}7]+', 'B\x07').group(0), 'B\x07')
        self.assertIsNone(bre.fullmatch(r'[^\0\P{ASCII}7]+', 'B\x00'))
        self.assertIsNone(bre.fullmatch(r'[^\0\P{ASCII}7]+', 'B7'))
        self.assertEqual(bre.fullmatch(r'[^\10[:^ascii:]1]+', 'BA').group(0), 'BA')
        self.assertIsNone(bre.fullmatch(r'[\10\P{ASCII}1]', 'A'))
        self.assertIsNotNone(bre.fullmatch(r'[\10\P{ASCII}1]', '\x08'))
        self.assertIsNotNone(bre.fullmatch(r'[\10\P{ASCII}1]', '1'))
        self.assertIsNotNone(bre.fullmatch(r'[\10\p{Nd}]', '\x08'))
        self.assertIsNotNone(bre.fullmatch(r'[\10\p{Nd}]', '0'))
        self.assertIsNone(bre.fullmatch(r'[\10\p{Nd}]', '@'))

        # Ordinary character classes keep original short octal diagnostics intact
        for bad_range in (r'[\7-\0]', rb'[\7-\0]'):
            with self.assertRaises(re.error) as ctx:
                bre.compile_search(bad_range)
            self.assertEqual(ctx.exception.pos, 1)
            self.assertIn(r'\7-\0', str(ctx.exception))
        for bad_octal in (r'[\0\400]', rb'[\0\400]'):
            with self.assertRaises(re.error) as ctx:
                bre.compile_search(bad_octal)
            self.assertEqual(ctx.exception.pos, 3)

    def test_negated_property_set_ignorecase_scope(self):
        """Sets with negated properties are only split up where they need to be."""

        # A single set when case matters, including when it is turned back on in a scope.
        for pattern, flags in (
            (r'[^A\P{Lu}]', 0),
            (r'[a\P{Lu}]', 0),
            (r'[^\P{Lu}\P{ASCII}]', 0),
            (r'[^A[:^upper:]]', 0),
            (rb'[^A\P{Lu}]', 0),
            (r'[^A\P{Lu}]', re.ASCII),
        ):
            text = bre.compile_search(pattern, flags).pattern
            self.assertNotIn(b'(?' if isinstance(text, bytes) else '(?', text, pattern)

        # The same pattern with different flags is not shared in the cache.
        self.assertIsNotNone(bre.fullmatch(r'[a\P{Lu}]', 'b'))
        self.assertIsNone(bre.fullmatch(r'[a\P{Lu}]', 'b', re.IGNORECASE))
        self.assertIsNotNone(bre.fullmatch(r'[a\P{Lu}]', 'b'))

        # `b` only matches when case matters.
        for pattern, flags, expected in (
            (r'(?i)[a\P{Lu}]', 0, False),
            (r'(?i:[a\P{Lu}])', 0, False),
            (r'(?i:(?:[a\P{Lu}]))', 0, False),
            (r'(?-i:[a\P{Lu}])', re.IGNORECASE, True),
            (r'(?i)(?-i:[a\P{Lu}])', 0, True),
            (r'(?s-i:[a\P{Lu}])', re.IGNORECASE, True),
            (r'(?-i:(?i:[a\P{Lu}]))', re.IGNORECASE, False),
            # Restored after the scope
            (r'(?i:x)?[a\P{Lu}]', 0, True),
            (r'(?-i:x)?[a\P{Lu}]', re.IGNORECASE, False),
        ):
            self.assertEqual(bre.fullmatch(pattern, 'b', flags) is not None, expected, (pattern, flags))

        # Quantifiers apply to the whole set when it is split up.
        for pattern, text, expected in (
            (r'[^a\P{Lu}]+', 'BcAb', 'Bc'),
            (r'[^a\P{Lu}]{0,2}', 'a', ''),
            (r'[^a\P{Lu}]++', 'BcAb', 'Bc'),
            (r'[^\P{Lu}\P{ASCII}]+', 'Bc1', 'Bc'),
            (r'[^\P{Lu}\P{ASCII}]*', '1', ''),
            (r'[^a\P{Lu}\P{ASCII}]*', 'A', ''),
            (rb'[^a\P{Lu}]+', b'BcAb', b'Bc'),
        ):
            self.assertEqual(bre.match(pattern, text, re.IGNORECASE).group(0), expected, pattern)

        # Members that can't be resolved to specific characters, or that should be left to Re, are split up.
        self.assertIn('(?', bre.compile_search(r'[^\d\P{Nd}]').pattern)
        self.assertIsNone(bre.search(r'[^\d\P{Nd}]', '1a'))
        self.assertEqual(bre.match(r'[^\W\P{Lu}]+', 'ABa').group(0), 'AB')
        self.assertIn('(?', bre.compile_search(r'[^A[\P{Lu}]').pattern)
        self.assertIn('(?', bre.compile_search(r'[^\&&\P{Po}]').pattern)
        self.assertEqual(bre.match(r'[^\&&\P{Po}]+', '!?&').group(0), '!?')
        self.assertEqual(bre.match(r'[^A[\P{Lu}]+', 'BCA').group(0), 'BC')
        for pattern in (r'[^b-a\P{Lu}]', r'[^\400\P{Lu}]', r'[^\y\P{Lu}]', r'[^\U00110000\P{Lu}]'):
            with self.assertRaises(re.error):
                bre.compile_search(pattern)

        # Every form of member that can be resolved
        for member, removed in (
            ('C', 'C'), ('C-E', 'CDE'), (r'\x43', 'C'), (r'\u0043-\U00000045', 'CDE'), (r'\103', 'C'),
            (r'\103-E', 'CDE'), ('C-', 'C'), ('-C', 'C'), ('D-EC-D', 'CDE'), (r'\n\b\]\\\-C', 'C'),
            (r'\N{LATIN CAPITAL LETTER C}', 'C'), (r'\p{ASCII_Hex_Digit}', 'ABCDEF'), ('A-Z', 'ABCDEFG'), ('é', ''),
            ('C-ED', 'CDE'), (r'C-\U0010ffff', 'CDEFG'), (r'C\[', 'C')
        ):
            if PY316_PLUS and member == 'C-':
                # Python 3.16+ treats a range next to a property as an error.
                continue
            kept = [c for c in 'ABCDEFG' if c not in removed]
            p = bre.compile_search(fr'[^{member}\P{{Lu}}]')
            self.assertNotIn('(?', p.pattern, member)
            self.assertEqual([c for c in 'ABCDEFGa1-]\n' if p.fullmatch(c)], kept, member)
            p = bre.compile_search(fr'[{member}\P{{Lu}}]')
            self.assertEqual([c for c in 'ABCDEFGa1' if not p.fullmatch(c)], kept, member)

        # Properties that contain `[`
        p = bre.compile_search(r'[^(\P{Ps}]+')
        self.assertNotIn('(?', p.pattern)
        self.assertEqual(p.match('[{(').group(0), '[{')

        # Nothing is left
        self.assertIsNone(bre.search(r'[^\P{Lu}\P{Ll}]', 'Aa1'))
        self.assertEqual(bre.fullmatch(r'[\P{Lu}\P{Ll}]+', 'Aa1').group(0), 'Aa1')
        self.assertEqual(bre.fullmatch(rb'[\P{Lu}\P{Ll}]+', b'Aa\xff').group(0), b'Aa\xff')

        # A property that matches everything has an inverse that matches nothing.
        self.assertIsNone(bre.search(r'[\P{Any}]', 'a^'))
        self.assertIsNotNone(bre.fullmatch(r'[^\P{Any}]', 'a'))
        self.assertIsNotNone(bre.fullmatch(r'[\P{Any}^a]', '^'))
        self.assertIsNone(bre.fullmatch(r'[\P{Any}^a]', 'b'))

    def test_binary_property_false_value(self):
        """A binary property with a false value is the set of characters with that value, not a negation."""

        # So case-insensitive matching applies to that set, as it does in Regex.
        p = bre.compile(r'[\p{Lowercase=No}x]', re.IGNORECASE)
        self.assertEqual([c for c in 'Aa1x' if p.fullmatch(c)], ['A', 'a', '1', 'x'])

        # Negations of a property alias with a value
        for pattern, expected in (
            (r'\P{Alpha=No}', ['A', 'a']), (r'\p{^Alpha=No}', ['A', 'a']), (r'\P{Alpha=Yes}', ['1', ' ']),
            (r'\P{Upper=F}', ['A']), (r'\P{WSpace=No}', [' '])
        ):
            self.assertEqual([c for c in 'Aa1 ' if bre.fullmatch(pattern, c)], expected, pattern)

    def test_caret_after_negation(self):
        """A `^` after the negating `^` is a literal."""

        self.assertEqual([c for c in '^]a' if bre.fullmatch(r'[^^]', c)], [']', 'a'])
        self.assertEqual([c for c in '^]a' if bre.fullmatch(r'[^^^]', c)], [']', 'a'])
        self.assertEqual([c for c in '^]ab-' if bre.fullmatch(r'[^^-a]', c)], [']', 'b', '-'])
        self.assertEqual([c for c in '^]ab' if bre.fullmatch(r'[^^]]', c + ']')], [']', 'a', 'b'])

    def test_comments(self):
        """Test comments v0."""

        pattern = bre.compile_search(
            r'''(?xu)
            Test # \p{XDigit}
            (Test (?#\p{XDigit}))
            Test \p{PosixXDigit}
            '''
        )

        self.assertEqual(
            pattern.pattern,
            r'''(?xu)
            Test # \\p{XDigit}
            (Test (?#\p{XDigit}))
            Test [0-9A-Fa-f]
            '''
        )

        self.assertTrue(pattern.match('TestTestTestA') is not None)

    def test_unterminated_char_set(self):
        """Test unterminated character set."""

        with pytest.raises(PatternError):
            bre.compile_search('test[test', re.UNICODE)

        pattern = bre.compile_search('\\Qtest[test', re.UNICODE)
        self.assertEqual(pattern.pattern, 'test\\[test')

    def test_unterminated_subpattern(self):
        """Test unterminated sub-pattern."""

        with pytest.raises(PatternError):
            bre.compile_search('test(test', re.UNICODE)

        pattern = bre.compile_search('\\Qtest(test', re.UNICODE)
        self.assertEqual(pattern.pattern, 'test\\(test')

    def test_trailing_bslash(self):
        """Test trailing back slash."""

        with pytest.raises(_constants.error):
            pattern = bre.compile_search('test\\', re.UNICODE)

        pattern = bre.compile_search('\\Qtest\\', re.UNICODE)
        self.assertEqual(pattern.pattern, 'test\\\\')

    def test_escape_values_in_verbose_comments(self):
        """Test added escapes in verbose comments."""

        pattern = bre.compile_search(r'(?x)test # \l \p{numbers}', re.UNICODE)
        self.assertEqual(pattern.pattern, r'(?x)test # \\l \\p{numbers}', re.UNICODE)

        # Other escapes are left alone.
        pattern = bre.compile_search('(?x)test # \\d comment\nok', re.UNICODE)
        self.assertEqual(pattern.pattern, '(?x)test # \\d comment\nok')
        self.assertTrue(pattern.fullmatch('testok') is not None)

    def test_char_group_nested_opening(self):
        """Test char group with nested opening [."""

        with pytest.warns(FutureWarning):
            pattern = bre.compile_search(r'test [[] \N{black club suit}', re.UNICODE)
        self.assertEqual(pattern.pattern, 'test [[] \u2663', re.UNICODE)

    def test_inline_comments(self):
        """Test that we properly find inline comments and avoid them."""
        pattern = bre.compile_search(r'test(?#\l\p{^IsLatin})', re.UNICODE)
        m = pattern.match('test')
        self.assertEqual(pattern.pattern, r'test(?#\l\p{^IsLatin})')
        self.assertTrue(m is not None)

    def test_unicode_name(self):
        """Test Unicode block."""

        pattern = bre.compile_search(r'\N{black club suit}', re.UNICODE)
        m = pattern.match('\N{black club suit}')
        self.assertTrue(m is not None)
        pattern = bre.compile_search(r'[\N{black club suit}]')
        m = pattern.match('\N{black club suit}')
        self.assertTrue(m is not None)

    def test_unicode_block(self):
        """Test Unicode block."""

        pattern = bre.compile_search(r'\p{InBasicLatin}')
        m = pattern.match(r'a')
        self.assertTrue(m is not None)
        m = pattern.match(r'·')
        self.assertTrue(m is None)

    def test_unicode_block_specifier(self):
        """Test Unicode block by specifier."""

        pattern = bre.compile_search(r'\p{Block: BasicLatin}')
        m = pattern.match(r'a')
        self.assertTrue(m is not None)
        m = pattern.match(r'·')
        self.assertTrue(m is None)

    def test_inverse_unicode_block(self):
        """Test inverse Unicode block."""

        pattern = bre.compile_search(r'\p{^InBasicLatin}')
        m = pattern.match(r'a')
        self.assertTrue(m is None)
        m = pattern.match(r'·')
        self.assertTrue(m is not None)

    def test_inverse_unicode_block_specifier(self):
        """Test inverse Unicode block by specifier."""

        pattern = bre.compile_search(r'\p{^Block: BasicLatin}')
        m = pattern.match(r'a')
        self.assertTrue(m is None)
        m = pattern.match(r'·')
        self.assertTrue(m is not None)

    def test_unicode_script(self):
        """Test Unicode script."""

        pattern = bre.compile_search(r'\p{IsLatin}')
        m = pattern.match(r'a')
        self.assertTrue(m is not None)
        m = pattern.match(r'·')
        self.assertTrue(m is None)

    def test_unicode_script_specifier(self):
        """Test Unicode script by specifier."""

        pattern = bre.compile_search(r'\p{Script: Latin}')
        m = pattern.match(r'a')
        self.assertTrue(m is not None)
        m = pattern.match(r'·')
        self.assertTrue(m is None)

    def test_inverse_unicode_script(self):
        """Test inverse Unicode script."""

        pattern = bre.compile_search(r'\p{^IsLatin}')
        m = pattern.match(r'a')
        self.assertTrue(m is None)
        m = pattern.match(r'·')
        self.assertTrue(m is not None)

    def test_inverse_unicode_script_specifier(self):
        """Test inverse Unicode block by specifier."""

        pattern = bre.compile_search(r'\p{^Script: Latin}')
        m = pattern.match(r'a')
        self.assertTrue(m is None)
        m = pattern.match(r'·')
        self.assertTrue(m is not None)

    def test_posix_in_group_unicode(self):
        """Test posix in a group."""

        pattern = bre.compile_search(r'Test [[:graph:]]', re.UNICODE)
        self.assertNotEqual(pattern.pattern, r'Test [[:graph:]]')

    def test_posix_in_group_unicode_with_normal_form(self):
        r"""Test posix in a group against \p{} form."""

        pattern = bre.compile_search(r'Test [[:graph:]]', re.UNICODE)
        pattern2 = bre.compile_search(r'Test [\p{Graph}]', re.UNICODE)
        self.assertEqual(pattern.pattern, pattern2.pattern)

    def test_posix_in_group_ascii(self):
        """Test posix in a group for ASCII."""

        pattern = bre.compile_search(r'Test [[:graph:]]', re.ASCII)
        pattern2 = bre.compile_search('Test [!-\\~]', re.ASCII)
        self.assertEqual(pattern.pattern, pattern2.pattern)

    def test_age_canonical_value(self):
        """Test the `UCD` canonical age value form (`1.1`, not just the `V1_1` alias)."""

        pattern = bre.compile_search(r'\p{Age=1.1}')
        pattern2 = bre.compile_search(r'\p{Age=V1_1}')
        self.assertEqual(pattern.pattern, pattern2.pattern)

        pattern = bre.compile_search(r'\p{Age:1.1}')
        pattern2 = bre.compile_search(r'\p{Age:V1_1}')
        self.assertEqual(pattern.pattern, pattern2.pattern)

    def test_age_canonical_value_in_group(self):
        """Test the canonical age value form inside a character group."""

        pattern = bre.compile_search(r'[\p{Age=13.0}]')
        pattern2 = bre.compile_search(r'[\p{Age=V13_0}]')
        self.assertEqual(pattern.pattern, pattern2.pattern)

    def test_age_canonical_value_negated(self):
        """Test the canonical age value form with a negated property."""

        pattern = bre.compile_search(r'\p{^Age=1.1}')
        pattern2 = bre.compile_search(r'\p{^Age=V1_1}')
        self.assertEqual(pattern.pattern, pattern2.pattern)

    def test_not_posix_at_start_group(self):
        """Test a situation that is not a POSIX at the start of a group."""

        pattern = bre.compile_search(r'Test [:graph:]]')
        self.assertEqual(pattern.pattern, r'Test [:graph:]]')

    def test_unrecognized_backrefs(self):
        """Test unrecognized backrefs."""

        result = _bre_parse._SearchParser(r'Testing unrecognized backrefs \k!').parse()
        self.assertEqual(r'Testing unrecognized backrefs \k!', result)

    def test_quote(self):
        """Test quoting/escaping."""

        result = _bre_parse._SearchParser(r'Testing \Q(\s+[quote]*\s+)?\E!').parse()
        self.assertEqual(r'Testing %s!' % re.escape(r'(\s+[quote]*\s+)?'), result)

    def test_normal_backrefs(self):
        """
        Test normal builtin backrefs.

        They should all pass through unaltered.
        """

        result = _bre_parse._SearchParser(r'\a\b\f\n\r\t\v\A\b\B\d\D\s\S\w\W\Z\\[\b]').parse()
        self.assertEqual(r'\a\b\f\n\r\t\v\A\b\B\d\D\s\S\w\W\Z\\[\b]', result)

    def test_quote_no_end(self):
        r"""Test quote where no `\E` is defined."""

        result = _bre_parse._SearchParser(r'Testing \Q(quote) with no [end]!').parse()
        self.assertEqual(r'Testing %s' % re.escape(r'(quote) with no [end]!'), result)

    def test_quote_in_char_groups(self):
        """Test that quote backrefs are handled in character groups."""

        result = _bre_parse._SearchParser(r'Testing [\Qchar\E block] [\Q(AVOIDANCE)\E]!').parse()
        self.assertEqual(r'Testing [char block] [\(AVOIDANCE\)]!', result)

    def test_quote_in_char_groups_with_right_square_bracket_first(self):
        """Test that quote backrefs are handled in character groups that have a right square bracket as first char."""

        result = _bre_parse._SearchParser(r'Testing [^]\Qchar\E block] []\Q(AVOIDANCE)\E]!').parse()
        self.assertEqual(r'Testing [^]char block] []\(AVOIDANCE\)]!', result)

    def test_extraneous_end_char(self):
        r"""Test that stray '\E's get removed."""

        result = _bre_parse._SearchParser(r'Testing \Eextraneous end char\E!').parse()
        self.assertEqual(r'Testing extraneous end char!', result)

    def test_escaped_backrefs(self):
        """Ensure escaped backrefs don't get processed."""

        result = _bre_parse._SearchParser(r'\\cTesting\\C \\lescaped\\L \\Qbackrefs\\E!').parse()
        self.assertEqual(r'\\cTesting\\C \\lescaped\\L \\Qbackrefs\\E!', result)

    def test_escaped_escaped_backrefs(self):
        """Ensure escaping escaped backrefs do get processed."""

        result = _bre_parse._SearchParser(r'Testing escaped escaped \\\Qbackrefs\\\E!').parse()
        self.assertEqual(r'Testing escaped escaped \\backrefs\\\\!', result)

    def test_escaped_escaped_escaped_backrefs(self):
        """Ensure escaping escaped escaped backrefs don't get processed."""

        result = _bre_parse._SearchParser(r'Testing escaped escaped \\\\Qbackrefs\\\\E!').parse()
        self.assertEqual(r'Testing escaped escaped \\\\Qbackrefs\\\\E!', result)

    def test_escaped_escaped_escaped_escaped_backrefs(self):
        """
        Ensure escaping escaped escaped escaped backrefs do get processed.

        This is far enough to prove out that we are handling them well enough.
        """

        result = _bre_parse._SearchParser(r'Testing escaped escaped \\\\\Qbackrefs\\\\\E!').parse()
        self.assertEqual(r'Testing escaped escaped \\\\backrefs\\\\\\\\!', result)

    def test_normal_escaping(self):
        """Normal escaping should be unaltered."""

        result = _bre_parse._SearchParser(r'\n \\n \\\n \\\\n \\\\\n').parse()
        self.assertEqual(r'\n \\n \\\n \\\\n \\\\\n', result)

    def test_normal_escaping2(self):
        """Normal escaping should be unaltered part2."""

        result = _bre_parse._SearchParser(r'\y \\y \\\y \\\\y \\\\\y').parse()
        self.assertEqual(r'\y \\y \\\y \\\\y \\\\\y', result)

    def test_unicode_properties_capital(self):
        """
        Exercising that Unicode properties are built correctly.

        We want to test uppercase and make sure things make sense,
        and then test lower case later.  Not extensive, just making sure its generally working.
        """

        pattern = bre.compile_search(r'EX\p{Lu}MPLE', re.UNICODE)
        m = pattern.match(r'EXÁMPLE')
        self.assertTrue(m is not None)
        m = pattern.match(r'EXáMPLE')
        self.assertTrue(m is None)

    def test_unicode_properties_lower(self):
        """Exercise the Unicode properties for lower case."""

        pattern = bre.compile_search(r'ex\p{Ll}mple', re.UNICODE)
        m = pattern.match('exámple')
        self.assertTrue(m is not None)
        m = pattern.match('exÁmple')
        self.assertTrue(m is None)

    def test_unicode_properties_in_char_group(self):
        """Exercise the Unicode properties inside a character group."""

        pattern = bre.compile_search(r'ex[\p{Ll}\p{Lu}]mple', re.UNICODE)
        m = pattern.match('exámple')
        self.assertTrue(m is not None)
        m = pattern.match('exÁmple')
        self.assertTrue(m is not None)

    def test_unicode_short_properties_letters(self):
        """Exercise the Unicode shortened properties for letters."""

        pattern = bre.compile_search(r'ex\pLmple', re.UNICODE)
        m = pattern.match('exámple')
        self.assertTrue(m is not None)
        m = pattern.match('ex!mple')
        self.assertTrue(m is None)

    def test_unicode_short_properties_in_char_group(self):
        """Exercise the Unicode shortened properties inside a character group."""

        pattern = bre.compile_search(r'ex[\pL]mple', re.UNICODE)
        m = pattern.match('exámple')
        self.assertTrue(m is not None)
        m = pattern.match('ex!mple')
        self.assertTrue(m is None)

    def test_inverse_unicode_short_properties_letters(self):
        """Exercise the inverse Unicode shortened properties for letters."""

        pattern = bre.compile_search(r'ex\PLmple', re.UNICODE)
        m = pattern.match('ex!mple')
        self.assertTrue(m is not None)
        m = pattern.match('exámple')
        self.assertTrue(m is None)

    def test_inverse_unicode_short_properties_in_char_group(self):
        """Exercise the inverse Unicode shortened properties inside a character group."""

        pattern = bre.compile_search(r'ex[\PL]mple', re.UNICODE)
        m = pattern.match('ex!mple')
        self.assertTrue(m is not None)
        m = pattern.match('exÁmple')
        self.assertTrue(m is None)

    def test_unicode_properties_names(self):
        """Test Unicode group friendly names."""

        pattern = bre.compile_search(r'ex[\p{Letter}]mple', re.UNICODE)
        m = pattern.match('exámple')
        self.assertTrue(m is not None)
        m = pattern.match('exÁmple')
        self.assertTrue(m is not None)

    def test_unicode_properties_inverse(self):
        """Exercising inverse Unicode properties."""

        pattern = bre.compile_search(r'\P{Po}', re.UNICODE)
        m = pattern.match(r'·')
        self.assertTrue(m is None)
        m = pattern.match(r'P')
        self.assertTrue(m is not None)

    def test_unicode_properties_inverse_value_inverse(self):
        """Exercising inverse Unicode properties that are using inverse values."""

        pattern = bre.compile_search(r'\P{^Po}', re.UNICODE)
        m = pattern.match(r'·')
        self.assertTrue(m is not None)
        m = pattern.match(r'P')
        self.assertTrue(m is None)

    def test_negated_unicode_properties_inverse(self):
        """Exercising negated inverse Unicode properties."""

        pattern = bre.compile_search(r'[^\P{Po}]', re.UNICODE)
        m = pattern.match(r'·')
        self.assertTrue(m is not None)
        m = pattern.match(r'P')
        self.assertTrue(m is None)

    def test_bytes_property(self):
        r"""Byte patterns should match `\p` references."""

        pattern = bre.compile_search(br'EX\p{Lu}MPLE')
        m = pattern.match(br'EXAMPLE')
        self.assertTrue(m is not None)

    def test_bytes_property_no_value(self):
        """Test when a property returns nothing in byte string."""

        pattern = bre.compile_search(br'EX\p{OtherAlphabetic}MPLE')
        self.assertEqual(pattern.pattern, b'EX[^\x00-\xff]MPLE')

        pattern = bre.compile_search(br'EX\P{OtherAlphabetic}MPLE')
        self.assertEqual(pattern.pattern, b'EX[\x00-\xff]MPLE')

        pattern = bre.compile_search(br'EX[\p{OtherAlphabetic}]MPLE')
        self.assertEqual(pattern.pattern, b'EX(?!)MPLE')

        pattern = bre.compile_search(br'EX[\P{OtherAlphabetic}]MPLE')
        self.assertEqual(pattern.pattern, b'EX[\x00-\xff]MPLE')

        pattern = bre.compile_search(br'EX[^\p{OtherAlphabetic}]MPLE')
        self.assertEqual(pattern.pattern, b'EX[\x00-\xff]MPLE')

        pattern = bre.compile_search(br'EX[^\P{OtherAlphabetic}]MPLE')
        self.assertEqual(pattern.pattern, b'EX[^\x00-\xff]MPLE')

        pattern = bre.compile_search(br'EX[\p{OtherAlphabetic}a]MPLE')
        self.assertEqual(pattern.pattern, b'EX[a]MPLE')

        pattern = bre.compile_search(br'EX[\P{OtherAlphabetic}a]MPLE')
        self.assertEqual(pattern.pattern, b'EX[\x00-\xffa]MPLE')

        pattern = bre.compile_search(br'EX[^\p{OtherAlphabetic}a]MPLE')
        self.assertEqual(pattern.pattern, b'EX[^a]MPLE')

        pattern = bre.compile_search(br'EX[^\P{OtherAlphabetic}a]MPLE')
        self.assertEqual(pattern.pattern, b'EX[^\x00-\xffa]MPLE')

    def test_unicode_and_verbose_flag(self):
        """Test that `VERBOSE` and `UNICODE` together come through."""

        pattern = bre.compile_search(r'Some pattern', flags=bre.VERBOSE | bre.UNICODE)
        self.assertTrue(pattern.flags & bre.UNICODE and pattern.flags & bre.VERBOSE)

    def test_ignore_verbose_string(self):
        """Test verbose string flag `(?x)` in character set."""

        pattern = bre.compile_search(
            r'''
            This is not a # \Qcomment\E
            This is not a \# \Qcomment\E
            This is not a [#\ (?x)] \Qcomment\E
            This is not a [\#] \Qcomment\E
            This\ is\ not a # \Qcomment\E
            '''
        )

        self.assertEqual(
            pattern.pattern,
            r'''
            This is not a # comment
            This is not a \# comment
            This is not a [#\ (?x)] comment
            This is not a [\#] comment
            This\ is\ not a # comment
            '''
        )

    def test_verbose_string_in_quote(self):
        """Test verbose string flag `(?x)` in quote."""

        pattern = bre.compile_search(
            r'''
            This is not a # \Qcomment(?x)\E
            This is not a \# \Qcomment\E
            This is not a [#\ ] \Qcomment\E
            This is not a [\#] \Qcomment\E
            This\ is\ not a # \Qcomment\E
            '''
        )

        self.assertEqual(
            pattern.pattern,
            r'''
            This is not a # comment\(\?x\)
            This is not a \# comment
            This is not a [#\ ] comment
            This is not a [\#] comment
            This\ is\ not a # comment
            '''
        )

    def test_unicode_string_flag(self):
        """Test finding Unicode/ASCII string flag."""

        template = _bre_parse._SearchParser(r'(?ia)Testing for ASCII flag.', False, None)
        template.parse()
        self.assertFalse(template.unicode)

    def test_unicode_string_flag_in_group(self):
        """Test ignoring Unicode/ASCII string flag in group."""

        template = _bre_parse._SearchParser(r'Testing for [(?ia)] ASCII flag.', False, None)
        template.parse()
        self.assertTrue(template.unicode)

    def test_unicode_string_flag_escaped(self):
        """Test ignoring Unicode/ASCII string flag in group."""

        template = _bre_parse._SearchParser(r'\(?ia)Testing for ASCII flag.', False, None)
        template.parse()
        self.assertTrue(template.unicode)

    def test_unicode_string_flag_unescaped(self):
        """Test unescaped Unicode string flag."""

        template = _bre_parse._SearchParser(r'\\(?ia)Testing for ASCII flag.', False, None)
        with pytest.raises(PatternError):
            template.parse()

    def test_unicode_string_flag_escaped_deep(self):
        """Test deep escaped Unicode flag."""

        template = _bre_parse._SearchParser(r'\\\(?ia)Testing for ASCII flag.', False, None)
        template.parse()
        self.assertTrue(template.unicode)

    def test_verbose_comment_no_nl(self):
        """Test verbose comment with no newline."""

        pattern = bre.compile_search(
            '(?x)This is a # comment with no new line'
        )

        self.assertEqual(
            pattern.pattern,
            '(?x)This is a # comment with no new line'
        )

    def test_other_backrefs(self):
        """Test that other backrefs make it through."""

        pattern = bre.compile_search(
            r'''(?x)
            This \bis a # \Qcomment\E
            This is\w+ not a \# \Qcomment\E
            '''
        )

        self.assertEqual(
            pattern.pattern,
            r'''(?x)
            This \bis a # comment
            This is\w+ not a \# comment
            '''
        )

    def test_re_pattern_input(self):
        """Test that search pattern input can be a compiled re pattern."""

        pattern1 = re.compile("(test)")
        pattern2 = bre.compile_search(pattern1)
        m = pattern2.match('test')
        self.assertTrue(m is not None)

    def test_emoji_property(self):
        """Test new emoji properties."""

        self.assertEqual(len(bre.findall(r'\p{emoji}', '\U0001F600 test \U0001F600')), 2)


@unittest.skipUnless(PY316_PLUS, "Python 3.16+ required for set operations")
class TestSetOperations(unittest.TestCase):
    """Test POSIX and Unicode classes within Python 3.16+ character sets that support set operations."""

    LOWER = frozenset('abcdefghijklmnopqrstuvwxyz')
    UPPER = frozenset('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
    DIGIT = frozenset('0123456789')

    @staticmethod
    def matches(pattern, chars=None, flags=0):
        """Get the characters (or bytes) that the pattern matches."""

        p = bre.compile(pattern, flags)
        if isinstance(pattern, bytes):
            return frozenset(c for c in range(256) if p.fullmatch(bytes([c])))
        if chars is None:
            chars = [chr(c) for c in range(0x80)]
        return frozenset(c for c in chars if p.fullmatch(c))

    def test_matches_re(self):
        """Properties that `re` supports with the same definitions should match the same characters."""

        chars = [chr(c) for c in [*range(0x250), 0x391, 0x3B1, 0x660, 0x669, 0x2160, 0x4E00, 0xFF21, 0x1D400]]
        patterns = [
            r'[\p{Lu}--[A-C]]', r'[\p{Lu}--A-C]', r'[a-z--\p{lower}x]', r'[\p{L}--\p{lower}]',
            r'[\p{L}&&\p{lower}]', r'[\p{Lu}||\p{Nd}]', r'[\p{Lu}--Z]', r'[a-z--[\p{lower}]]',
            r'[^\p{L}--\p{Lu}]', r'[^\P{Lu}]', r'[\P{L}--[\x00-\x1f]]', r'[\p{Lu}-]', r'[-\p{Lu}]',
            r'[a---\p{Lu}]', r'[a--\p{Lu}-]', r'[\x00-\x7f--[]\p{lower}]]', r'[\p{Lu}&&[^A-E]]',
            r'[\p{L}--[\p{Lu}--[A-C]]]', r'[\x41-\x43--\p{Lu}]', r'[\u0391-\u03a9--\p{Lu}]',
            r'[\101-\103--\p{Lu}]', r'[\N{GREEK CAPITAL LETTER ALPHA}--\p{Lu}]', r'[\p{Nd}&&\d]',
            r'[\w--\p{L}]', r'[\p{Lu}&&&]', r'[\p{Lu}|||]', r'[&&\p{Lu}]', r'[]\p{Lu}]', r'[^]\p{Lu}]',
            r'[\p{Lu}^]', r'[\p{gc=Lu}||\p{digit}]', r'[\p{upper}--\p{Lu}]', r'[\p{blank}||\p{cntrl}]',
            r'[\p{L}--\p{lower}--\p{Lu}]', r'[\p{L}&&\p{lower}||\p{Nd}]'
        ]
        for pattern in patterns:
            r = re.compile(pattern)
            expected = frozenset(c for c in chars if r.fullmatch(c))
            self.assertEqual(self.matches(pattern, chars), expected, pattern)

    def test_range_with_property(self):
        """A range cannot start or end with a POSIX or Unicode class, matching `re`."""

        for pattern in (
            r'[\p{Lu}-z]', r'[z-\p{Lu}]', r'[a-\P{Lu}]', r'[\p{Lu}-\p{Nd}]', r'[--\p{Lu}]',
            r'[\p{Lu}--\p{Lu}-z]', r'[[:upper:]-z]', r'[z-[:upper:]]', r'[[:upper:]-[:digit:]]',
            r'[\p{Lu}-[:digit:]]', rb'[\p{Lu}-z]', rb'[[:upper:]-z]'
        ):
            with pytest.raises(PatternError, match='bad character range'):
                bre.compile(pattern)

    def test_hyphen_next_to_property(self):
        """A `-` next to a POSIX or Unicode class that does not form a range is a literal."""

        for pattern in (r'[\p{Lu}-]', r'[-\p{Lu}]', r'[[:upper:]-]', r'[-[:upper:]]', r'[\-\p{Lu}]', r'[\Q-\E\p{Lu}]'):
            self.assertEqual(self.matches(pattern), self.UPPER | {'-'}, pattern)

    def test_posix_operations(self):
        """POSIX classes are members of the operand they are in."""

        self.assertEqual(self.matches(r'[a-z--[:lower:]]'), frozenset())
        self.assertEqual(self.matches(r'[[:upper:]--[A-Y]]'), {'Z'})
        self.assertEqual(self.matches(r'[[:upper:]--Z]'), self.UPPER - {'Z'})
        self.assertEqual(self.matches(r'[[:alpha:]&&[:upper:]]'), self.UPPER)
        self.assertEqual(self.matches(r'[[:upper:]||[:digit:]]'), self.UPPER | self.DIGIT)
        self.assertEqual(self.matches(r'[a-z--[[:lower:]--[a-c]]]'), set('abc'))
        self.assertEqual(self.matches(r'[a-z--[:^lower:]]'), self.LOWER)

    def test_not_posix_nested_set(self):
        """A nested set that looks like the start of a POSIX class but is not one is still a nested set."""

        self.assertEqual(self.matches(r'[a-z--[:lower]]'), self.LOWER - set('elorw'))

    def test_nested_set_with_trailing_member(self):
        """A nested set must be the entire operand."""

        with pytest.raises(PatternError, match='Unsupported nested set operand'):
            bre.compile(r'[a-z--[b]\p{Lu}]')

        with pytest.raises(PatternError, match='Unsupported nested set operand'):
            bre.compile(r'[\p{L}--[a]-b]')

    def test_unterminated(self):
        """An unterminated set is an error, even after an operator, as `]` is a literal at the start of an operand."""

        for pattern in (r'[a-z--\p{Lu}', r'[\p{L}--]', r'[[:space:]--]', r'[\p{Lu}&&[A-C]'):
            with pytest.raises(PatternError, match='unterminated character set'):
                bre.compile(pattern)

    def test_bytes_empty_operands(self):
        """Operands whose properties match nothing in a byte string still take part in the set operation."""

        self.assertEqual(self.matches(rb'[\p{Han}--a]'), frozenset())
        self.assertEqual(self.matches(rb'[a-c--\p{Han}]'), set(b'abc'))
        self.assertEqual(self.matches(rb'[a-c&&\p{Han}]'), frozenset())
        self.assertEqual(self.matches(rb'[\p{Han}||a]'), set(b'a'))
        self.assertEqual(self.matches(rb'[\p{Han}&&a]'), frozenset())
        self.assertEqual(self.matches(rb'[a-c--[\p{Han}]]'), set(b'abc'))
        self.assertEqual(self.matches(rb'[a-c--[^\p{Han}]]'), frozenset())
        self.assertEqual(self.matches(rb'[^\p{Han}--a]'), frozenset(range(256)))
        self.assertEqual(self.matches(rb'[\p{Han}\p{Lu}--A]'), set(b'BCDEFGHIJKLMNOPQRSTUVWXYZ'))
        self.assertEqual(self.matches(rb'[\N{CJK UNIFIED IDEOGRAPH-4E00}--a]'), frozenset())

    def test_bytes_empty_set(self):
        """A set that matches nothing keeps the same form as older Python versions."""

        self.assertEqual(bre.compile_search(rb'[\p{Han}]').pattern, b'(?!)')
        self.assertEqual(bre.compile_search(rb'[^\p{Han}]').pattern, b'[\x00-\xff]')

    def test_bytes_empty_property_before_special(self):
        """A `^` or `[` after properties that match nothing is a literal."""

        self.assertEqual(self.matches(rb'[\p{Han}^a]'), set(b'^a'))
        self.assertEqual(self.matches(rb'[\p{Han}[a]'), set(b'[a'))
        self.assertEqual(self.matches(rb'[a--\p{Han}[b]'), set(b'a'))

    def test_bytes_named_unicode_range(self):
        """Ranges with named characters beyond the byte range work within set operations."""

        big = rb'\N{CJK UNIFIED IDEOGRAPH-4E00}'
        big2 = rb'\N{CJK UNIFIED IDEOGRAPH-4E01}'

        self.assertEqual(self.matches(b'[x-' + big + b']'), frozenset(range(ord('x'), 256)))
        self.assertEqual(self.matches(b'[x-' + big + b'--y]'), frozenset(range(ord('x'), 256)) - {ord('y')})
        self.assertEqual(self.matches(b'[a-z&&x-' + big + b']'), set(b'xyz'))
        self.assertEqual(self.matches(b'[a-c||[x-' + big + b']]'), set(b'abc') | frozenset(range(ord('x'), 256)))
        self.assertEqual(self.matches(b'[' + big + b'-' + big2 + b'||a]'), set(b'a'))
        self.assertEqual(self.matches(b'[a-c--' + big + b'-' + big2 + b']'), set(b'abc'))
        for pattern in (b'[' + big + b'-x]', b'[' + big2 + b'-' + big + b']', b'[a--' + big2 + b'-' + big + b']'):
            with pytest.raises(PatternError, match='bad character range'):
                bre.compile(pattern)

    def test_members_around_removed_members(self):
        """Members next to each other only because what is between them was removed are still separate members."""

        ascii_chars = [chr(c) for c in range(0x80)]
        for pattern, expected in (
            # Not a set operator
            (r'[x&\P{ASCII}&a]', '&ax'),
            (r'[x|\P{ASCII}|a]', 'ax|'),
            (r'[x~\P{ASCII}~a]', 'ax~'),
            (r'[b--x&\P{ASCII}&b]', ''),
            (r'[a|\P{ASCII}]', 'a|'),
            (r'[a|\P{ASCII}--a]', '|'),
            (r'[\\|\P{ASCII}--a]', '\\|'),
            (r'[a-c-\P{ASCII}--a]', '-bc'),
            (r'[ab&\P{ASCII}&&b&]', '&b'),
            # Not a range
            (r'[\P{ASCII}a-]', '-a'),
            (r'[\P{ASCII}a---]', 'a'),
            # Not a different octal escape
            (r'[\10\P{ASCII}1]', '\x081'),
            (r'[\10\p{Nd}]', '\x080123456789'),
            (r'[\0-\7\p{Nd}]', '\0\1\2\3\4\5\6\x070123456789'),
            (r'[\10\p{Nd}--1]', '\x08023456789'),
        ):
            for flags in (0, re.IGNORECASE):
                self.assertEqual(self.matches(pattern, flags=flags) & set(ascii_chars), set(expected) | (
                    {c.swapcase() for c in expected} if flags else set()
                ), (pattern, flags))

        for pattern, expected in (
            (rb'[x&\p{Han}&a]', b'&ax'),
            (rb'[a&\p{Han}&&&]', b'&'),
            (rb'[x&\N{SNOWMAN}-\N{SNOWFLAKE}&a]', b'&ax'),
            (rb'[a\N{SNOWMAN}-\N{SNOWFLAKE}-Z]', b'-Za'),
        ):
            self.assertEqual(self.matches(pattern), set(expected), pattern)

    def test_negated_properties_in_operations(self):
        """Negated properties in set operations should not match the other case of characters in the property."""

        cases = [
            (r'[\P{Lu}--x]', re.IGNORECASE, 'Aa1x', ['1']),
            (r'[a--\P{Lu}]', re.IGNORECASE, 'Aa1x', ['A', 'a']),
            (r'[\d||\P{Lu}]', re.IGNORECASE, 'Aa1x', ['1']),
            (r'[x\P{Lu}&&[a-z]]', re.IGNORECASE, 'Aa1x', ['x']),
            (r'[^\P{Lu}--x]', re.IGNORECASE, 'Aa1x', ['A', 'a', 'x']),
            (r'[a--[\P{Lu}x]]', re.IGNORECASE, 'Aa1x', ['A', 'a']),
            (r'[a--[^\P{Lu}]]', re.IGNORECASE, 'Aa1x', []),
            (r'[\P{Lu}--1&&\d]', re.IGNORECASE, 'Aa12x', ['2']),
            (r'[\P{Lu}\P{Ll}--1]', re.IGNORECASE, 'Aa12', ['2']),
            (r'[a--[\P{Lu}\P{Ll}]]', re.IGNORECASE, 'Aa', ['A', 'a']),
            (r'[a--[:^upper:]]', re.IGNORECASE, 'Aa', ['A', 'a']),
            # A `^` at the start of an operand is a literal, even when the operand becomes a nested set.
            (r'[a--^\P{Lu}]', re.IGNORECASE, '^Aa', ['A', 'a']),
            (r'[a--^\P{Lu}]', 0, '^Aa', []),
            (r'[\P{Lu}--x]', 0, 'Aa1x', ['a', '1']),
        ]
        for pattern, flags, chars, expected in cases:
            p = bre.compile(pattern, flags)
            self.assertEqual([c for c in chars if p.fullmatch(c)], expected, pattern)


class TestNativeFlag(unittest.TestCase):
    """Test the `NATIVE` flag, which has no effect before Python 3.16."""

    def test_flag_not_passed_to_re(self):
        """The `NATIVE` flag is only for Backrefs."""

        self.assertEqual(bre.compile(r'\p{Lu}', bre.NATIVE).flags & bre.NATIVE, 0)
        self.assertEqual(bre.compile_search(r'\p{Lu}', bre.NATIVE | re.I).flags & bre.NATIVE, 0)
        self.assertTrue(bre.search(r'\p{Lu}', 'aB', bre.NATIVE) is not None)
        self.assertTrue(bre.match(r'\p{Lu}', 'Ba', bre.NATIVE) is not None)
        self.assertTrue(bre.fullmatch(r'\p{Lu}', 'B', bre.NATIVE) is not None)
        self.assertEqual(bre.findall(r'\p{Lu}', 'aBcD', bre.NATIVE), ['B', 'D'])
        self.assertEqual([m.group(0) for m in bre.finditer(r'\p{Lu}', 'aBcD', bre.NATIVE)], ['B', 'D'])
        self.assertEqual(bre.split(r'\p{Nd}', 'a1b2c', flags=bre.NATIVE), ['a', 'b', 'c'])
        self.assertEqual(bre.sub(r'\p{Lu}', '_', 'aBcD', flags=bre.NATIVE), 'a_c_')

    @unittest.skipIf(PY316_PLUS, "Python 3.16+ handles properties natively with NATIVE")
    def test_no_effect_before_316(self):
        """Before Python 3.16, Re has no Unicode properties, so `NATIVE` changes nothing."""

        for pattern in (r'\p{Lu}', r'\P{Alphabetic}', r'[[:alpha:]]'):
            self.assertEqual(
                bre.compile_search(pattern, bre.NATIVE).pattern,
                bre.compile_search(pattern).pattern,
                pattern
            )


@unittest.skipUnless(PY316_PLUS, "Python 3.16+ required for native Unicode properties")
class TestNativeProperties(unittest.TestCase):
    r"""Test that Python 3.16+ Re handles all Unicode properties (`\p{...}`) with the `NATIVE` flag."""

    def native(self, pattern, flags=0):
        """Get the pattern Re receives with the `NATIVE` flag, without compiling it, as Re may reject it."""

        return bre._apply_search_backrefs(pattern, flags | bre.NATIVE)

    def test_not_without_flag(self):
        """Without the `NATIVE` flag, Backrefs handles every property as before."""

        for pattern in (r'\p{Lu}', r'\p{Any}', r'\p{Alphabetic}', r'\p{Latin}'):
            self.assertNotIn(r'\p', bre.compile_search(pattern).pattern, pattern)

    def test_syntax(self):
        """Only the syntax Re doesn't accept is converted, and names Backrefs recognizes that Re spells differently."""

        for pattern, expected in (
            # General Category
            (r'\p{Uppercase_Letter}', r'\p{Lu}'),
            (r'\p{upper case letter}', r'\p{Lu}'),
            (r'\p{Lu}', r'\p{Lu}'),
            (r'\pL', r'\p{L}'),
            (r'\PL', r'\P{L}'),
            (r'\p{^Lu}', r'\P{Lu}'),
            (r'\P{^Lu}', r'\p{Lu}'),
            (r'\p{gc:Lu}', r'\p{Lu}'),
            (r'\p{General_Category: Uppercase_Letter}', r'\p{Lu}'),
            (r'\p{^gc=L}', r'\P{L}'),
            (r'\p{IsLu}', r'\p{Lu}'),
            (r'\p{digit}', r'\p{Nd}'),
            (r'\p{Lowercase_Letter}', r'\p{Ll}'),
            # Binary properties
            (r'\p{Alpha}', r'\p{Alphabetic}'),
            (r'\p{Alpha=No}', r'\P{Alphabetic}'),
            (r'\p{IsAlpha=Yes}', r'\p{Alphabetic}'),
            (r'\p{WSpace}', r'\p{White_Space}'),
            (r'\p{ASCII=No}', r'\P{ASCII}'),
            (r'\p{Any}', r'\p{Any}'),
            # Names left as written
            (r'\p{word}', r'\p{word}'),
            (r'\p{Numeric}', r'\p{Numeric}'),
            (r'\p{IsNumeric}', r'\p{Numeric}'),
            (r'\p{Printable}', r'\p{Printable}'),
            (r'\p{Printable=No}', r'\P{Printable}'),
            (r'\p{Script:Latin}', r'\p{Script=Latin}'),
            (r'\p{^Latin}', r'\P{Latin}'),
            # In character sets
            (r'[a\p{Lu}--[\P{Nd}]]', r'[a\p{Lu}--[\P{Nd}]]'),
        ):
            self.assertEqual(self.native(pattern), expected, pattern)

        # A POSIX class in the same set is still expanded by Backrefs.
        self.assertTrue(self.native(r'[[:upper:]x\p{Lu}]').endswith(r'x\p{Lu}]'))
        self.assertNotIn('[:upper:]', self.native(r'[[:upper:]x\p{Lu}]'))

    def test_re_handles_properties(self):
        """Re handles properties with its own rules, and reports any it doesn't support."""

        self.assertTrue(bre.fullmatch(r'\p{Numeric}', chr(0x216B), bre.NATIVE) is not None)
        self.assertTrue(bre.fullmatch(r'\p{Lu}', 'a', re.IGNORECASE | bre.NATIVE) is None)
        self.assertTrue(bre.fullmatch(r'\p{L}', 'é', re.ASCII | bre.NATIVE) is not None)

        for pattern in (r'\p{Latin}', r'\p{InBasicLatin}', r'\p{Bogus}', r'\p1', rb'\p{L}', rb'[\p{L}]'):
            with pytest.raises(re.error):
                bre.compile(pattern, bre.NATIVE)

        # A range with a property is still an error.
        with pytest.raises(PatternError, match='bad character range'):
            bre.compile(r'[a-\p{Lu}]', bre.NATIVE)

    def test_backrefs_syntax_unchanged(self):
        r"""POSIX classes and `\X` are still handled by Backrefs, with its rules."""

        self.assertTrue(bre.fullmatch(r'[[:upper:]]', 'a', re.IGNORECASE | bre.NATIVE) is not None)
        self.assertTrue(bre.fullmatch(r'[[:alpha:]]', 'é', re.ASCII | bre.NATIVE) is None)
        self.assertTrue(bre.fullmatch(rb'[[:alpha:]]', b'a', bre.NATIVE) is not None)
        self.assertEqual(
            bre.compile_search(r'\X', bre.NATIVE).pattern,
            bre.compile_search(r'\X').pattern
        )


class TestReplaceTemplate(unittest.TestCase):
    """Test replace template."""

    def test_format_existing_group_no_match(self):
        """Test format replacement with existing group with no match."""

        self.assertEqual(bre.compile(r'(test)|(what)').subf(R'{1}{2}', 'test'), 'test')

    def test_existing_group_no_match(self):
        """Test existing group with no match."""

        self.assertEqual(bre.compile(r'(test)|(what)').sub(r'\2', 'test'), '')

    def test_hash(self):
        """Test hashing of replace."""

        p1 = bre.compile('(test)')
        p2 = bre.compile('(test)')
        p3 = bre.compile(b'(test)')
        r1 = p1.compile(r'\1')
        r2 = p1.compile(r'\1')
        r3 = p2.compile(r'\1')
        r4 = p2.compile(r'\1', bre.FORMAT)
        r5 = p3.compile(br'\1')

        self.assertTrue(r1 == r2)
        self.assertTrue(r2 == r3)
        self.assertTrue(r1 != r4)
        self.assertTrue(r1 != r5)

        r6 = copy.copy(r1)
        self.assertTrue(r1 == r6)
        self.assertTrue(r6 in {r1})

    def test_format_failures(self):
        """Test format parsing failures."""

        with pytest.raises(_constants.error):
            bre.subf('test', r'{1.}', 'test', bre.FORMAT)

        with pytest.raises(IndexError):
            bre.subf('test', r'{a.}', 'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf('test', r'{1[}', 'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf('test', r'{a[}', 'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf('test', r'test } test', 'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf('test', r'test {test', 'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf('test', r'test { test', 'test', bre.FORMAT)

        with pytest.raises(_constants.error):
            bre.subf(b'test', br'{1.}', b'test', bre.FORMAT)

        with pytest.raises(IndexError):
            bre.subf(b'test', br'{a.}', b'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf(b'test', br'{1[}', b'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf(b'test', br'{a[}', b'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf(b'test', br'test } test', b'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf(b'test', br'test {test', b'test', bre.FORMAT)

        with pytest.raises(PatternError):
            bre.subf(b'test', br'test { test', b'test', bre.FORMAT)

        with pytest.raises(TypeError):
            bre.subf(b'test', br'{[test]}', b'test', bre.FORMAT)

    def test_format_ascii_align(self):
        """Test format ASCII."""

        self.assertEqual(bre.subf('test', r'{0!a:|^8}', 'test'), "|'test'|")

    def test_format_conversions(self):
        """Test string format conversion paths."""

        self.assertTrue(bre.subf('test', r'{0.index}', 'test').startswith(('<built-in method', '<bound method')))
        self.assertEqual(bre.subf('test', r'{0.__class__.__name__}', 'test'), 'str')
        self.assertTrue(bre.subf('test', r'{0.index!s}', 'test').startswith(('<built-in method', '<bound method')))
        self.assertEqual(bre.subf('test', r'{0.__class__.__name__!s}', 'test'), 'str')
        self.assertTrue(bre.subf('test', r'{0.index!a}', 'test').startswith(('<built-in method', '<bound method')))

        self.assertTrue(bre.subf(b'test', br'{0.index}', b'test').startswith((b'<built-in method', b'<bound method')))
        self.assertEqual(bre.subf(b'test', br'{0.__class__.__name__}', b'test'), b'bytes')
        self.assertTrue(bre.subf(b'test', br'{0.index!s}', b'test').startswith((b'<built-in method', b'<bound method')))
        self.assertEqual(bre.subf(b'test', br'{0.__class__.__name__!s}', b'test'), b'bytes')
        self.assertTrue(bre.subf('test', r'{0.index!a}', 'test').startswith(('<built-in method', '<bound method')))

    def test_incompatible_strings(self):
        """Test incompatible string types."""

        with pytest.raises(TypeError):
            bre.compile('test').compile(b'test')

        p1 = bre.compile('test')
        repl = bre.compile(b'test').compile(b'other')
        m = p1.match('test')
        with pytest.raises(TypeError):
            repl(m)

    def test_named_unicode_failures(self):
        """Test named Unicode failures."""

        with pytest.raises(PatternError):
            bre.sub('test', r'\N', 'test')

        with pytest.raises(PatternError):
            bre.sub('test', r'\Na', 'test')

        with pytest.raises(PatternError):
            bre.sub('test', r'\N{A.', 'test')

        with pytest.raises(PatternError):
            bre.sub('test', r'\N{A', 'test')

    def test_named_sequence(self):
        """Test that a named character sequence is not accepted as a character name."""

        # `KEYCAP NUMBER SIGN` names the sequence `#\uFE0F\u20E3`, not a character.
        with pytest.raises(PatternError):
            bre.sub('test', r'\N{KEYCAP NUMBER SIGN}', 'test')

        with pytest.raises(PatternError):
            bre.sub('test', r'\c\N{KEYCAP NUMBER SIGN}', 'test')

        with pytest.raises(PatternError):
            bre.subf('test', r'{}\N{KEYCAP NUMBER SIGN}', 'test')

        with pytest.raises(PatternError):
            bre.subf('test', r'{:\N{KEYCAP NUMBER SIGN}<5}', 'test')

    def test_group_failures(self):
        """Test group failures."""

        with pytest.raises(PatternError):
            bre.sub('test', r'\g', 'test')

        with pytest.raises(PatternError):
            bre.sub('test', r'\ga', 'test')

        with pytest.raises(PatternError):
            bre.sub('test', r'\g<.', 'test')

        with pytest.raises(PatternError):
            bre.sub('test', r'\g<a.', 'test')

        with pytest.raises(PatternError):
            bre.sub('test', r'\g<3', 'test')

    def test_double_digit_group(self):
        """Test double digit group."""

        self.assertEqual(
            bre.sub('(t)(e)(s)(t)(i)(n)(g)( )(g)(r)(o)(u)(p)', r'\c\10', 'testing group'),
            'R'
        )

    def test_expand_with_none(self):
        """Test none in expand."""

        with pytest.raises(ValueError):
            bre.expand(None, "")

    def test_unicode_narrow_value(self):
        """Test Unicode narrow value."""

        pattern = re.compile(r"(some)(.+?)(pattern)(!)")
        expand = bre.compile_replace(pattern, r'\u005cg')
        results = expand(pattern.match('some test pattern!'))
        self.assertEqual(r'\g', results)

    def test_unexpected_end(self):
        """Test cases where there is an unexpected end to the replace string."""

        pattern = re.compile(r"(some)(.+?)(pattern)(!)")
        with pytest.raises(_constants.error):
            _bre_parse._ReplaceParser(pattern, '\\1\\l\\').parse()

        with pytest.raises(_constants.error):
            _bre_parse._ReplaceParser(pattern, '\\1\\L\\').parse()

        with pytest.raises(_constants.error):
            _bre_parse._ReplaceParser(pattern, '\\1\\').parse()

    def test_line_break(self):
        r"""Test line break \R."""

        self.assertEqual(
            bre.sub(r"\R", ' ', 'line\r\nline\nline\r'),
            'line line line '
        )

    def test_bytes_line_break(self):
        r"""Test bytes line break \R."""

        self.assertEqual(
            bre.sub(br"\R", b' ', b'line\r\nline\nline\r'),
            b'line line line '
        )

    def test_line_break_in_group(self):
        """Test that line break in group matches a normal R."""

        with pytest.raises(_constants.error):
            bre.sub(r"[\R]", 'l', 'Rine\r\nRine\nRine\r')

    def test_horizontal_ws(self):
        """Test horizontal whitespace."""

        self.assertEqual(
            bre.sub(r'\p{Horiz_Space}*', '', '    \t\ttest    \t'),
            'test'
        )

    def test_horizontal_ws_in_group(self):
        """Test horizontal whitespace."""

        self.assertEqual(
            bre.sub(r'[\p{Horiz_Space}t]*', '', '    \t\ttest    \t'),
            'es'
        )

    def test_horizontal_ws_in_inverse_group(self):
        """Test horizontal whitespace."""

        self.assertEqual(
            bre.sub(r'[^\p{Horiz_Space}t]*', '', '    \t\ttest    \t'),
            '    \t\ttt    \t'
        )

    def test_horizontal_ws_bytes(self):
        """Test horizontal whitespace as byte string."""

        self.assertEqual(
            bre.sub(br'\p{Horiz_Space}*', b'', b'    \t\ttest    \t'),
            b'test'
        )

    def test_grapheme_cluster(self):
        """Test simple grapheme cluster."""

        self.assertEqual(
            bre.compile(r'\X').pattern,
            bre.compile(r'(?:\PM\pM*(?!\pM))').pattern
        )

        self.assertEqual(bre.match(r"\X", "\xE0").span(), (0, 1))
        self.assertEqual(bre.match(r"\X", "a\u0300").span(), (0, 2))

        self.assertEqual(
            bre.findall(r"\X", "a\xE0a\u0300e\xE9e\u0301"),
            ['a', '\xe0', 'a\u0300', 'e', '\xe9', 'e\u0301']
        )
        self.assertEqual(
            bre.findall(r"\X{3}", "a\xE0a\u0300e\xE9e\u0301"),
            ['a\xe0a\u0300', 'e\xe9e\u0301']
        )
        # `self.assertEqual(regex.findall(r"\X", "\r\r\n\u0301A\u0301"), ['\r', '\r\n', '\u0301', 'A\u0301'])`
        self.assertEqual(bre.search(r'\X$', 'ab\u2103').group(), '\u2103')

    def test_replace_unicode_name_ascii_range(self):
        """Test replacing Unicode names in the ASCII range."""

        pattern = re.compile(r"(some)(.+?)(pattern)(!)")
        expand = bre.compile_replace(
            pattern,
            r'\1 \N{Latin small letter a}\l\N{Latin Capital Letter A} and '
            r'\LSPAN \N{Latin Capital Letter A}\E and Escaped \\N{Latin Capital Letter A}\E \3'
        )
        results = expand(pattern.match('some test pattern!'))

        self.assertEqual(
            'some aa and span a and Escaped \\N{Latin Capital Letter A} pattern',
            results
        )

    def test_replace_unicode_name(self):
        """Test replacing Unicode names."""

        pattern = re.compile(r"(some)(.+?)(pattern)(!)")
        expand = bre.compile_replace(
            pattern,
            r'\1 \N{Black club suit}\l\N{Greek Capital Letter omega} and '
            r'\LSPAN \N{Greek Capital Letter omega}\E and Escaped \\N{Greek Capital Letter omega}\E \3'
        )
        results = expand(pattern.match('some test pattern!'))

        self.assertEqual(
            'some \u2663\u03c9 and span \u03c9 and Escaped \\N{Greek Capital Letter omega} pattern',
            results
        )

    def test_format_replace_unicode_name(self):
        """Test replacing format Unicode names."""

        pattern = re.compile(r"(some)(.+?)(pattern)(!)")
        expandf = bre.compile_replace(
            pattern,
            r'{1} \N{Black club suit}\l\N{Greek Capital Letter omega} and '
            r'\LSPAN \N{Greek Capital Letter omega}\E and Escaped \\N{{Greek Capital Letter omega}}\E {3}',
            bre.FORMAT
        )
        results = expandf(pattern.match('some test pattern!'))

        self.assertEqual(
            'some \u2663\u03c9 and span \u03c9 and Escaped \\N{Greek Capital Letter omega} pattern',
            results
        )

    def test_get_replace_template_string(self):
        """Test retrieval of the replace template original string."""

        pattern = re.compile(r"(some)(.+?)(pattern)(!)")
        template = _bre_parse._ReplaceParser(pattern, r'\c\1\2\C\3\E\4')
        template.parse()

        self.assertEqual(r'\c\1\2\C\3\E\4', template.get_base_template())

    def test_uppercase(self):
        """Test uppercase."""

        text = "This is a test for uppercase!"
        pattern = re.compile(r"(.+?)(uppercase)(!)")
        expand = bre.compile_replace(pattern, r'\1\c\2\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for Uppercase!', results)

    def test_lowercase(self):
        """Test lowercase."""

        text = "This is a test for LOWERCASE!"
        pattern = re.compile(r"(.+?)(LOWERCASE)(!)")
        expand = bre.compile_replace(pattern, r'\1\l\2\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for lOWERCASE!', results)

    def test_span_uppercase(self):
        """Test span uppercase."""

        text = "This is a test for uppercase!"
        pattern = re.compile(r"(.+?)(uppercase)(!)")
        expand = bre.compile_replace(pattern, r'\1\C\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for UPPERCASE!', results)

    def test_span_lowercase(self):
        """Test span lowercase."""

        text = "This is a test for LOWERCASE!"
        pattern = re.compile(r"(.+?)(LOWERCASE)(!)")
        expand = bre.compile_replace(pattern, r'\1\L\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for lowercase!', results)

    def test_single_stacked_case(self):
        """Test stacked casing of non-spans."""

        text = "This is a test for stacking!"
        pattern = re.compile(r"(.+?)(stacking)(!)")
        expand = bre.compile_replace(pattern, r'\1\c\l\2\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for stacking!', results)

    def test_span_stacked_case(self):
        """Test stacked casing of non-spans in and out of a span."""

        text = "This is a test for STACKING!"
        pattern = re.compile(r"(.+?)(STACKING)(!)")
        expand = bre.compile_replace(pattern, r'\1\c\L\l\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for stacking!', results)

    def test_single_case_followed_by_bslash(self):
        """Test single backslash following a single case reference."""

        text = "This is a test!"
        pattern = re.compile(r"(.+?)(test)(!)")
        expand = bre.compile_replace(pattern, r'\1\c\\\2\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a \\test!', results)

    def test_span_case_followed_by_bslash(self):
        """Test single backslash following a span case reference."""

        text = "This is a test!"
        pattern = re.compile(r"(.+?)(test)(!)")
        expand = bre.compile_replace(pattern, r'\1\C\\\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a \\TEST!', results)

    def test_single_span_stacked_literal(self):
        """Test single backslash before a single case reference before a literal."""

        text = "This is a test!"
        pattern = re.compile(r"(.+?)(test)(!)")
        expand = bre.compile_replace(pattern, r'Test \l\Cstacked\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('Test STACKED!', results)

    def test_extraneous_end_char(self):
        """Test for extraneous end characters."""

        text = "This is a test for extraneous \\E chars!"
        pattern = re.compile(r"(.+?)(extraneous)(.+)")
        expand = bre.compile_replace(pattern, r'\1\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for extraneous \\E chars!', results)

    def test_normal_backrefs(self):
        """Test for normal backrefs."""

        text = "This is a test for normal backrefs!"
        pattern = re.compile(r"(.+?)(normal)(.+)")
        expand = bre.compile_replace(pattern, '\\1\\2\t\\3 \u0067\147\v\f\n')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for normal\t backrefs! gg\v\f\n', results)

    def test_span_case_no_end(self):
        r"""Test case where no \E is defined."""

        text = "This is a test for uppercase with no end!"
        pattern = re.compile(r"(.+?)(uppercase)(.+)")
        expand = bre.compile_replace(pattern, r'\1\C\2\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a test for UPPERCASE WITH NO END!', results)

    def test_span_upper_after_upper(self):
        """Test uppercase followed by uppercase span."""

        text = "This is a complex uppercase test!"
        pattern = re.compile(r"(.+?)(uppercase)(.+)")
        expand = bre.compile_replace(pattern, r'\1\c\C\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex UPPERCASE test!', results)

    def test_span_lower_after_lower(self):
        """Test lowercase followed by lowercase span."""

        text = "This is a complex LOWERCASE test!"
        pattern = re.compile(r"(.+?)(LOWERCASE)(.+)")
        expand = bre.compile_replace(pattern, r'\1\l\L\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex lowercase test!', results)

    def test_span_upper_around_upper(self):
        """Test uppercase span around an uppercase."""

        text = "This is a complex uppercase test!"
        pattern = re.compile(r"(.+?)(uppercase)(.+)")
        expand = bre.compile_replace(pattern, r'\1\C\c\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex UPPERCASE test!', results)

    def test_span_lower_around_lower(self):
        """Test lowercase span around an lowercase."""

        text = "This is a complex LOWERCASE test!"
        pattern = re.compile(r"(.+?)(LOWERCASE)(.+)")
        expand = bre.compile_replace(pattern, r'\1\L\l\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex lowercase test!', results)

    def test_upper_after_upper(self):
        """Test uppercase after uppercase."""

        text = "This is a complex uppercase test!"
        pattern = re.compile(r"(.+?)(uppercase)(.+)")
        expand = bre.compile_replace(pattern, r'\1\c\c\2\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex Uppercase test!', results)

    def test_upper_span_inside_upper_span(self):
        """Test uppercase span inside uppercase span."""

        text = "This is a complex uppercase test!"
        pattern = re.compile(r"(.+?)(uppercase)(.+)")
        expand = bre.compile_replace(pattern, r'\1\C\C\2\E\3\E')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex UPPERCASE test!', results)

    def test_lower_after_lower(self):
        """Test lowercase after lowercase."""

        text = "This is a complex LOWERCASE test!"
        pattern = re.compile(r"(.+?)(LOWERCASE)(.+)")
        expand = bre.compile_replace(pattern, r'\1\l\l\2\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex lOWERCASE test!', results)

    def test_lower_span_inside_lower_span(self):
        """Test lowercase span inside lowercase span."""

        text = "This is a complex LOWERCASE TEST!"
        pattern = re.compile(r"(.+?)(LOWERCASE)(.+)")
        expand = bre.compile_replace(pattern, r'\1\L\L\2\E\3\E')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex lowercase TEST!', results)

    def test_span_upper_after_lower(self):
        """Test lowercase followed by uppercase span."""

        text = "This is a complex uppercase test!"
        pattern = re.compile(r"(.+?)(uppercase)(.+)")
        expand = bre.compile_replace(pattern, r'\1\l\C\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex UPPERCASE test!', results)

    def test_span_lower_after_upper(self):
        """Test uppercase followed by lowercase span."""

        text = "This is a complex LOWERCASE test!"
        pattern = re.compile(r"(.+?)(LOWERCASE)(.+)")
        expand = bre.compile_replace(pattern, r'\1\c\L\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex lowercase test!', results)

    def test_span_upper_around_lower(self):
        """Test uppercase span around a lowercase."""

        text = "This is a complex uppercase test!"
        pattern = re.compile(r"(.+?)(uppercase)(.+)")
        expand = bre.compile_replace(pattern, r'\1\C\l\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex uPPERCASE test!', results)

    def test_span_lower_around_upper(self):
        """Test lowercase span around an uppercase."""

        text = "This is a complex LOWERCASE test!"
        pattern = re.compile(r"(.+?)(LOWERCASE)(.+)")
        expand = bre.compile_replace(pattern, r'\1\L\c\2\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a complex Lowercase test!', results)

    def test_end_after_single_case(self):
        r"""Test that \E after a single case such as \l is handled proper."""

        text = "This is a single case end test!"
        pattern = re.compile(r"(.+?)(case)(.+)")
        expand = bre.compile_replace(pattern, r'\1\l\E\2\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a single case end test!', results)

    def test_end_after_single_case_nested(self):
        r"""Test that \E after a single case such as \l is handled proper inside a span."""

        text = "This is a nested single case end test!"
        pattern = re.compile(r"(.+?)(case)(.+)")
        expand = bre.compile_replace(pattern, r'\1\C\2\c\E\3')
        results = expand(pattern.match(text))

        self.assertEqual('This is a nested single CASE end test!', results)

    def test_single_case_at_end(self):
        """Test when a single case backref is the final char."""

        text = "This is a single case at end test!"
        pattern = re.compile(r"(.+?)(case)(.+)")
        expand = bre.compile_replace(pattern, r'\1\2\3\c')
        results = expand(pattern.match(text))

        self.assertEqual('This is a single case at end test!', results)

    def test_single_case_not_on_group(self):
        """Test single case when not applied to a group."""

        text = "This is a single case test that is not on a group!"
        pattern = re.compile(r"(.+)")
        expand = bre.compile_replace(pattern, r'\cstill works!')
        results = expand(pattern.match(text))

        self.assertEqual('Still works!', results)

    def test_case_span_not_on_group(self):
        """Test case span when not applied to a group."""

        text = "This is a case test that is not on a group!"
        pattern = re.compile(r"(.+)")
        expand = bre.compile_replace(pattern, r'\Cstill\E works!')
        results = expand(pattern.match(text))

        self.assertEqual('STILL works!', results)

    def test_escaped_backrefs(self):
        """Test escaped backrefs."""

        text = "This is a test of escaped backrefs!"
        pattern = re.compile(r"(.+)")
        expand = bre.compile_replace(pattern, r'\\\\l\\c\1')
        results = expand(pattern.match(text))

        self.assertEqual(r'\\l\cThis is a test of escaped backrefs!', results)

    def test_escaped_slash_before_backref(self):
        """Test deeper escaped slash."""

        text = "this is a test of escaped slash backrefs!"
        pattern = re.compile(r"(.+)")
        expand = bre.compile_replace(pattern, r'\\\\\lTest: \\\c\1')
        results = expand(pattern.match(text))

        self.assertEqual(r'\\test: \This is a test of escaped slash backrefs!', results)

    def test_normal_escaping_replace(self):
        """Test normal escaped slash."""

        text = "This is a test of normal escaping!"
        pattern = re.compile(r"(.+)")
        repl_pattern = r'\t \\t \\\t \\\\t \\\\\t'
        expand = bre.compile_replace(pattern, repl_pattern)
        m = pattern.match(text)
        results = expand(m)
        results2 = pattern.sub(repl_pattern, text)

        self.assertEqual(results2, results)
        self.assertEqual('\t \\t \\\t \\\\t \\\\\t', results)

    def test_bytes_normal_escaping_replace(self):
        """Test bytes normal escaped slash."""

        text = b"This is a test of normal escaping!"
        pattern = re.compile(br"(.+)")
        repl_pattern = br'\t \\t \\\t \\\\t \\\\\t'
        expand = bre.compile_replace(pattern, repl_pattern)
        m = pattern.match(text)
        results = expand(m)
        results2 = pattern.sub(repl_pattern, text)

        self.assertEqual(results2, results)
        self.assertEqual(b'\t \\t \\\t \\\\t \\\\\t', results)

    def test_escaped_slash_at_eol(self):
        """Test escaped slash at end of line."""

        text = "This is a test of eol escaping!"
        pattern = re.compile(r"(.+)")
        expand = bre.compile_replace(pattern, r'\\\\')
        results = expand(pattern.match(text))

        self.assertEqual('\\\\', results)

    def test_ignore_group(self):
        """Test that backrefs inserted by matching groups are passed over."""

        text = r"This is a test to see if \Cbackre\Efs in gr\coups get ig\Lnor\led proper!"
        pattern = re.compile(r"(This is a test to see if \\Cbackre\\Efs )(.+?)(ig\\Lnor\\led )(proper)(!)")
        expand = bre.compile_replace(pattern, r'Here is the first \C\1\Ethe second \c\2third \L\3\E\4\5')
        results = expand(pattern.match(text))

        self.assertEqual(
            r'Here is the first THIS IS A TEST TO SEE IF \CBACKRE\EFS the second In gr\coups get third '
            r'ig\lnor\led proper!',
            results
        )

    def test_zero_width_boundary(self):
        """Test that we handle zero width boundaries."""

        text = '//\nfunc (xx *XX) getChild(int i) PararseTree {\n    return null\n}\n\n//'
        pattern = bre.compile_search(r'^(\s*func \(xx.+?\()(\w+.+?)\s+([^,)]+)((?:,[^)]*)?)(\)\s+.+?\{)', bre.MULTILINE)
        expand = bre.compile_replace(pattern, r'\1\3 \2\4\5')
        results = pattern.sub(expand, text)

        self.assertEqual(
            '//\nfunc (xx *XX) getChild(i int) PararseTree {\n    return null\n}\n\n//',
            results
        )

    def test_non_ascii_group_names(self):
        """Group names in replace templates are identifiers, which are not limited to ASCII, as in Re."""

        pattern = re.compile(r'(?P<café>a)(?P<ñ1>b)')
        m = pattern.match('ab')
        self.assertEqual(bre.compile_replace(pattern, r'\g<café>-\g<ñ1>')(m), 'a-b')
        self.assertEqual(bre.compile_replace(pattern, r'\C\g<café>\E-\c\g<ñ1>')(m), 'A-B')
        self.assertEqual(bre.compile_replace(pattern, r'{café}-{ñ1}', bre.FORMAT)(m), 'a-b')
        self.assertEqual(bre.compile_replace(pattern, r'{café[0]}-{ñ1!r}', bre.FORMAT)(m), "a-'b'")
        self.assertEqual(bre.expand(m, r'\g<ñ1>\g<café>'), 'ba')
        self.assertEqual(bre.expandf(m, r'{ñ1}{café}'), 'ba')
        self.assertEqual(
            bre.sub(r'(?P<Ωmega>a)', r'\g<Ωmega>\g<Ωmega>', 'xa'), re.sub(r'(?P<Ωmega>a)', r'\g<Ωmega>\g<Ωmega>', 'xa')
        )
        self.assertEqual(bre.subf(r'(?P<a·>a)', r'{a·}{a·}', 'xa'), 'xaa')

    def test_mixed_groups1(self):
        """Test mix of upper and lower case with named groups and a string replace pattern."""

        text = "this is a test for named capture groups!"
        text_pattern = r"(?P<first>this )(?P<second>.+?)(?P<third>named capture )(?P<fourth>groups)(!)"
        pattern = re.compile(text_pattern)

        # Use text pattern directly.
        expand = bre.compile_replace(pattern, r'\l\C\g<first>\l\g<second>\L\c\g<third>\E\g<fourth>\E\5')
        results = expand(pattern.match(text))
        self.assertEqual('THIS iS A TEST FOR Named capture groups!', results)

    def test_mixed_groups2(self):
        """Test mix of upper and lower case with group indexes and a string replace pattern."""

        text = "this is a test for named capture groups!"
        text_pattern = r"(?P<first>this )(?P<second>.+?)(?P<third>named capture )(?P<fourth>groups)(!)"
        pattern = re.compile(text_pattern)

        # This will pass because we do not need to resolve named groups.
        expand = bre.compile_replace(pattern, r'\l\C\g<1>\l\g<2>\L\c\g<3>\E\g<4>\E\5')
        results = expand(pattern.match(text))
        self.assertEqual('THIS iS A TEST FOR Named capture groups!', results)

    def test_mixed_groups3(self):
        """Test mix of upper and lower case with named groups and a compiled replace pattern."""

        text = "this is a test for named capture groups!"
        text_pattern = r"(?P<first>this )(?P<second>.+?)(?P<third>named capture )(?P<fourth>groups)(!)"
        pattern = re.compile(text_pattern)

        # Now using compiled pattern, we can use named groups in replace template.
        expand = bre.compile_replace(pattern, r'\l\C\g<first>\l\g<second>\L\c\g<third>\E\g<fourth>\E\5')
        results = expand(pattern.match(text))
        self.assertEqual('THIS iS A TEST FOR Named capture groups!', results)

    def test_as_replace_function(self):
        """Test that replace can be used as a replace function."""

        text = "this will be fed into re.subn!  Here we go!  this will be fed into re.subn!  Here we go!"
        text_pattern = r"(?P<first>this )(?P<second>.+?)(!)"
        pattern = bre.compile_search(text_pattern)
        replace = bre.compile_replace(pattern, r'\c\g<first>is awesome\g<3>')
        result, count = pattern.subn(replace, text)

        self.assertEqual(result, "This is awesome!  Here we go!  This is awesome!  Here we go!")
        self.assertEqual(count, 2)

    def test_bytes_replace(self):
        """Test that bytes regex result is a bytes string."""

        text = b"This is some bytes text!"
        pattern = bre.compile_search(br"This is (some bytes text)!")
        expand = bre.compile_replace(pattern, br'\C\1\E')
        m = pattern.match(text)
        result = expand(m)
        self.assertEqual(result, b"SOME BYTES TEXT")
        self.assertTrue(isinstance(result, bytes))

    def test_template_replace(self):
        """Test replace by passing in replace function."""

        text = "Replace with function test!"
        pattern = bre.compile_search('(.+)')
        repl = _bre_parse._ReplaceParser(pattern, 'Success!').parse()
        expand = bre.compile_replace(pattern, repl)

        m = pattern.match(text)
        result = expand(m)

        self.assertEqual('Success!', result)

    def test_numeric_groups(self):
        """Test numeric capture groups."""

        text = "this is a test for numeric capture groups!"
        text_pattern = r"(this )(.+?)(numeric capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        # This will pass because we do not need to resolve named groups.
        expand = bre.compile_replace(pattern, r'\l\C\g<0001>\l\g<02>\L\c\g<03>\E\g<004>\E\5\n\C\g<000>\E')
        results = expand(pattern.match(text))
        self.assertEqual(
            'THIS iS A TEST FOR Numeric capture groups!\nTHIS IS A TEST FOR NUMERIC CAPTURE GROUPS!',
            results
        )

    def test_numeric_format_groups(self):
        """Test numeric format capture groups."""

        text = "this is a test for numeric capture groups!"
        text_pattern = r"(this )(.+?)(numeric capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        expandf = bre.compile_replace(pattern, r'\l\C{0001}\l{02}\L\c{03}\E{004}\E{5}\n\C{000}\E', bre.FORMAT)
        results = expandf(pattern.match(text))
        self.assertEqual(
            'THIS iS A TEST FOR Numeric capture groups!\nTHIS IS A TEST FOR NUMERIC CAPTURE GROUPS!',
            results
        )

        text = b"this is a test for numeric capture groups!"
        text_pattern = br"(this )(.+?)(numeric capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        expandf = bre.compile_replace(pattern, br'\l\C{0001}\l{02}\L\c{03}\E{004}\E{5}\n\C{000}\E', bre.FORMAT)
        results = expandf(pattern.match(text))
        self.assertEqual(
            b'THIS iS A TEST FOR Numeric capture groups!\nTHIS IS A TEST FOR NUMERIC CAPTURE GROUPS!',
            results
        )

    def test_escaped_format_groups(self):
        """Test escaping of format capture groups."""

        text = "this is a test for format capture groups!"
        text_pattern = r"(this )(.+?)(format capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        expandf = bre.compile_replace(
            pattern, r'\l\C{{0001}}\l{{{02}}}\L\c{03}\E{004}\E{5}\n\C{000}\E', bre.FORMAT
        )
        results = expandf(pattern.match(text))
        self.assertEqual(
            '{0001}{IS A TEST FOR }Format capture groups!\nTHIS IS A TEST FOR FORMAT CAPTURE GROUPS!',
            results
        )

        text = b"this is a test for format capture groups!"
        text_pattern = br"(this )(.+?)(format capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        expandf = bre.compile_replace(
            pattern, br'\l\C{{0001}}\l{{{02}}}\L\c{03}\E{004}\E{5}\n\C{000}\E', bre.FORMAT
        )
        results = expandf(pattern.match(text))
        self.assertEqual(
            b'{0001}{IS A TEST FOR }Format capture groups!\nTHIS IS A TEST FOR FORMAT CAPTURE GROUPS!',
            results
        )

    def test_format_auto(self):
        """Test auto format capture groups."""

        text = "this is a test for format capture groups!"
        text_pattern = r"(this )(.+?)(format capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        expandf = bre.compile_replace(
            pattern, r'\C{}\E\n\l\C{}\l{}\L\c{}\E{}\E{}{{}}', bre.FORMAT
        )
        results = expandf(pattern.match(text))
        self.assertEqual(
            'THIS IS A TEST FOR FORMAT CAPTURE GROUPS!\nTHIS iS A TEST FOR Format capture groups!{}',
            results
        )

        text = b"this is a test for format capture groups!"
        text_pattern = br"(this )(.+?)(format capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        expandf = bre.compile_replace(
            pattern, br'\C{}\E\n\l\C{}\l{}\L\c{}\E{}\E{}{{}}', bre.FORMAT
        )
        results = expandf(pattern.match(text))
        self.assertEqual(
            b'THIS IS A TEST FOR FORMAT CAPTURE GROUPS!\nTHIS iS A TEST FOR Format capture groups!{}',
            results
        )

    def test_format_captures(self):
        """Test format capture indexing."""

        text = "abababab"
        text_pattern = r"(\w)+"
        pattern = re.compile(text_pattern)

        expand = bre.compile_replace(
            pattern, r'{1[0]}{1[-1]}{1[0]}', bre.FORMAT
        )
        results = expand(pattern.match(text))
        self.assertEqual(
            'bbb',
            results
        )

    def test_format_auto_captures(self):
        """Test format auto capture indexing."""

        text = "abababab"
        text_pattern = r"(\w{2})+"
        pattern = re.compile(text_pattern)

        expand = bre.compile_replace(
            pattern, r'{[-1]}{[0]}', bre.FORMAT
        )
        results = expand(pattern.match(text))
        self.assertEqual(
            'ababababab',
            results
        )

    def test_format_capture_bases(self):
        """Test capture bases."""

        text = "abababab"
        text_pattern = r"(\w)+"
        pattern = re.compile(text_pattern)

        expand = bre.compile_replace(
            pattern, r'{1[-0x1]}{1[-0o1]}{1[-0b1]}', bre.FORMAT
        )
        results = expand(pattern.match(text))
        self.assertEqual(
            'bbb',
            results
        )

    def test_bytes_format_capture_bases(self):
        """Test capture bases."""

        text = b"abababab"
        text_pattern = br"(\w)+"
        pattern = re.compile(text_pattern)

        expand = bre.compile_replace(
            pattern, br'{1[-0x1]}{1[-0o1]}{1[-0b1]}', bre.FORMAT
        )

        results = expand(pattern.match(text))
        self.assertEqual(b'bbb', results)

    def test_format_escapes(self):
        """Test format escapes."""

        text = "abababab"
        text_pattern = r"(\w)+"
        pattern = re.compile(text_pattern)

        expand = bre.compile_replace(
            pattern, r'{1[-1]}\g<1>\\g<1>\1\\2\\\3', bre.FORMAT
        )
        results = expand(pattern.match(text))
        self.assertEqual(
            'b\\g<1>\\g<1>\1\\2\\\3',
            results
        )

    def test_format_escapes_before_group(self):
        """Test format escapes before group."""

        text = "abababab"
        text_pattern = r"(\w)+"
        pattern = re.compile(text_pattern)

        expand = bre.compile_replace(
            pattern, r'\{1}\\{1}', bre.FORMAT
        )
        results = expand(pattern.match(text))
        self.assertEqual(
            '\\b\\b',
            results
        )

    def test_normal_string_escaped_unicode(self):
        """Test normal string escaped Unicode."""

        pattern = bre.compile('Test')
        result = pattern.sub('\\C\\U00000070\\U0001F360\\E', 'Test')
        self.assertEqual(result, 'P\U0001F360')

    def test_format_inter_escape(self):
        """Test escaped characters inside format group."""

        self.assertEqual(
            bre.subf(
                r'(Te)(st)(ing)(!)',
                r'\x7b1\x7d-\u007b2\u007d-\U0000007b3\U0000007d-\N{LEFT CURLY BRACKET}4\N{RIGHT CURLY BRACKET}',
                'Testing!'
            ),
            "Te-st-ing-!"
        )
        self.assertEqual(
            bre.subf(
                r'(Te)(st)(ing)(!)',
                r'\1731\175-{2:\\^6}',
                'Testing!'
            ),
            "Te-\\\\st\\\\"
        )

        with pytest.raises(PatternError):
            bre.subf(r'(test)', r'{\g}', 'test')

        with pytest.raises(PatternError):
            bre.subf(br'(test)', br'{\777}', b'test')

    def test_format_features(self):
        """Test format features."""

        pattern = bre.compile(r'(Te)(st)(?P<group>ing)')
        self.assertEqual(pattern.subf(r'{.__class__.__name__}', 'Testing'), 'str')
        self.assertEqual(pattern.subf(r'{1:<30}', 'Testing'), 'Te                            ')
        self.assertEqual(pattern.subf(r'{1:30}', 'Testing'), 'Te                            ')
        self.assertEqual(pattern.subf(r'{1:>30}', 'Testing'), '                            Te')
        self.assertEqual(pattern.subf(r'{1:^30}', 'Testing'), '              Te              ')
        self.assertEqual(pattern.subf(r'{1:*^30}', 'Testing'), '**************Te**************')
        self.assertEqual(pattern.subf(r'{1:^030}', 'Testing'), '00000000000000Te00000000000000')
        self.assertEqual(pattern.subf(r'{1:^^30}', 'Testing'), '^^^^^^^^^^^^^^Te^^^^^^^^^^^^^^')
        self.assertEqual(pattern.subf(r'{1:1^30}', 'Testing'), '11111111111111Te11111111111111')
        self.assertEqual(pattern.subf(r'{1:<30s}', 'Testing'), 'Te                            ')
        self.assertEqual(pattern.subf(r'{1:s}', 'Testing'), 'Te')
        self.assertEqual(pattern.subf(r'{1:}', 'Testing'), 'Te')
        self.assertEqual(pattern.subf(r'{1:}-x', 'Testing'), 'Te-x')
        self.assertEqual(pattern.subf(r'{2!r}', 'Testing'), "'st'")

        with pytest.raises(PatternError):
            pattern.subf(r'{2!x}', 'Testing')

        with pytest.raises(PatternError):
            pattern.subf(r'{2$}', 'Testing')

        with pytest.raises(PatternError):
            pattern.subf(r'{2$}', 'Testing')

        with pytest.raises(PatternError):
            pattern.subf(r'{a$}', 'Testing')

        with pytest.raises(PatternError):
            pattern.subf(r'{:ss}', 'Testing')

        with pytest.raises(PatternError):
            pattern.subf(r'{:030}', 'Testing')

        pattern = bre.compile(br'(Te)(st)(?P<group>ing)')
        self.assertEqual(pattern.subf(br'{.__class__.__name__}', b'Testing'), b'bytes')
        self.assertEqual(pattern.subf(br'{1:<30}', b'Testing'), b'Te                            ')
        self.assertEqual(pattern.subf(br'{1:30}', b'Testing'), b'Te                            ')
        self.assertEqual(pattern.subf(br'{1:>30}', b'Testing'), b'                            Te')
        self.assertEqual(pattern.subf(br'{1:^30}', b'Testing'), b'              Te              ')
        self.assertEqual(pattern.subf(br'{1:*^30}', b'Testing'), b'**************Te**************')
        self.assertEqual(pattern.subf(br'{1:^030}', b'Testing'), b'00000000000000Te00000000000000')
        self.assertEqual(pattern.subf(br'{1:^^30}', b'Testing'), b'^^^^^^^^^^^^^^Te^^^^^^^^^^^^^^')
        self.assertEqual(pattern.subf(br'{1:1^30}', b'Testing'), b'11111111111111Te11111111111111')
        self.assertEqual(pattern.subf(br'{1:<30s}', b'Testing'), b'Te                            ')
        self.assertEqual(pattern.subf(br'{1:s}', b'Testing'), b'Te')
        self.assertEqual(pattern.subf(br'{1:}', b'Testing'), b'Te')
        self.assertEqual(pattern.subf(br'{1:}-x', b'Testing'), b'Te-x')
        self.assertEqual(pattern.subf(br'{2!r}', b'Testing'), b"b'st'")

        with pytest.raises(PatternError):
            pattern.subf(br'{2!x}', b'Testing')

        with pytest.raises(PatternError):
            pattern.subf(br'{2$}', b'Testing')

        with pytest.raises(PatternError):
            pattern.subf(br'{2$}', b'Testing')

        with pytest.raises(PatternError):
            pattern.subf(br'{a$}', b'Testing')

        with pytest.raises(PatternError):
            pattern.subf(br'{:ss}', b'Testing')

        with pytest.raises(PatternError):
            pattern.subf(br'{:030}', b'Testing')

    def test_case_hex_above_byte_range(self):
        """Test case conversion of hex escapes beyond the byte range."""

        pattern = re.compile('Test')
        for template, expected in (
            (r'\c\xb5', '\u039c'),
            (r'\C\xff\E', '\u0178'),
            (r'\C\l\xb5\E', '\u03bc'),
            (r'\C\x5c\E', '\\')
        ):
            with self.subTest(template=template):
                expand = bre.compile_replace(pattern, template)
                results = expand(pattern.match('Test'))
                self.assertEqual(expected, results)

    def test_case_escape_multiple_chars(self):
        """Test case conversion of escapes that give more than one character."""

        pattern = re.compile('Test')
        for template, expected in (
            (r'\C\xdf\E', 'SS'),
            (r'\c\337', 'SS'),
            (r'\C\N{LATIN SMALL LETTER SHARP S}\E', 'SS'),
            (r'\C\u00df\E', 'SS'),
            (r'\L\u0130\E', 'i\u0307'),
            (r'\C\l\460\E', 'i\u0307'),
            (r'\C\l\N{LATIN CAPITAL LETTER I WITH DOT ABOVE}\E', 'i\u0307'),
            (r'\C\l\u0130\E', 'i\u0307')
        ):
            with self.subTest(template=template):
                expand = bre.compile_replace(pattern, template)
                results = expand(pattern.match('Test'))
                self.assertEqual(expected, results)

    def test_dont_case_special_refs(self):
        """Test that we don't case Unicode and bytes tokens, but case the character."""

        # Unicode and bytes should get evaluated proper
        pattern = re.compile('Test')
        expand = bre.compile_replace(pattern, r'\x57\u0057\u0109\C\u0077\u0109\n\x77\E\l\x57\c\u0109\c\u0077')
        results = expand(pattern.match('Test'))
        self.assertEqual('WW\u0109W\u0108\nWw\u0108W', results)

        expandf = bre.compile_replace(pattern, r'\C\u0109\n\x77\E\l\x57\c\u0109', bre.FORMAT)
        results = expandf(pattern.match('Test'))
        self.assertEqual('\u0108\nWw\u0108', results)

        # Wide Unicode must be evaluated before narrow Unicode
        pattern = re.compile('Test')
        expand = bre.compile_replace(pattern, r'\C\U00000109\n\x77\E\l\x57\c\U00000109')
        results = expand(pattern.match('Test'))
        self.assertEqual('\u0108\nWw\u0108', results)

        expandf = bre.compile_replace(pattern, r'\C\U00000109\n\x77\E\l\x57\c\U00000109', bre.FORMAT)
        results = expandf(pattern.match('Test'))
        self.assertEqual('\u0108\nWw\u0108', results)

        # Format doesn't care about groups
        pattern = re.compile('Test')
        expand = bre.compile_replace(pattern, r'\127\666\C\167\666\n\E\l\127\c\666', bre.FORMAT)
        results = expand(pattern.match('Test'))
        self.assertEqual('W\u01b6W\u01b5\nw\u01b5', results)

        pattern = re.compile(b'Test')
        expandf = bre.compile_replace(pattern, br'\127\C\167\n\E\l\127', bre.FORMAT)
        results = expandf(pattern.match(b'Test'))
        self.assertEqual(b'WW\nw', results)

        # Octal behavior in regex grabs \127 before it evaluates \27, so we must match that behavior
        pattern = re.compile('Test')
        expand = bre.compile_replace(pattern, r'\127\666\C\167\666\n\E\l\127\c\666')
        results = expand(pattern.match('Test'))
        self.assertEqual('W\u01b6W\u01b5\nw\u01b5', results)

        pattern = re.compile(b'Test')
        expandf = bre.compile_replace(pattern, br'\127\C\167\n\E\l\127')
        results = expandf(pattern.match(b'Test'))
        self.assertEqual(b'WW\nw', results)

        # Null should pass through
        pattern = re.compile('Test')
        expand = bre.compile_replace(pattern, r'\0\00\000')
        results = expand(pattern.match('Test'))
        self.assertEqual('\x00\x00\x00', results)

        pattern = re.compile(b'Test')
        expand = bre.compile_replace(pattern, br'\0\00\000')
        results = expand(pattern.match(b'Test'))
        self.assertEqual(b'\x00\x00\x00', results)

        pattern = re.compile('Test')
        expand = bre.compile_replace(pattern, r'\0\00\000', bre.FORMAT)
        results = expand(pattern.match('Test'))
        self.assertEqual('\x00\x00\x00', results)

        pattern = re.compile(b'Test')
        expand = bre.compile_replace(pattern, br'\0\00\000', bre.FORMAT)
        results = expand(pattern.match(b'Test'))
        self.assertEqual(b'\x00\x00\x00', results)

        # An octal escape has at most three digits.
        pattern = re.compile('Test')
        for template, expected in ((r'\0000', '\x000'), (r'\0123', '\n3'), (r'\1234', 'S4')):
            self.assertEqual(bre.compile_replace(pattern, template)(pattern.match('Test')), expected)
            self.assertEqual(re.sub('Test', template, 'Test'), expected)

        # A null at the end of the template is still a null.
        pattern = re.compile('(Test)')
        for template, expected in ((r'\0', '\x00'), (r'\00', '\x00'), (r'\1\0', 'Test\x00')):
            self.assertEqual(bre.compile_replace(pattern, template)(pattern.match('Test')), expected)
            self.assertEqual(re.sub(pattern, template, 'Test'), expected)


class TestExceptions(unittest.TestCase):
    """Test Exceptions."""

    def test_bad_char_in_numeric_group_name(self):
        """Test bad character in a numeric group name."""

        p = bre.compile_search(r'(a)(b)')
        with pytest.raises(PatternError):
            bre.compile_replace(p, r'Replace \g<1X>')

    def test_bad_char_in_group_name(self):
        """Test bad character in a named group reference."""

        p = bre.compile_search(r'(?P<word>a)(b)')
        with pytest.raises(PatternError):
            bre.compile_replace(p, r'Replace \g<w-ord>')

    def test_bad_char_in_group_name_spacing(self):
        """Test spacing in a group name reference."""

        p = bre.compile_search(r'(?P<word>a)(b)')
        with pytest.raises(PatternError):
            bre.compile_replace(p, r'Replace \g<word >')

    def test_bad_char_in_non_ascii_group_name(self):
        """Test characters that cannot be in an identifier, and non-ASCII names in byte strings, as in Re."""

        p = bre.compile_search(r'(?P<word>a)(b)')
        for template in (r'\g<·a>', r'\g<a¬>', r'{·a}', r'{a¬}'):
            with pytest.raises(PatternError):
                bre.compile_replace(p, template, bre.FORMAT if template.startswith('{') else 0)

        p = bre.compile_search(rb'(?P<word>a)(b)')
        for template in (b'\\g<\xe9>', b'\\g<word\xe9>', b'{\xe9}'):
            with pytest.raises(PatternError):
                bre.compile_replace(p, template, bre.FORMAT if template.startswith(b'{') else 0)

    def test_bad_flag(self):
        """Test bad flag."""

        if PY313_PLUS:
            with self.assertRaises(re.PatternError):
                bre.compile(r'(?-i)')
        else:
            with self.assertRaises(re.error):
                bre.compile(r'(?-i)')

    def test_format_existing_group_no_match_with_index(self):
        """Test format group with no match and attempt at indexing."""

        with pytest.raises(IndexError):
            bre.compile(r'(test)|(what)').subf(r'{2[0]}', 'test')

    def test_immutable(self):
        """Test immutable object."""

        pattern = re.compile('test')
        replace = bre.compile_replace(pattern, "whatever")
        with pytest.raises(AttributeError):
            replace.use_format = True

    def test_not_posix_at_end_group(self):
        """Test a situation that is not a POSIX at the end of a group."""

        with pytest.raises(PatternError):
            bre.compile_search(r'Test [[:graph:]')

    def test_incomplete_replace_byte(self):
        """Test incomplete byte group."""

        p = bre.compile_search(r'test')
        with pytest.raises(PatternError):
            bre.compile_replace(p, r'Replace \x fail!')

    def test_bad_posix(self):
        """Test bad posix."""

        with pytest.raises(ValueError) as e:
            bre.compile_search(r'[[:bad:]]', re.UNICODE)

        self.assertEqual(str(e.value), "'bad' does not appear to be a valid property")

    def test_bad_bytes(self):
        """Test bad bytes."""

        with pytest.raises(ValueError):
            bre.compile_search(r'\p{bad_bytes:n}', re.UNICODE)

        with pytest.raises(ValueError):
            bre.compile_search(r'\p{bad_bytes:y}', re.UNICODE)

    def test_bad_category(self):
        """Test bad category."""

        with pytest.raises(ValueError):
            bre.compile_search(r'\p{alphanumeric: bad}', re.UNICODE)

    def test_bad_short_category(self):
        """Test bad category."""

        with pytest.raises(ValueError):
            bre.compile_search(r'\pQ', re.UNICODE)

    def test_switch_from_format_auto(self):
        """Test a switch from auto to manual format."""

        text_pattern = r"(this )(.+?)(format capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        with pytest.raises(PatternError) as excinfo:
            bre.compile_replace(
                pattern, r'{}{}{manual}', bre.FORMAT
            )

        assert "Cannot switch to manual format during auto format!" in str(excinfo.value)

    def test_switch_from_format_manual(self):
        """Test a switch from manual to auto format."""

        text_pattern = r"(this )(.+?)(format capture )(groups)(!)"
        pattern = re.compile(text_pattern)

        with pytest.raises(PatternError) as excinfo:
            bre.compile_replace(
                pattern, r'{manual}{}{}', bre.FORMAT
            )

        assert "Cannot switch to auto format during manual format!" in str(excinfo.value)

    def test_format_bad_capture(self):
        """Test a bad capture."""

        text_pattern = r"(\w)+"
        pattern = re.compile(text_pattern)

        with pytest.raises(TypeError):
            bre.subf(
                pattern, r'{1[0o3f]}', 'test'
            )

    def test_format_bad_capture_range(self):
        """Test a bad capture."""

        text_pattern = r"(\w)+"
        pattern = re.compile(text_pattern)
        expand = bre.compile_replace(
            pattern, r'{1[37]}', bre.FORMAT
        )

        with pytest.raises(IndexError):
            expand(pattern.match('text'))

    def test_require_compiled_pattern(self):
        """Test a bad capture."""

        with pytest.raises(TypeError) as excinfo:
            bre.compile_replace(
                r'\w+', r'\1'
            )

        assert "Pattern must be a compiled regular expression!" in str(excinfo.value)

    def test_none_match(self):
        """Test None match."""

        pattern = re.compile("test")
        expand = bre.compile_replace(pattern, "replace")
        m = pattern.match('wrong')

        with pytest.raises(ValueError) as excinfo:
            expand(m)

        assert "Match is None!" in str(excinfo.value)

    def test_search_flag_on_compiled(self):
        """Test when a compile occurs on a compiled object with flags passed."""

        pattern = bre.compile_search("test")

        with pytest.raises(ValueError) as excinfo:
            pattern = bre.compile_search(pattern, bre.I)

        assert "Cannot process flags argument with a compiled pattern!" in str(excinfo.value)

    def test_bad_value_search(self):
        """Test when the search value is bad."""

        with pytest.raises(TypeError) as excinfo:
            bre.compile_search(None)

        assert "Not a string or compiled pattern!" in str(excinfo.value)

    def test_relace_flag_on_compiled(self):
        """Test when a compile occurs on a compiled object with flags passed."""

        pattern = re.compile('test')
        replace = bre.compile_replace(pattern, "whatever")

        with pytest.raises(ValueError) as excinfo:
            replace = bre.compile_replace(pattern, replace, bre.FORMAT)

        assert "Cannot process flags argument with a ReplaceTemplate!" in str(excinfo.value)

    def test_relace_flag_on_template(self):
        """Test when a compile occurs on a template with flags passed."""

        pattern = re.compile('test')
        template = _bre_parse._ReplaceParser(pattern, 'whatever').parse()

        with pytest.raises(ValueError) as excinfo:
            bre.compile_replace(pattern, template, bre.FORMAT)

        assert "Cannot process flags argument with a ReplaceTemplate!" in str(excinfo.value)

    def test_bad_pattern_in_replace(self):
        """Test when a bad pattern is passed into replace."""

        with pytest.raises(TypeError) as excinfo:
            bre.compile_replace(None, "whatever", bre.FORMAT)

        assert "Pattern must be a compiled regular expression!" in str(excinfo.value)

    def test_bad_hash(self):
        """Test when pattern hashes don't match."""

        pattern = re.compile('test')
        replace = bre.compile_replace(pattern, 'whatever')
        pattern2 = re.compile('test', re.I)

        with pytest.raises(ValueError) as excinfo:
            bre.compile_replace(pattern2, replace)

        assert "Pattern hash doesn't match hash in compiled replace!" in str(excinfo.value)

    def test_sub_wrong_replace_type(self):
        """Test sending wrong type into `sub`, `subn`."""

        pattern = re.compile('test')
        replace = bre.compile_replace(pattern, 'whatever', bre.FORMAT)

        with pytest.raises(ValueError) as excinfo:
            bre.sub(pattern, replace, 'test')

        assert "Compiled replace cannot be a format object!" in str(excinfo.value)

        with pytest.raises(ValueError) as excinfo:
            bre.subn(pattern, replace, 'test')

        assert "Compiled replace cannot be a format object!" in str(excinfo.value)

    def test_sub_wrong_replace_format_type(self):
        """Test sending wrong format type into `sub`, `subn`."""

        pattern = re.compile('test')
        replace = bre.compile_replace(pattern, 'whatever')

        with pytest.raises(ValueError) as excinfo:
            bre.subf(pattern, replace, 'test')

        assert "Compiled replace is not a format object!" in str(excinfo.value)

        with pytest.raises(ValueError) as excinfo:
            bre.subfn(pattern, replace, 'test')

        assert "Compiled replace is not a format object!" in str(excinfo.value)

    def test_expand_wrong_values(self):
        """Test expand with wrong values."""

        pattern = re.compile('test')
        replace = bre.compile_replace(pattern, 'whatever', bre.FORMAT)
        m = pattern.match('test')

        with pytest.raises(ValueError) as excinfo:
            bre.expand(m, replace)

        assert "Replace should not be compiled as a format replace!" in str(excinfo.value)

        with pytest.raises(TypeError) as excinfo:
            bre.expand(m, 0)

        assert "Expected string, buffer, or compiled replace!" in str(excinfo.value)

    def test_expandf_wrong_values(self):
        """Test expand with wrong values."""

        pattern = re.compile('test')
        replace = bre.compile_replace(pattern, 'whatever')
        m = pattern.match('test')

        with pytest.raises(ValueError) as excinfo:
            bre.expandf(m, replace)

        assert "Replace not compiled as a format replace" in str(excinfo.value)

        with pytest.raises(TypeError) as excinfo:
            bre.expandf(m, 0)

        assert "Expected string, buffer, or compiled replace!" in str(excinfo.value)

    def test_compile_with_function(self):
        """Test that a normal function cannot compile."""

        def repl(m):
            """Replacement function."""

            return "whatever"

        pattern = re.compile('test')

        with pytest.raises(TypeError) as excinfo:
            bre.compile_replace(pattern, repl)

        assert "Not a valid type!" in str(excinfo.value)

    def test_octal_fail(self):
        """Test that octal fails properly."""

        pattern = re.compile(b'Test')

        with pytest.raises(PatternError) as excinfo:
            bre.compile_replace(pattern, br'\666')

        assert "Octal escape value outside of range 0-0o377!" in str(excinfo.value)

        with pytest.raises(PatternError) as excinfo:
            bre.compile_replace(pattern, br'\C\666\E')

        assert "Octal escape value outside of range 0-0o377!" in str(excinfo.value)

        with pytest.raises(PatternError) as excinfo:
            bre.compile_replace(pattern, br'\c\666')

        assert "Octal escape value outside of range 0-0o377!" in str(excinfo.value)


class TestConvenienceFunctions(unittest.TestCase):
    """Test convenience functions."""

    def test_match(self):
        """Test that `match` works."""

        m = bre.match(r'This is a test for m[[:lower:]]+!', "This is a test for match!")
        self.assertTrue(m is not None)

        p = bre.compile(r'This is a test for m[[:lower:]]+!')
        m = p.match("This is a test for match!")
        self.assertTrue(m is not None)

    def test_posix_value(self):
        """Test posix values."""

        m = bre.match(r'This is a test for m[[:lower=t:]]+!', "This is a test for match!")
        self.assertTrue(m is not None)

        m = bre.match(r'This is a test for m[[:lower:t:]]+!', "This is a test for match!")
        self.assertTrue(m is not None)

    def test_incomplete_posix_value(self):
        """Test incomplete POSIX value."""

        with pytest.raises(PatternError):
            bre.match(r'This is a test for m[[:lower=t', "This is a test for m[[:lower=t")

        with pytest.raises(PatternError):
            bre.match(r'This is a test for m[[:lower=t:', "This is a test for m[[:lower=t:")

        with pytest.raises(PatternError):
            bre.match(r'This is a test for m[[:lower=t: ', "This is a test for m[[:lower=t: ")

    def test_fullmatch(self):
        """Test that `fullmatch` works."""

        m = bre.fullmatch(r'This is a test for match!', "This is a test for match!")
        self.assertTrue(m is not None)

        p = bre.compile(r'This is a test for match!')
        m = p.fullmatch("This is a test for match!")
        self.assertTrue(m is not None)

    def test_search(self):
        """Test that `search` works."""

        m = bre.search(r'test', "This is a test for search!")
        self.assertTrue(m is not None)

        p = bre.compile(r'test')
        m = p.search("This is a test for search!")
        self.assertTrue(m is not None)

    def test_split(self):
        """Test that `split` works."""

        self.assertEqual(
            bre.split(r'\W+', "This is a test for split!"),
            ["This", "is", "a", "test", "for", "split", ""]
        )

        p = bre.compile(r'\W+')
        self.assertEqual(
            p.split("This is a test for split!"),
            ["This", "is", "a", "test", "for", "split", ""]
        )

    def test_sub(self):
        """Test that `sub` works."""

        self.assertEqual(
            bre.sub(r'tset', 'test', r'This is a tset for sub!'),
            "This is a test for sub!"
        )

        p = bre.compile(r'tset')
        self.assertEqual(
            p.sub(r'test', r'This is a tset for sub!'),
            "This is a test for sub!"
        )

    def test_compiled_sub(self):
        """Test that compiled search and replace works."""

        pattern = bre.compile_search(r'tset')
        replace = bre.compile_replace(pattern, 'test')

        self.assertEqual(
            bre.sub(pattern, replace, 'This is a tset for sub!'),
            "This is a test for sub!"
        )

        p = bre.compile(r'tset')
        replace = p.compile('test')
        self.assertEqual(
            p.sub(replace, 'This is a tset for sub!'),
            "This is a test for sub!"
        )

    def test_subn(self):
        """Test that `subn` works."""

        self.assertEqual(
            bre.subn(r'tset', 'test', r'This is a tset for subn! This is a tset for subn!'),
            ('This is a test for subn! This is a test for subn!', 2)
        )

        p = bre.compile(r'tset')
        self.assertEqual(
            p.subn('test', r'This is a tset for subn! This is a tset for subn!'),
            ('This is a test for subn! This is a test for subn!', 2)
        )

    def test_subf(self):
        """Test that `subf` works."""

        self.assertEqual(
            bre.subf(r'(t)(s)(e)(t)', '{1}{3}{2}{4}', r'This is a tset for subf!'),
            "This is a test for subf!"
        )

        p = bre.compile(r'(t)(s)(e)(t)')
        self.assertEqual(
            p.subf('{1}{3}{2}{4}', r'This is a tset for subf!'),
            "This is a test for subf!"
        )

    def test_subfn(self):
        """Test that `subfn` works."""

        self.assertEqual(
            bre.subfn(r'(t)(s)(e)(t)', '{1}{3}{2}{4}', r'This is a tset for subfn! This is a tset for subfn!'),
            ('This is a test for subfn! This is a test for subfn!', 2)
        )

        p = bre.compile(r'(t)(s)(e)(t)')
        self.assertEqual(
            p.subfn('{1}{3}{2}{4}', r'This is a tset for subfn! This is a tset for subfn!'),
            ('This is a test for subfn! This is a test for subfn!', 2)
        )

    def test_findall(self):
        """Test that `findall` works."""

        self.assertEqual(
            bre.findall(r'\w+', 'This is a test for findall!'),
            ["This", "is", "a", "test", "for", "findall"]
        )

        p = bre.compile(r'\w+')
        self.assertEqual(
            p.findall('This is a test for findall!'),
            ["This", "is", "a", "test", "for", "findall"]
        )

    def test_finditer(self):
        """Test that `finditer` works."""

        count = 0
        for _ in bre.finditer(r'\w+', 'This is a test for finditer!'):
            count += 1

        self.assertEqual(count, 6)

        count = 0
        p = bre.compile(r'\w+')
        for _ in p.finditer('This is a test for finditer!'):
            count += 1

        self.assertEqual(count, 6)

    def test_expand(self):
        """Test that `expand` works."""

        pattern = bre.compile_search(r'(This is a test for )(m[[:lower:]]+!)')
        m = bre.match(pattern, "This is a test for match!")
        self.assertEqual(
            bre.expand(m, R'\1\C\2\E'),
            'This is a test for MATCH!'
        )

        replace = bre.compile_replace(pattern, R'\1\C\2\E')
        self.assertEqual(
            bre.expand(m, replace),
            'This is a test for MATCH!'
        )

    def test_expandf(self):
        """Test that `expandf` works."""

        pattern = bre.compile_search(r'(This is a test for )(match!)')
        m = bre.match(pattern, "This is a test for match!")
        self.assertEqual(
            bre.expandf(m, R'{1}\C{2}\E'),
            'This is a test for MATCH!'
        )

        replace = bre.compile_replace(pattern, R'{1}\C{2}\E', bre.FORMAT)
        self.assertEqual(
            bre.expandf(m, replace),
            'This is a test for MATCH!'
        )

    def test_auto_compile_off(self):
        """Test auto compile off."""

        p = bre.compile('(test)s', auto_compile=False)
        self.assertTrue(p.match('tests') is not None)

        with pytest.raises(AttributeError):
            p.subf('{1}', 'tests')

        replace = p.compile('{1}')
        with pytest.raises(ValueError):
            p.subf(replace, 'tests')

        replace = p.compile('{1}', bre.FORMAT)
        self.assertEqual(p.subf(replace, 'tests'), 'test')

        # Fail due to `\l` being an invalid escape.
        with pytest.raises(re.error):
            p.sub(r'\ltest', 'tests')


@pytest.mark.parametrize('method', ['sub', 'subn', 'subf', 'subfn'])
@pytest.mark.parametrize('auto_compile', [False, True])
def test_foreign_compiled_replacement(method, auto_compile):
    """Reject templates whose named captures belong to another pattern."""

    first = r'(?P<first>a)(?P<second>b)'
    second = r'(?P<second>b)(?P<first>a)'
    text = 'ba'
    template = '{first}' if method in ('subf', 'subfn') else r'\g<first>'
    source = bre.compile(first)
    target = bre.compile(second, auto_compile=auto_compile)
    replacement = source.compile(template, bre.FORMAT if method in ('subf', 'subfn') else 0)

    with pytest.raises(ValueError, match="Pattern hash doesn't match"):
        getattr(target, method)(replacement, text)


@pytest.mark.parametrize('method', ['sub', 'subn', 'subf', 'subfn'])
@pytest.mark.parametrize('auto_compile', [False, True])
def test_matching_compiled_replacement(method, auto_compile):
    """Matching templates still work without automatic string compilation."""

    pattern = r'(?P<first>a)(?P<second>b)'
    text, expected = 'ab', 'a'
    template = '{first}' if method in ('subf', 'subfn') else r'\g<first>'
    target = bre.compile(pattern, auto_compile=auto_compile)
    replacement = target.compile(template, bre.FORMAT if method in ('subf', 'subfn') else 0)
    if method in ('subn', 'subfn'):
        expected = (expected, 1)
    assert getattr(target, method)(replacement, text) == expected
