"""
Backrefs Re parser.

Licensed under MIT
Copyright (c) 2011 - 2020 Isaac Muse <isaacmuse@gmail.com>
"""
from __future__ import annotations
import re as _re
import re._parser as _parser  # type: ignore[import]
import copyreg as _copyreg
from functools import lru_cache as _lru_cache
from itertools import chain as _chain
from . import util as _util
from .util import PatternError
from . import uniprops as _uniprops
from typing import Generic, AnyStr, Match, Any, Pattern, NamedTuple, cast

__all__ = ("ReplaceTemplate", "PatternError")

_ASCII_LETTERS = frozenset(
    (
        'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm',
        'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z',
        'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M',
        'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z'
    )
)
_DIGIT = frozenset(('0', '1', '2', '3', '4', '5', '6', '7', '8', '9'))
_OCTAL = frozenset(('0', '1', '2', '3', '4', '5', '6', '7'))
_HEX = frozenset(('a', 'b', 'c', 'd', 'e', 'f', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9'))
_LETTERS_UNDERSCORE = _ASCII_LETTERS | frozenset(('_',))
_WORD = _LETTERS_UNDERSCORE | _DIGIT
_STANDARD_ESCAPES = frozenset(('a', 'b', 'f', 'n', 'r', 't', 'v'))
_CURLY_BRACKETS = frozenset(('{', '}'))
_PROPERTY_STRIP = frozenset((' ', '-', '_'))
_PROPERTY = _WORD | _DIGIT | _PROPERTY_STRIP | frozenset(('.', '&'))
_SCOPED_FLAGS = frozenset(('a', 'i', 'L', 'm', 'u', 's', 'x'))
_SCOPED_INV_FLAGS = frozenset(('i', 'm', 's', 'x'))
_SCOPED_END = frozenset((':', ')'))
_SET_ESCAPES = {'a': 7, 'b': 8, 't': 9, 'n': 10, 'v': 11, 'f': 12, 'r': 13}
_SET_CHAR = (
    r'[^\\\[]|\\(?:x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8}|[0-3][0-7]{2}|[0-7]{1,2}(?![0-7])|'
    r'[abtnvfr]|[^a-zA-Z0-9])'
)
# A character or range in a character set, except for an unescaped `[`, which could start a nested set
_RE_SET_MEMBER = _re.compile(fr'({_SET_CHAR})(?:-({_SET_CHAR}))?', _re.DOTALL)
# Set operators that Re either supports or warns about
_RE_SET_OPERATOR = _re.compile(r'--|&&|\|\||~~')
_SET_OPERATOR_CHARS = frozenset(('-', '&', '|', '~'))
# An octal escape at the end of a set member that a following octal digit would become part of
_RE_SHORT_OCTAL = _re.compile(r'\\([0-7]{1,2})\Z')

_CURLY_BRACKETS_ORD = frozenset((0x7b, 0x7d))

_COMPATIBILITY_PROPERTIES = frozenset(
    (
        'alpha', 'lower', 'upper', 'punct', 'digit', 'xdigit', 'alnum',
        'space', 'blank', 'cntrl', 'graph', 'print', 'word'
    )
)

# Binary properties that Python 3.16+ Re supports but spells differently, from Backrefs' name to Re's (see
# `_SearchParser.native_property_text`).
_RE_BINARY_PROPERTIES = {
    'alnum': 'alnum',
    'alphabetic': 'Alphabetic',
    'any': 'Any',
    'ascii': 'ASCII',
    'asciihexdigit': 'ASCII_Hex_Digit',
    'assigned': 'Assigned',
    'cased': 'Cased',
    'caseignorable': 'Case_Ignorable',
    'hexdigit': 'Hex_Digit',
    'joincontrol': 'Join_Control',
    'lowercase': 'Lowercase',
    'noncharactercodepoint': 'Noncharacter_Code_Point',
    'numeric': 'Numeric',
    'patternsyntax': 'Pattern_Syntax',
    'patternwhitespace': 'Pattern_White_Space',
    'printable': 'Printable',
    'regionalindicator': 'Regional_Indicator',
    'uppercase': 'Uppercase',
    'whitespace': 'White_Space',
    'xdigit': 'xdigit',
    'xidcontinue': 'XID_Continue',
    'xidstart': 'XID_Start',
}

# Case upper or lower
_UPPER = 1
_LOWER = 2

# Format Constants
_BACK_SLASH_TRANSLATION = {
    "\\a": '\a',
    "\\b": '\b',
    "\\f": '\f',
    "\\r": '\r',
    "\\t": '\t',
    "\\n": '\n',
    "\\v": '\v',
    "\\\\": '\\'
}

_FMT_CONV_TYPE = ('a', 'r', 's')


class _SetItem(NamedTuple):
    """A member of a Python 3.16+ character set."""

    # The converted text.
    text: str
    # Whether the member is a POSIX class or Unicode property.
    is_prop: bool
    # The original text and its position.
    raw: str
    pos: int
    # The code point of a named character beyond the byte range of a byte string.
    value: int | None = None


def _set_ranges(text: str) -> list[tuple[int, int]] | None:
    r"""
    Get the sorted, non-overlapping ranges of code points in the contents of a character set.

    Returns `None` if there is anything that can't be resolved to specific characters, such as `\w`,
    or that should be left to Re, such as errors and set operators.
    """

    if _RE_SET_OPERATOR.search(text):
        return None

    ranges = []
    pos = 0
    end = len(text)
    while pos < end:
        m = _RE_SET_MEMBER.match(text, pos)
        if m is None:
            return None
        pos = m.end()
        first, last = m.groups()
        low = ord(first) if len(first) == 1 else _escape_value(first)
        high = low if last is None else (ord(last) if len(last) == 1 else _escape_value(last))
        if high < low or high > 0x10FFFF:
            return None
        ranges.append((low, high))

    ranges.sort()
    merged = []  # type: list[tuple[int, int]]
    for low, high in ranges:
        if merged and low <= merged[-1][1] + 1:
            if high > merged[-1][1]:
                merged[-1] = (merged[-1][0], high)
        else:
            merged.append((low, high))
    return merged


@_lru_cache(maxsize=32)
def _property_ranges(text: str) -> list[tuple[int, int]] | None:
    """Get the ranges of a property's characters, which are cached as properties can have many ranges."""

    return _set_ranges(text)


def _escape_value(text: str) -> int:
    """Get the code point of an escape matched by `_RE_SET_MEMBER`."""

    c = text[1]
    if c in 'xuU':
        return int(text[2:], 16)
    if c in _OCTAL:
        return int(text[1:], 8)
    return _SET_ESCAPES.get(c, ord(c))


def _subtract_set(sets: list[str], members: str) -> list[tuple[int, int]] | None:
    """Get the ranges that are in all of `sets`, but not in `members`, or `None` if they can't be calculated."""

    resolved = []
    for ranges in _chain((_set_ranges(members),), map(_property_ranges, sets)):
        if ranges is None:
            return None
        resolved.append(ranges)

    removed, result, *others = resolved
    for ranges in others:
        result = _intersect(result, ranges)

    # Intersect with everything outside of `members`.
    kept = []
    start = 0
    for low, high in removed:
        if low > start:
            kept.append((start, low - 1))
        start = high + 1
    if start <= 0x10FFFF:
        kept.append((start, 0x10FFFF))
    return _intersect(result, kept)


def _intersect(a: list[tuple[int, int]], b: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Get the intersection of two lists of sorted ranges."""

    result = []
    i = j = 0
    while i < len(a) and j < len(b):
        low = max(a[i][0], b[j][0])
        high = min(a[i][1], b[j][1])
        if low <= high:
            result.append((low, high))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return result


def _format_ranges(ranges: list[tuple[int, int]]) -> str:
    """Format ranges as the contents of a character set."""

    text = []
    for low, high in ranges:
        # Use octal escapes for ASCII so that nothing has a special meaning.
        text.append(chr(low) if low > 0x7F else f'\\{low:03o}')
        if high > low:
            text.append('-')
            text.append(chr(high) if high > 0x7F else f'\\{high:03o}')
    return ''.join(text)


class _SearchParser(Generic[AnyStr]):
    """Search Template."""

    _new_refs = ("c", "C", "e", "E", "h", "l", "L", "m", "M", "N", "p", "P", "Q", "R", "X")
    _re_start_wb = r"\b(?=\w)"
    _re_end_wb = r"\b(?<=\w)"
    _line_break = r'(?:\r\n|(?!\r\n)[\n\v\f\r\x85\u2028\u2029])'
    _bytes_line_break = r'(?>\r\n|[\n\v\f\r\x85])'
    _grapheme_cluster = r'(?:{}{}*(?!{}))'

    verbose: bool
    unicode: bool
    ignorecase: bool
    native: bool
    named_unicode: tuple[str, int]
    negated_members: list[str]
    text: str
    ascii: bool  # noqa: A003
    is_bytes: bool
    search: AnyStr

    def __init__(
        self,
        search: AnyStr,
        re_verbose: bool = False,
        re_unicode: bool | None = None,
        re_ignorecase: bool = False,
        re_native: bool = False
    ) -> None:
        """Initialize."""

        if isinstance(search, bytes):
            self.is_bytes = True
        else:
            self.is_bytes = False

        if self.is_bytes:
            self._re_line_break = self._bytes_line_break
        else:
            self._re_line_break = self._line_break
        self.search = search
        self.re_verbose = re_verbose
        self.re_unicode = re_unicode
        self.re_ignorecase = re_ignorecase
        self.re_native = re_native

    def process_quotes(self, text: str) -> str:
        """Process quotes."""

        escaped = False
        in_quotes = False
        current = []
        quoted = []  # type: list[str]
        i = _util.StringIter(text)

        for t in i:
            if not escaped and t == "\\":
                escaped = True
            elif escaped:
                escaped = False
                if t == "E":
                    if in_quotes:
                        current.append(_re.escape("".join(quoted)))
                        quoted = []
                        in_quotes = False
                elif t == "Q" and not in_quotes:
                    in_quotes = True
                elif in_quotes:
                    quoted.extend(["\\", t])
                else:
                    current.extend(["\\", t])
            elif in_quotes:
                quoted.extend(t)
            else:
                current.append(t)

        if in_quotes and escaped:
            quoted.append("\\")
        elif escaped:
            current.append("\\")

        if quoted:
            current.append(_re.escape("".join(quoted)))

        return "".join(current)

    def verbose_comment(self, t: str, i: _util.StringIter) -> list[str]:
        """Handle verbose comments."""

        current = []
        escaped = False

        try:
            while t != "\n":
                if not escaped and t == "\\":
                    escaped = True
                    current.append(t)
                elif escaped:
                    escaped = False
                    if t in self._new_refs:
                        current.append("\\")
                    current.append(t)
                else:
                    current.append(t)
                t = next(i)
        except StopIteration:
            pass

        if t == "\n":
            current.append(t)
        return current

    def get_unicode_property(self, i: _util.StringIter, brackets: bool = False) -> tuple[str, str]:
        """Get Unicode property."""

        index = i.index
        prop = []
        value = []
        try:
            c = next(i)
            if not brackets and c.upper() in _ASCII_LETTERS:
                prop.append(c)
            elif (not brackets and c != '{') or (brackets and c != ':'):
                raise PatternError(f"Unicode property missing '{{' at {i.index - 1}!")
            else:
                c = next(i)
                if c == '^':
                    prop.append(c)
                    c = next(i)

                while c not in (':', '=', '}'):
                    if c not in _PROPERTY:
                        raise PatternError(f'Invalid Unicode property character at {i.index - 1}!')
                    if c not in _PROPERTY_STRIP:
                        prop.append(c)
                    c = next(i)

                if c in (':', '='):
                    skip = False
                    if brackets:
                        is_colon = c == ':'
                        c = next(i)
                        if is_colon and c == ']':
                            # That's the end of the property
                            skip = True
                        end = ':'
                    else:
                        c = next(i)
                        end = '}'

                    # Get the property value
                    if not skip:
                        while c != end:
                            if c not in _PROPERTY:
                                raise PatternError(f'Invalid Unicode property character at {i.index - 1}!')
                            if c not in _PROPERTY_STRIP:
                                value.append(c)
                            c = next(i)
                        if brackets and c == ':':
                            c = next(i)
                            if c != ']':
                                raise PatternError(f'Invalid Unicode property character at {i.index - 1}!')
                        if not value:
                            raise PatternError('Invalid Unicode property!')

        except StopIteration as e:
            if brackets:
                raise PatternError(f"Missing or unmatched ':]' at {index}!") from e
            else:
                raise PatternError(f"Missing or unmatched '{{' at {index}!") from e

        p = ''.join(prop).lower()
        v = ''.join(value).lower()

        # Ensure when using POSIX form, that any property considered a compatibility property uses the POSIX form.
        # POSIX form is not guaranteed to be different from standard form and sometimes is just an alias for standard.
        # The same goes for the negated form (`[:^name:]`).
        if brackets:
            negate = '^' if p.startswith('^') else ''
            name = p[len(negate):]
            if name in _COMPATIBILITY_PROPERTIES:
                p = f'{negate}posix{name}'

        return p, v

    def get_named_unicode(self, i: _util.StringIter) -> str:
        """Get Unicode name."""

        index = i.index
        value = []
        try:
            if next(i) != '{':
                raise PatternError(f"Named Unicode missing '{{' {i.index - 1}!")
            c = next(i)
            while c != '}':
                value.append(c)
                c = next(i)
        except Exception as e:
            raise PatternError(f"Unmatched '{{' at {index}!") from e

        return ''.join(value)

    def reference(self, t: str, i: _util.StringIter, in_group: bool = False) -> list[str]:
        """Handle references."""

        current = []

        if not in_group and t == "m":
            current.append(self._re_start_wb)
        elif not in_group and t == "M":
            current.append(self._re_end_wb)
        elif not in_group and t == "R":
            current.append(self._re_line_break)
        elif not in_group and t == "X":
            no_mark = self.unicode_props("^m", None, in_group=False)[0]
            mark = self.unicode_props("m", None, in_group=False)[0]
            current.extend(self._grapheme_cluster.format(no_mark, mark, mark))
        elif t in ('p', 'P') and self.native_properties():
            current.append(self.get_native_property(i, t == 'P'))
        elif t == 'p':
            prop = self.get_unicode_property(i)
            current.extend(self.unicode_props(prop[0], prop[1], in_group=in_group))
            if in_group:
                self.found_property = True
        elif t == 'P':
            prop = self.get_unicode_property(i)
            current.extend(self.unicode_props(prop[0], prop[1], in_group=in_group, negate=True))
            if in_group:
                self.found_property = True
        elif t == "N":
            text = self.get_named_unicode(i)
            current.extend(self.unicode_name(text, in_group))
            if in_group:
                self.found_named_unicode = True
                self.named_unicode = (f'\\N{{{text}}}', ord(_util.unicode_char(text)))
        else:
            current.extend(["\\", t])
        return current

    def get_comments(self, i: _util.StringIter) -> str | None:
        """Get comments."""

        index = i.index
        value = ['(']
        escaped = False
        try:
            c = next(i)
            if c != '?':
                i.rewind(1)
                return None
            value.append(c)
            c = next(i)
            if c != '#':
                i.rewind(2)
                return None
            value.append(c)
            c = next(i)
            while c != ')' or escaped is True:
                if escaped:
                    escaped = False
                elif c == '\\':
                    escaped = True
                value.append(c)
                c = next(i)
            value.append(c)
        except StopIteration as e:
            raise PatternError(f"Unmatched '(' at {index - 1}!") from e

        return ''.join(value)

    def flags(self, text: str, scoped: bool = False) -> None:
        """Analyze flags."""

        flags = text.split('-')
        enable = flags[0]
        disable = flags[1] if len(flags) > 1 else ''

        if ('a' in enable or 'L' in enable) and self.unicode:
            self.unicode = False
        elif 'u' in enable and not self.unicode and not self.is_bytes:
            self.unicode = True
        if 'x' in disable and self.verbose:
            self.verbose = False
        elif 'x' in enable and not self.verbose:
            self.verbose = True
        if 'i' in disable and self.ignorecase:
            self.ignorecase = False
        elif 'i' in enable and not self.ignorecase:
            self.ignorecase = True

    def get_flags(self, i: _util.StringIter) -> tuple[str | None, bool]:
        """
        Get flags.

        In Re, flags are quite predictable when global or scoped.
        Global can never be disabled with minus, and never have a `:` after them.
        The global flag set is also very specific, but can be used as enablers in scoped.

        The returned scoped status will indicate whether flags are generally considered
        scoped flags or global flags.
        """

        index = i.index
        value = ['(']
        smells_scoped = False
        try:
            c = next(i)
            if c != '?':
                i.rewind(1)
                return None, False
            value.append(c)
            c = next(i)
            while c not in _SCOPED_END:
                if c == '-':
                    c2 = next(i)
                    if c2 not in _SCOPED_INV_FLAGS:
                        raise PatternError('Bad scope')
                    c += c2
                    smells_scoped = True
                elif c not in _SCOPED_FLAGS:
                    raise PatternError("Bad flag")
                value.append(c)
                c = next(i)
            if smells_scoped and c != ':':
                raise PatternError("Bad flag")
            elif c == ':':
                smells_scoped = True
            value.append(c)
        except Exception:
            i.rewind(i.index - index)
            value = []

        return ''.join(value) if value else None, smells_scoped

    def subgroup(self, t: str, i: _util.StringIter) -> list[str]:
        """Handle parenthesis."""

        current = []  # type: list[str]

        # (?#comment)
        comments = self.get_comments(i)
        if comments:
            return [comments]

        verbose = self.verbose
        unicode_flag = self.unicode
        ignorecase = self.ignorecase
        pos = i.index - 1

        # (?flags:pattern) or (?flags)
        flags, scoped = self.get_flags(i)
        if flags and flags != '(?)':
            t = flags
            self.flags(flags[2:-1], scoped=scoped)
            if not scoped:
                if pos != 0:
                    raise PatternError(f'Global flags not at the start of the expression at position {pos}')
                return [flags]

        current = []
        try:
            while t != ')':
                if not current:
                    current.append(t)
                else:
                    current.extend(self.normal(t, i))

                t = next(i)
        except StopIteration as e:
            raise PatternError(f"Missing ')', unterminated subpattern at position {pos}") from e

        # Restore flags after group
        self.verbose = verbose
        self.unicode = unicode_flag
        self.ignorecase = ignorecase

        current.append(t)
        return current

    def char_groups(self, t: str, i: _util.StringIter) -> list[str]:
        """Handle character groups."""

        current = []  # type: list[str]
        pos = i.index - 1
        found = False
        escaped = False
        escape_index = 0
        first = 0
        found_property = False
        # Index of an unescaped `-` in `current` that is acting as a range operator.
        range_dash = -1
        # Whether the last member could start a range if followed by `-`.
        range_start = False
        # The last member's original text, position, and code point if it is a named character
        # beyond the byte range of a byte string.
        start = ('', 0, None)  # type: tuple[str, int, int | None]
        # Track short (1- or 2-digit) octal escapes that could merge with a following octal
        # digit if intervening properties or out-of-range byte ranges expand to empty strings.
        short_octals = []  # type: list[tuple[int, str, bool]]
        self.found_property = False
        self.found_named_unicode = False
        self.negated_members = []
        negated_set = False

        def add_member(raw: str, index: int, value: int | None) -> None:
            """Track a member that was just added, which may start or end a range."""

            nonlocal range_dash, range_start, start

            if range_dash != -1:
                # This member ends a range.
                start_raw, start_index, start_value = start
                if start_value is not None or value is not None:
                    end = self.get_named_byte_range(start_raw, raw, start_value, value, start_index)
                    if end is None:
                        current[range_dash] = ''
                    else:
                        current[-1] = end
                range_dash = -1
                range_start = False
            else:
                start = (raw, index, value)
                range_start = True

        try:
            while True:
                # Prevent POSIX/Unicode class from being part of a range.
                if self.found_property and t == '-':
                    current.append(_re.escape(t))
                    add_member(t, i.index - 1, None)
                    pos += 1
                    t = next(i)
                    self.found_property = False
                    continue
                else:
                    self.found_property = False

                if not escaped and t == "\\":
                    escaped = True
                    escape_index = i.index - 1
                elif escaped:
                    escaped = False
                    idx = len(current) - 1
                    current.extend(self.reference(t, i, True))
                    if self.found_property:
                        # Prevent Unicode class from being part of a range.
                        if idx == range_dash:
                            current[idx] = _re.escape('-')
                        found_property = True
                        range_dash = -1
                        range_start = False
                    elif t == 'N':
                        raw, code = self.named_unicode
                        add_member(raw, escape_index, code if self.is_bytes and code > 0xFF else None)
                    else:
                        digits = self.get_escape_digits(i, t)
                        if digits:
                            current.append(digits)
                        if t in _OCTAL and len(t) + len(digits) < 3:
                            short_octals.append((len(current) - (2 if digits else 1), t + digits, bool(digits)))
                        add_member(f'\\{t}{digits}', escape_index, None)
                elif t == "[" and not found:
                    found = True
                    first = pos
                    current.append(t)
                elif t == "[":
                    index = i.index
                    try:
                        prop = self.get_unicode_property(i, True)  # type: tuple[str, str] | None
                    except Exception:
                        prop = None
                        i.rewind(i.index - index)
                    if prop is not None:
                        value = self.unicode_props(prop[0], prop[1], in_group=True)
                        # Prevent POSIX class from being part of a range.
                        if len(current) - 1 == range_dash:
                            current[-1] = _re.escape('-')
                        current.extend(value)
                        found_property = True
                        self.found_property = True
                        pos = i.index - 2
                        range_dash = -1
                        range_start = False
                    else:
                        current.append(t)
                        add_member(t, index - 1, None)
                elif t == "^" and found and (pos == first + 1) and len(current) == 1:
                    # Only a `^` directly after the opening `[` negates the set.
                    first = pos
                    current.append(t)
                    negated_set = True
                elif t == "]" and found and (pos != first + 1):
                    found = False
                    current.append(t)
                    break
                elif t == '-' and range_start:
                    # A `-` after a member starts a range, unless it is followed by `]`.
                    current.append(t)
                    range_dash = len(current) - 1
                    range_start = False
                else:
                    if (
                        t == '^' and
                        (found_property or self.found_named_unicode) and
                        ''.join(current) in ('[', '[^')
                    ):
                        # Everything before this was a property that resolved to nothing,
                        # so escape `^` to prevent it from being treated as a negation.
                        current.append(_re.escape(t))
                    elif t == '-' and not current[-1]:
                        # Prevent a literal `-` after a vanished out-of-range byte range
                        # from acting as a range operator with an earlier member.
                        current.append(_re.escape(t))
                    else:
                        current.append(t)
                    add_member(t, i.index - 1, None)
                pos += 1
                t = next(i)
        except StopIteration as e:
            raise PatternError(f"Missing ']', unterminated character set at position {pos}") from e

        # Pad short octal escapes only when the next non-empty chunk starts with an octal digit.
        for octal_idx, octal_val, octal_has_digits in short_octals:
            next_idx = octal_idx + (2 if octal_has_digits else 1)
            while not current[next_idx]:
                next_idx += 1
            if current[next_idx][0] in _OCTAL:
                current[octal_idx] = octal_val.zfill(3)
                if octal_has_digits:
                    current[octal_idx + 1] = ''

        # Handle properties that return an empty string.
        # This will occur when a property's values exceed
        # either the Unicode char limit on a narrow system,
        # or the ASCII limit in a byte string pattern.
        if self.negated_members:
            current = [self.negated_set_text(''.join(current), negated_set)]
        elif found_property or self.found_named_unicode:
            temp = "".join(current)
            if temp == '[]':
                # We specified some properties, but they are all
                # out of reach.  Therefore we can match nothing.
                current = ['(?!)']
            elif temp == '[^]':
                current = [f'[{_uniprops.ASCII_RANGE if self.is_bytes else _uniprops.UNICODE_RANGE}]']
            else:
                current = [temp]

        return current

    def negated_set_text(self, text: str, negated: bool) -> str:
        r"""
        Get a character set that contains negated properties, such as `[a\P{Lu}]`.

        Under case-insensitive matching, a negated property must be a negated set of the property's characters
        (`[^...]`), as a set of the characters outside the property would also match the other case of the
        characters in it. A set can't contain a negated set, so each part of the set is matched separately:
        `[R\P{A}\P{B}]` becomes `(?:[R]|[^A]|[^B])`, and `[^R\P{A}\P{B}]` becomes `(?:(?![R])(?=[A])[B])`.

        When case matters, the characters in `A` and `B` that are not in `R` can be calculated instead. They are
        what `[^R\P{A}\P{B}]` matches, and what `[R\P{A}\P{B}]` doesn't. Re can repeat a single set much faster
        than a group.
        """

        members = text[2 if negated else 1:-1]
        if members.startswith('^'):
            # A literal `^` after the negating `^` would negate the members' own set.
            members = '\\' + members

        if not self.ignorecase and (members or len(self.negated_members) > 1):
            ranges = _subtract_set(self.negated_members, members)
            if ranges is not None:
                if ranges:
                    return f"[{'' if negated else '^'}{_format_ranges(ranges)}]"
                everything = _uniprops.ASCII_RANGE if self.is_bytes else _uniprops.UNICODE_RANGE
                return f"[{'^' if negated else ''}{everything}]"

        if not negated:
            alternatives = [f'[^{m}]' for m in self.negated_members]
            if members:
                alternatives.insert(0, f'[{members}]')
            return alternatives[0] if len(alternatives) == 1 else f"(?:{'|'.join(alternatives)})"

        conditions = [f'(?=[{m}])' for m in self.negated_members[:-1]]
        if members:
            conditions.insert(0, f'(?![{members}])')
        body = f'[{self.negated_members[-1]}]'
        return f"(?:{''.join(conditions)}{body})" if conditions else body

    # Python 3.16+ character sets.
    #
    # Python 3.16 adds set operations to character sets (`[A--B]`, `[A&&B]`, and `[A||B]`), applied left to
    # right with no precedence. A nested set (`[...]`) is only recognized as a whole operand directly after an
    # operator. These parsers follow the structure of Python's own `re` parser so that POSIX and Unicode classes
    # are expanded inline as members of the operand they appear in, just as `re` treats its own `\p{...}`.

    # A set operation that matches nothing. Used for an operand whose members all expand to nothing.
    # The first operand can't be a nested set, but `\x00--\x00` evaluates to the empty set, and as operators
    # are applied from left to right, the rest of the operation is unaffected.
    _empty_operand = r'\x00--\x00'

    @staticmethod
    def peek(i: _util.StringIter) -> str | None:
        """Get the next character without consuming it."""

        try:
            c = next(i)
        except StopIteration:
            return None
        i.rewind(1)
        return c

    def char_groups_set_ops(self, t: str, i: _util.StringIter) -> list[str]:
        """Handle character sets for Python 3.16+, which supports set operations."""

        start = i.index - 1
        self.negated_members = []
        try:
            text = self.parse_set(i)
        except StopIteration as e:
            raise PatternError(f"Missing ']', unterminated character set at position {start}") from e

        # A set with no operations whose members all expand to nothing,
        # in the same form we use for older Python versions.
        if text == f'[{self._empty_operand}]':
            text = '(?!)'
        elif text == f'[^{self._empty_operand}]':
            text = f'[{_uniprops.ASCII_RANGE if self.is_bytes else _uniprops.UNICODE_RANGE}]'
        return [text]

    @staticmethod
    def join_set_members(parts: list[str], op: str | None = None) -> str:
        r"""
        Join the members of a set operand, which is followed by the operator `op`, if any.

        A member can expand to nothing (or be a negated property, which is added later), which leaves the members
        around it next to each other. Make sure they are not seen as something else, such as `[x&\P{L}&y]` becoming
        an intersection (`x&&y`), or `[\10\P{L}1]` becoming a different octal escape (`\101`).
        """

        members = []  # type: list[str]
        removed = False
        for part in parts:
            if not part:
                removed = True
                continue
            if members:
                if part[0] in _OCTAL:
                    members[-1] = _RE_SHORT_OCTAL.sub(lambda m: f'\\{m.group(1):0>3}', members[-1])
                elif removed and part[0] in _SET_OPERATOR_CHARS:
                    part = '\\' + part
            members.append(part)
            removed = False

        text = ''.join(members)
        return _SearchParser.escape_set_end(text) if removed and op else text

    @staticmethod
    def escape_set_end(text: str) -> str:
        """Escape the last character of a set's members if it could become part of an operator that follows."""

        if text and text[-1] in _SET_OPERATOR_CHARS:
            before = text[:-1]
            if (len(before) - len(before.rstrip('\\'))) % 2 == 0:
                # It isn't already escaped.
                return f'{before}\\{text[-1]}'
        return text

    def parse_set(self, i: _util.StringIter, nested: bool = False) -> str:
        """Parse a character set, starting after its opening `[`, through its closing `]`."""

        negate = self.peek(i) == '^'
        if negate:
            next(i)
        parts = ['[^' if negate else '[']
        first = True
        while True:
            text, negated_members, op = self.parse_set_operand(i, first)
            if negated_members:
                if first and op is None and not nested:
                    # There are no operations, so this is the same as it is for older Python versions.
                    self.negated_members = negated_members
                    return self.negated_set_text(f'{parts[0]}{text}]', negate)
                text = self.set_operand_text(text, negated_members, first)
            if not text:
                # Every member of the operand is a property that matches nothing.
                text = self._empty_operand if first else f'[{self._empty_operand}]'
            parts.append(text)
            if op is None:
                parts.append(']')
                return ''.join(parts)
            parts.append(op)
            first = False

    def parse_set_operand(self, i: _util.StringIter, first: bool) -> tuple[str, list[str], str | None]:
        """
        Parse a set operand, up to and including the operator or `]` that ends it.

        Return the operand's members, the characters of its negated properties, which are not included in the
        members, and the operator that ended it, or `None` if the set ended.
        """

        outer = self.negated_members
        self.negated_members = []
        try:
            text, op = self.parse_set_operand_members(i, first)
            return text, self.negated_members, op
        finally:
            self.negated_members = outer

    def set_operand_text(self, text: str, negated_members: list[str], first: bool) -> str:
        r"""
        Get the text of a set operand that contains negated properties.

        Under case-insensitive matching, a negated property must be a negated set of the property's characters
        (`[^...]`), as a set of the characters outside the property would also match the other case of the
        characters in it. The negated sets are combined with the operand's other members as a union: the first
        operand `R\P{A}` becomes `R||[^A]`, and any other operand becomes a nested set, `[R||[^A]]`.
        """

        negated = '||'.join(f'[^{m}]' for m in negated_members)
        if not first and not text and len(negated_members) == 1:
            # A nested set can be the entire operand.
            return negated
        if not text:
            # The first operand can't be a nested set, so start with one that matches nothing.
            text = self._empty_operand
        elif not first and text.startswith('^'):
            # A literal `^` at the start of a nested set would negate it.
            text = '\\' + text
        union = f'{self.escape_set_end(text)}||{negated}'
        return union if first else f'[{union}]'

    def parse_set_operand_members(self, i: _util.StringIter, first: bool) -> tuple[str, str | None]:
        """
        Parse the members of a set operand, up to and including the operator or `]` that ends it.

        Return the members and the operator that ended it, or `None` if the set ended.
        """

        parts = []  # type: list[str]
        has_member = False
        pending = None  # type: _SetItem | None

        if not first and self.peek(i) == '[':
            # A nested set is only allowed as an entire operand after an operator.
            index = i.index
            next(i)
            pending = self.get_posix_set_item(i, index)
            if pending is None:
                nested = self.parse_set(i, True)
                c = next(i)
                if c == ']':
                    return nested, None
                if c in ('-', '&', '|') and self.peek(i) == c:
                    next(i)
                    return nested, c * 2
                raise PatternError(f'Unsupported nested set operand at position {i.index - 1}')

        while True:
            if pending is not None:
                item, pending = pending, None
            else:
                index = i.index
                c = next(i)
                if has_member:
                    # `]` and operators are only recognized after at least one member.
                    if c == ']':
                        return self.join_set_members(parts), None
                    if c in ('-', '&', '|') and self.peek(i) == c:
                        next(i)
                        return self.join_set_members(parts, c * 2), c * 2
                item = self.get_set_item(i, c, index)

            text = item.text
            if has_member and not any(parts) and text in ('^', '['):
                # The preceding members all expanded to nothing, so ensure this isn't treated
                # as a negation or as the start of a nested set.
                text = _re.escape(text)
            has_member = True

            if self.peek(i) != '-':
                parts.append(text)
                continue

            # Potential range
            next(i)
            index2 = i.index
            that = next(i)
            if that == ']':
                # A trailing `-` is a literal.
                parts.extend((text, '-'))
                return self.join_set_members(parts), None
            if that == '-':
                # `X--` is a difference, not a range.
                parts.append(text)
                return self.join_set_members(parts, '--'), '--'
            end = self.get_set_item(i, that, index2)
            if item.is_prop or end.is_prop:
                raise PatternError(f'bad character range {item.raw}-{end.raw} at position {item.pos}')
            if item.value is None and end.value is None:
                parts.append(f'{text}-{end.text}')
            else:
                end_text = self.get_named_byte_range(item.raw, end.raw, item.value, end.value, item.pos)
                # A range entirely beyond the byte range matches nothing.
                parts.append('' if end_text is None else f'{text}-{end_text}')

    def get_posix_set_item(self, i: _util.StringIter, index: int) -> _SetItem | None:
        """Get a POSIX class after an opening `[` within a character set, or `None` if it isn't one."""

        start = i.index
        try:
            prop = self.get_unicode_property(i, True)
        except PatternError:
            i.rewind(i.index - start)
            return None
        text = self.unicode_props(prop[0], prop[1], in_group=True)[0]
        return _SetItem(text, True, self.text[index:i.index], index)

    def get_set_item(self, i: _util.StringIter, c: str, index: int) -> _SetItem:
        """Get a single member of a character set: a character, an escape, a POSIX class, or a Unicode property."""

        if c == '[':
            item = self.get_posix_set_item(i, index)
            if item is not None:
                return item
        elif c == '\\':
            e = next(i)
            if e in ('p', 'P'):
                if self.native_properties():
                    text = self.get_native_property(i, e == 'P')
                else:
                    prop = self.get_unicode_property(i)
                    text = self.unicode_props(prop[0], prop[1], in_group=True, negate=e == 'P')[0]
                return _SetItem(text, True, self.text[index:i.index], index)
            if e == 'N':
                name = self.get_named_unicode(i)
                text = self.unicode_name(name, True)[0]
                value = ord(_util.unicode_char(name))
                return _SetItem(
                    text, False, self.text[index:i.index], index, value if self.is_bytes and value > 0xFF else None
                )

            # Consume the entire escape so that it is treated as a single member.
            raw = f'\\{e}{self.get_escape_digits(i, e)}'
            return _SetItem(raw, False, raw, index)
        return _SetItem(c, False, c, index)

    def normal(self, t: str, i: _util.StringIter) -> list[str]:
        """Handle normal chars."""

        current = []

        if t == "\\":
            try:
                t = next(i)
                current.extend(self.reference(t, i))
            except StopIteration:
                current.append(t)
        elif t == "(":
            current.extend(self.subgroup(t, i))
        elif self.verbose and t == "#":
            current.extend(self.verbose_comment(t, i))
        elif t == "[":
            if _util.PY316:
                current.extend(self.char_groups_set_ops(t, i))
            else:
                current.extend(self.char_groups(t, i))
        else:
            current.append(t)
        return current

    def unicode_name(self, name: str, in_group: bool = False) -> list[str]:
        """Insert Unicode value by its name."""

        value = ord(_util.unicode_char(name))
        if self.is_bytes and value > 0xFF:
            if not in_group:
                return ['(?!)']
            else:
                return ['']
        return [f'\\{value:03o}' if value <= 0xFF else chr(value)]

    def get_escape_digits(self, i: _util.StringIter, e: str) -> str:
        r"""
        Get the digits that are part of an escape in a character set (`\x`, `\u`, `\U`, or octal).

        This allows an escape to be treated as a single member of the character set.
        """

        if e == 'x':
            count, valid = 2, _HEX
        elif e == 'u' and not self.is_bytes:
            count, valid = 4, _HEX
        elif e == 'U' and not self.is_bytes:
            count, valid = 8, _HEX
        elif e in _OCTAL:
            count, valid = 2, _OCTAL
        else:
            return ''

        digits = []
        while count:
            try:
                c = next(i)
            except StopIteration:
                break
            if c.lower() not in valid:
                i.rewind(1)
                break
            digits.append(c)
            count -= 1
        return ''.join(digits)

    @staticmethod
    def get_named_byte_range(
        start: str,
        end: str,
        start_value: int | None,
        end_value: int | None,
        index: int
    ) -> str | None:
        """
        Get the end of a range in a byte string where either end is a named character beyond the byte range.

        `start_value` and `end_value` are the code points of the ends that are named characters beyond the byte
        range, and `None` for ends within the byte range. `start` and `end` are the original text of each end,
        and `index` is where the range starts, both used for errors.

        A range that ends beyond the byte range includes everything up to the end of the byte range, so return
        the end to use in its place. A range that starts beyond the byte range matches nothing, so return `None`.
        """

        if start_value is not None and (end_value is None or end_value < start_value):
            raise PatternError(f'bad character range {start}-{end} at position {index}')
        return None if start_value is not None else '\\377'

    def native_properties(self) -> bool:
        r"""
        Check if Re handles all Unicode properties (`\p{...}`) natively.

        That is the case on Python 3.16+ with the `NATIVE` flag. POSIX classes (`[[:alpha:]]`) and other syntax
        Backrefs adds are still handled by Backrefs.
        """

        return _util.PY316 and self.native

    def get_native_property(self, i: _util.StringIter, negated: bool) -> str:
        r"""Get the property after `\p` or `\P` in the syntax Re accepts (see `native_property_text`)."""

        c = self.peek(i)
        if c is not None and c in _ASCII_LETTERS:
            # The short form, `\pL`
            next(i)
            return self.native_property_text(c, negated)
        if c != '{':
            # Not a property, which Re reports.
            return '\\P' if negated else '\\p'

        index = i.index
        next(i)
        name = []
        try:
            c = next(i)
            while c != '}':
                name.append(c)
                c = next(i)
        except StopIteration as e:
            raise PatternError(f"Missing or unmatched '{{' at {index}!") from e
        return self.native_property_text(''.join(name), negated)

    @staticmethod
    def native_property_text(name: str, negated: bool) -> str:
        r"""
        Get a property in the syntax Re accepts, so that Re handles it natively.

        Backrefs only converts the syntax Re doesn't accept: `\pL` becomes `\p{L}`, `\p{^Lu}` becomes `\P{Lu}`, and
        `\p{gc:Lu}` becomes `\p{gc=Lu}`. Names Backrefs recognizes that Re spells differently are converted to Re's:
        `\p{Uppercase_Letter}` becomes `\p{Lu}`, and `\p{Alpha=No}` becomes `\P{Alphabetic}`. Any other name is left
        as written, and Re reports any property it doesn't support.
        """

        if name.startswith('^'):
            negated = not negated
            name = name[1:]
        separators = [index for index in (name.find(':'), name.find('=')) if index != -1]
        prop, value = (name[:min(separators)], name[min(separators) + 1:]) if separators else (name, None)

        def normalize(text: str) -> str:
            """Normalize a name as Backrefs does."""

            return ''.join(c for c in text.lower() if c not in _PROPERTY_STRIP)

        lookup = normalize(prop), (None if value is None else normalize(value))
        category = _uniprops.get_general_category_value(*lookup)
        binary = _uniprops.get_binary_property_value(*lookup) if category is None else None
        if category is not None:
            name = category[0][0].upper() + category[0][1:]
            negated ^= category[1]
        elif binary is not None and binary[0] in _RE_BINARY_PROPERTIES:
            name = _RE_BINARY_PROPERTIES[binary[0]]
            negated ^= binary[1]
        elif value is not None:
            name = f'{prop}={value}'
        return f'\\{"P" if negated else "p"}{{{name}}}'

    def unicode_props(
        self,
        props: str,
        prop_value: str | None,
        in_group: bool = False,
        negate: bool = False
    ) -> list[str]:
        """
        Insert Unicode properties.

        Unicode properties are very forgiving.
        Case doesn't matter and `[ -_]` will be stripped out.
        """

        if props.startswith("^"):
            if negate:
                props = props[1:]
        elif negate:
            props = '^' + props
        if not prop_value and prop_value is not None:
            prop_value = None

        if self.is_bytes:
            mode = _uniprops.MODE_ASCII
        elif not self.unicode:
            mode = _uniprops.MODE_NORMAL
        else:
            mode = _uniprops.MODE_UNICODE

        # Negated properties are expressed as a negated set of the property's characters, so that they work with
        # case-insensitive matching (see `negated_set_text`).
        v, negated = _uniprops.get_unicode_property_parts(props, prop_value, mode)
        everything = _uniprops.ASCII_RANGE if self.is_bytes else _uniprops.UNICODE_RANGE
        if in_group:
            if negated:
                if not v:
                    # The inverse of a property that matches nothing is everything, which case-insensitive
                    # matching can't extend, so it can be a member of the set.
                    return [everything]
                # Added when the set is complete.
                self.negated_members.append(v)
                return ['']
            return [v]
        if negated:
            return [f'[^{v}]' if v else f'[{everything}]']
        return [f'[{v}]' if v else f'[^{everything}]']

    def main_group(self, i: _util.StringIter) -> list[str]:
        """The main group: group 0."""

        current = []
        try:
            while True:
                t = next(i)
                current.extend(self.normal(t, i))
        except StopIteration:
            pass
        return current

    def _parse(self, search: str) -> str:
        """Begin parsing."""

        self.verbose = bool(self.re_verbose)
        self.native = bool(self.re_native)
        self.unicode = bool(self.re_unicode)
        self.ignorecase = bool(self.re_ignorecase)
        self.ascii = self.re_unicode is not None and not self.re_unicode
        if not self.unicode and not self.ascii:
            self.unicode = True

        new_pattern = []
        self.text = self.process_quotes(search)
        i = _util.StringIter(self.text)

        new_pattern = self.main_group(i)
        return "".join(new_pattern)

    def parse(self) -> AnyStr:
        """Apply search template."""

        if isinstance(self.search, bytes):
            return self._parse(self.search.decode('latin-1')).encode('latin-1')
        else:
            return self._parse(self.search)


class _ReplaceParser(Generic[AnyStr]):
    """Pre-replace template."""

    def __init__(self, pattern: Pattern[AnyStr], template: AnyStr, use_format: bool = False) -> None:
        """Initialize."""

        self.pattern = pattern  # type: Pattern[AnyStr]
        self._original = template  # type: AnyStr
        self._template = template  # type: AnyStr
        self.use_format = use_format
        self.end_found = False
        self.group_slots = []  # type: list[tuple[int, tuple[int | None, int | None, Any]]]
        self.literal_slots = []  # type: list[str]
        self.result = []  # type: list[str]
        self.span_stack = []  # type: list[int]
        self.single_stack = []  # type: list[int]
        self.literals = []  # type: list[AnyStr | None]
        self.groups = []  # type: list[tuple[int, int]]
        self.slot = 0
        self.manual = False
        self.auto = False
        self.auto_index = 0
        self.is_bytes = isinstance(self._original, bytes)

    def parse_format_index(self, text: str) -> int | str:
        """Parse format index."""

        base = 10
        prefix = text[1:3] if text[0] == "-" else text[:2]
        if prefix[0:1] == "0":
            char = prefix[-1]
            if char == "b":
                base = 2
            elif char == "o":
                base = 8
            elif char == "x":
                base = 16
        try:
            idx = int(text, base)  # type: int | str
        except Exception:
            idx = text
        return idx

    def get_format(self, c: str, i: _util.StringIter) -> tuple[str, list[tuple[int, Any]]]:
        """Get format group."""

        index = i.index
        field = ''
        value = []  # type: list[tuple[int, Any]]

        try:
            if c == '}':
                value.append((_util.FMT_FIELD, ''))
                value.append((_util.FMT_INDEX, -1))
            else:
                # Field
                temp = []  # type: list[str]
                if c in _LETTERS_UNDERSCORE or _util.is_name_start(c, self.is_bytes):
                    # Handle name (Re requires ASCII names in byte strings, though Python 3.11 only deprecates others)
                    temp.append(c)
                    c = self.format_next(i)
                    while c in _WORD or _util.is_name_char(c, self.is_bytes):
                        temp.append(c)
                        c = self.format_next(i)
                elif c in _DIGIT:
                    # Handle group number
                    temp.append(c)
                    c = self.format_next(i)
                    while c in _DIGIT:
                        temp.append(c)
                        c = self.format_next(i)

                # Try and covert to integer index
                field = ''.join(temp).strip()
                try:
                    value = [(_util.FMT_FIELD, str(int(field, 10)))]
                except ValueError:
                    value = [(_util.FMT_FIELD, field)]
                    pass

                if c != '[':
                    value.append((_util.FMT_INDEX, None))

                # Attributes and indexes
                while c in ('[', '.'):
                    if c == '[':
                        findex = []
                        sindex = i.index - 1
                        c = self.format_next(i)
                        try:
                            while c != ']':
                                findex.append(c)
                                c = self.format_next(i)
                        except StopIteration as e:
                            raise PatternError(f"Unmatched '[' at {sindex - 1}") from e
                        idx = self.parse_format_index(''.join(findex))
                        value.append((_util.FMT_INDEX, idx))
                        c = self.format_next(i)
                    else:
                        findex = []
                        c = self.format_next(i)
                        while c in _WORD:
                            findex.append(c)
                            c = self.format_next(i)
                        value.append((_util.FMT_ATTR, ''.join(findex)))

                # Conversion
                if c == '!':
                    c = self.format_next(i)
                    if c not in _FMT_CONV_TYPE:
                        raise PatternError(f"Invalid conversion type at {i.index - 1}!")
                    value.append((_util.FMT_CONV, c))
                    c = self.format_next(i)

                # Format spec
                if c == ':':
                    fill = None  # type: str | None
                    width = []
                    align = None
                    convert = None
                    c = self.format_next(i)

                    if c in ('<', '>', '^'):
                        # Get fill and alignment
                        align = c
                        c = self.format_next(i)
                        if c in ('<', '>', '^'):
                            fill = align
                            align = c
                            c = self.format_next(i)
                    elif c in _DIGIT:
                        # Get Width
                        fill = c
                        c = self.format_next(i)
                        if c in ('<', '>', '^'):
                            align = c
                            c = self.format_next(i)
                        else:
                            width.append(fill)
                            fill = None
                    elif c != '}':
                        fill = c
                        c = self.format_next(i)
                        if fill == 's' and c == '}':
                            convert = fill
                            fill = None
                        if fill is not None:
                            if c not in ('<', '>', '^'):
                                raise PatternError(f'Invalid format spec char at {i.index - 1}!')
                            align = c
                            c = self.format_next(i)

                    while c in _DIGIT:
                        width.append(c)
                        c = self.format_next(i)

                    if not align and len(width) and width[0] == '0':
                        raise PatternError("'=' alignment is not supported!")
                    if align and not fill and len(width) and width[0] == '0':
                        fill = '0'

                    if c == 's':
                        convert = c
                        c = self.format_next(i)

                    if not fill:
                        fill = ' '

                    value.append(
                        (
                            _util.FMT_SPEC,
                            (
                                fill.encode('latin-1') if self.is_bytes else fill,
                                align,
                                (int(''.join(width)) if width else 0),
                                convert
                            )
                        )
                    )

            if c != '}':
                raise PatternError(f"Unmatched '{{' at {index - 1}")
        except StopIteration as e:
            raise PatternError(f"Unmatched '{{' at {index - 1}!") from e

        return field, value

    def handle_format(self, t: str, i: _util.StringIter) -> None:
        """Handle format."""

        if t == '{':
            t = self.format_next(i)
            if t == '{':
                self.get_single_stack()
                self.result.append(t)
            else:
                field, text = self.get_format(t, i)
                self.handle_format_group(field, text)
        else:
            t = self.format_next(i)
            if t == '}':
                self.get_single_stack()
                self.result.append(t)
            else:
                raise PatternError(f"Unmatched '}}' at {i.index - 2}!")

    def get_octal(self, c: str, i: _util.StringIter) -> str | None:
        """Get octal."""

        index = i.index
        value = []
        zero_count = 0
        try:
            if c == '0':
                for _ in range(3):
                    if c != '0':
                        break
                    value.append(c)
                    zero_count += 1
                    c = next(i)
            if zero_count < 3:
                for _ in range(3 - zero_count):
                    if c not in _OCTAL:
                        break
                    value.append(c)
                    c = next(i)
            i.rewind(1)
        except StopIteration:
            pass

        octal_count = len(value)
        if not (self.use_format and octal_count) and not (zero_count and octal_count < 3) and octal_count != 3:
            i.rewind(i.index - index)
            value = []

        return ''.join(value) if value else None

    def append_chars(self, text: str, i: _util.StringIter) -> None:
        """Append each character of an escape value as a template escape."""

        for c in text:
            value = ord(c)
            if self.use_format and value in _CURLY_BRACKETS_ORD:
                self.handle_format(c, i)
            elif value <= 0xFF:
                self.result.append(f'\\{value:03o}')
            else:
                self.result.append(c)

    def parse_octal(self, text: str, i: _util.StringIter) -> None:
        """Parse octal value."""

        value = int(text, 8)
        if value > 0xFF and self.is_bytes:
            # Re fails on octal greater than `0o377` or `0xFF`
            raise PatternError("Octal escape value outside of range 0-0o377!")
        else:
            single = self.get_single_stack()
            if self.span_stack:
                text = self.convert_case(chr(value), self.span_stack[-1])
                text = self.convert_case(text, single) if single is not None else text
            elif single:
                text = self.convert_case(chr(value), single)
            else:
                text = chr(value)
            self.append_chars(text, i)

    def get_named_unicode(self, i: _util.StringIter) -> str:
        """Get named Unicode."""

        index = i.index
        value = []
        try:
            if next(i) != '{':
                raise PatternError(f"Named Unicode missing '{{' at {i.index - 1}!")
            c = next(i)
            while c != '}':
                value.append(c)
                c = next(i)
        except StopIteration as e:
            raise PatternError(f"Unmatched '}}' at {index}!") from e

        return ''.join(value)

    def parse_named_unicode(self, i: _util.StringIter) -> None:
        """Parse named Unicode."""

        value = ord(_util.unicode_char(self.get_named_unicode(i)))
        single = self.get_single_stack()
        if self.span_stack:
            text = self.convert_case(chr(value), self.span_stack[-1])
            text = self.convert_case(text, single) if single is not None else text
        elif single:
            text = self.convert_case(chr(value), single)
        else:
            text = chr(value)
        self.append_chars(text, i)

    def get_wide_unicode(self, i: _util.StringIter) -> str:
        """Get narrow Unicode."""

        value = []
        for _ in range(3):
            c = next(i)
            if c == '0':
                value.append(c)
            else:  # pragma: no cover
                raise PatternError(f'Invalid wide Unicode character at {i.index - 1}!')

        c = next(i)
        if c in ('0', '1'):
            value.append(c)
        else:  # pragma: no cover
            raise PatternError(f'Invalid wide Unicode character at {i.index - 1}!')

        for _ in range(4):
            c = next(i)
            if c.lower() in _HEX:
                value.append(c)
            else:  # pragma: no cover
                raise PatternError(f'Invalid wide Unicode character at {i.index - 1}!')
        return ''.join(value)

    def get_narrow_unicode(self, i: _util.StringIter) -> str:
        """Get narrow Unicode."""

        value = []
        for _ in range(4):
            c = next(i)
            if c.lower() in _HEX:
                value.append(c)
            else:  # pragma: no cover
                raise PatternError(f'Invalid Unicode character at {i.index - 1}!')
        return ''.join(value)

    def parse_unicode(self, i: _util.StringIter, wide: bool = False) -> None:
        """Parse Unicode."""

        text = self.get_wide_unicode(i) if wide else self.get_narrow_unicode(i)
        value = int(text, 16)
        single = self.get_single_stack()
        if self.span_stack:
            text = self.convert_case(chr(value), self.span_stack[-1])
            text = self.convert_case(text, single) if single is not None else text
        elif single:
            text = self.convert_case(chr(value), single)
        else:
            text = chr(value)
        self.append_chars(text, i)

    def get_byte(self, i: _util.StringIter) -> str:
        """Get byte."""

        value = []
        for _x in range(2):
            c = next(i)
            if c.lower() in _HEX:
                value.append(c)
            else:  # pragma: no cover
                raise PatternError(f'Invalid byte character at {i.index - 1}!')
        return ''.join(value)

    def parse_bytes(self, i: _util.StringIter) -> None:
        """Parse byte."""

        value = int(self.get_byte(i), 16)
        single = self.get_single_stack()
        if self.span_stack:
            text = self.convert_case(chr(value), self.span_stack[-1])
            text = self.convert_case(text, single) if single is not None else text
        elif single:
            text = self.convert_case(chr(value), single)
        else:
            text = chr(value)
        self.append_chars(text, i)

    def get_named_group(self, t: str, i: _util.StringIter) -> str:
        """Get group number."""

        index = i.index
        value = [t]
        try:
            c = next(i)
            if c != "<":
                raise PatternError(f"Group missing '<' at {i.index - 1}!")
            value.append(c)
            c = next(i)
            if c in _DIGIT:
                value.append(c)
                c = next(i)
                while c != '>':
                    if c not in _DIGIT:
                        raise PatternError(f"Bad character in group name at {i.index - 1}!")
                    value.append(c)
                    c = next(i)
                value.append(c)
            elif c in _LETTERS_UNDERSCORE or _util.is_name_start(c, self.is_bytes):
                # Re requires ASCII names in byte strings, though Python 3.11 only deprecates others
                value.append(c)
                c = next(i)
                while c != '>':
                    if c not in _WORD and not _util.is_name_char(c, self.is_bytes):
                        raise PatternError(f"Bad character in group name at {i.index - 1}!")
                    value.append(c)
                    c = next(i)
                value.append(c)
            else:
                raise PatternError(f"Invalid group character at {i.index - 1}!")
        except StopIteration as e:
            raise PatternError(f"Unmatched '<' at {index}!") from e

        return ''.join(value)

    def get_group(self, t: str, i: _util.StringIter) -> str | None:
        """Get group number."""

        value = []
        try:
            if t in _DIGIT and t != '0':
                value.append(t)
                t = next(i)
                if t in _DIGIT:
                    value.append(t)
                else:
                    i.rewind(1)
        except StopIteration:
            pass
        return ''.join(value) if value else None

    def format_next(self, i: _util.StringIter) -> str:
        """Get next format char."""

        c = next(i)
        return self.format_references(next(i), i) if c == '\\' else c

    def format_references(self, t: str, i: _util.StringIter) -> str:
        """Handle format references."""

        octal = self.get_octal(t, i)
        if octal:
            o = int(octal, 8)
            if o > 0xFF and self.is_bytes:
                # Re fails on octal greater than `0o377` or `0xFF`
                raise PatternError("Octal escape value outside of range 0-0o377!")
            value = chr(o)
        elif t in _STANDARD_ESCAPES or t == '\\':
            value = _BACK_SLASH_TRANSLATION['\\' + t]
        elif not self.is_bytes and t == "U":
            value = chr(int(self.get_wide_unicode(i), 16))
        elif not self.is_bytes and t == "u":
            value = chr(int(self.get_narrow_unicode(i), 16))
        elif not self.is_bytes and t == "N":
            value = _util.unicode_char(self.get_named_unicode(i))
        elif t == "x":
            value = chr(int(self.get_byte(i), 16))
        else:
            i.rewind(1)
            value = '\\'
        return value

    def reference(self, t: str, i: _util.StringIter) -> None:
        """Handle references."""
        octal = self.get_octal(t, i)
        if t in _OCTAL and octal:
            self.parse_octal(octal, i)
        elif (t in _DIGIT or t == 'g') and not self.use_format:
            group = self.get_group(t, i)
            if not group:
                group = self.get_named_group(t, i)
            self.handle_group('\\' + group)
        elif t in _STANDARD_ESCAPES:
            self.get_single_stack()
            self.result.append('\\' + t)
        elif t == "l":
            self.single_case(i, _LOWER)
        elif t == "L":
            self.span_case(i, _LOWER)
        elif t == "c":
            self.single_case(i, _UPPER)
        elif t == "C":
            self.span_case(i, _UPPER)
        elif t == "E":
            self.end_found = True
        elif not self.is_bytes and t == "U":
            self.parse_unicode(i, True)
        elif not self.is_bytes and t == "u":
            self.parse_unicode(i)
        elif not self.is_bytes and t == "N":
            self.parse_named_unicode(i)
        elif t == "x":
            self.parse_bytes(i)
        elif self.use_format and t in _CURLY_BRACKETS:
            self.result.append('\\\\')
            self.handle_format(t, i)
        elif self.use_format and t == 'g':
            self.result.append('\\\\')
            self.result.append(t)
        else:
            value = '\\' + t
            self.get_single_stack()
            if self.span_stack:
                value = self.convert_case(value, self.span_stack[-1])
            self.result.append(value)

    def _parse_template(self, template: str) -> str:
        """Parse template."""

        self.result = [""]

        i = _util.StringIter(template)

        try:
            while True:
                t = next(i)
                if self.use_format and t in _CURLY_BRACKETS:
                    self.handle_format(t, i)
                elif t == '\\':
                    try:
                        t = next(i)
                        self.reference(t, i)
                    except StopIteration:
                        self.result.append(t)
                        raise
                else:
                    self.result.append(t)
        except StopIteration:
            pass

        if len(self.result) > 1:
            self.literal_slots.append("".join(self.result))
            del self.result[:]
            self.result.append("")
            self.slot += 1

        return "".join(self.literal_slots)

    def parse_template(self) -> None:
        """Parse template."""

        if isinstance(self._original, bytes):
            self._template = self._parse_template(self._original.decode('latin-1')).encode('latin-1')
        else:
            self._template = self._parse_template(self._original)

        if _util.PY312:
            count = 0
            for part in _parser.parse_template(self._template, self.pattern):
                if isinstance(part, int):
                    self.groups.append((count, part))
                    self.literals.append(None)
                elif part:
                    self.literals.append(cast(AnyStr, part))
                else:
                    continue
                count += 1
        else:
            self.groups, self.literals = _parser.parse_template(self._template, self.pattern)

    def span_case(self, i: _util.StringIter, case: int) -> None:
        """Uppercase or lowercase the next range of characters until end marker is found."""

        # A new \L, \C or \E should pop the last in the stack.
        if self.span_stack:
            self.span_stack.pop()
        if self.single_stack:
            self.single_stack.pop()
        self.span_stack.append(case)
        count = len(self.span_stack)
        self.end_found = False
        try:
            while True:
                t = next(i)
                if self.use_format and t in _CURLY_BRACKETS:
                    self.handle_format(t, i)
                elif t == '\\':
                    try:
                        t = next(i)
                        self.reference(t, i)
                    except StopIteration:
                        self.result.append(t)
                        raise
                else:
                    self.result.append(self.convert_case(t, case))
                if self.end_found or count > len(self.span_stack):
                    self.end_found = False
                    break
        except StopIteration:
            pass
        if count == len(self.span_stack):
            self.span_stack.pop()

    def convert_case(self, value: str, case: int) -> str:
        """Convert case."""

        if self.is_bytes:
            cased = []
            for c in value:
                if c in _ASCII_LETTERS:
                    cased.append(c.lower() if case == _LOWER else c.upper())
                else:
                    cased.append(c)
            return "".join(cased)
        else:
            return value.lower() if case == _LOWER else value.upper()

    def single_case(self, i: _util.StringIter, case: int) -> None:
        """Uppercase or lowercase the next character."""

        # Pop a previous case if we have consecutive ones.
        if self.single_stack:
            self.single_stack.pop()
        self.single_stack.append(case)
        try:
            t = next(i)
            if self.use_format and t in _CURLY_BRACKETS:
                self.handle_format(t, i)
            elif t == '\\':
                try:
                    t = next(i)
                    self.reference(t, i)
                except StopIteration:
                    self.result.append(t)
                    raise
            else:
                # The stack always has the case just added.
                self.result.append(self.convert_case(t, cast(int, self.get_single_stack())))
        except StopIteration:
            pass

    def get_single_stack(self) -> int | None:
        """Get the correct single stack item to use."""

        single = None
        while self.single_stack:
            single = self.single_stack.pop()
        return single

    def handle_format_group(self, field: str, text: list[tuple[int, Any]]) -> None:
        """Handle format group."""

        # Handle auto incrementing group indexes
        if field == '':
            if self.auto:
                field = str(self.auto_index)
                text[0] = (_util.FMT_FIELD, field)
                self.auto_index += 1
            elif not self.manual and not self.auto:
                self.auto = True
                field = str(self.auto_index)
                text[0] = (_util.FMT_FIELD, field)
                self.auto_index += 1
            else:
                raise PatternError("Cannot switch to auto format during manual format!")
        elif not self.manual and not self.auto:
            self.manual = True
        elif not self.manual:
            raise PatternError("Cannot switch to manual format during auto format!")

        self.handle_group(field, tuple(text), True)

    def handle_group(
        self,
        text: str,
        capture: tuple[tuple[int, Any], ...] | None = None,
        is_format: bool = False
    ) -> None:
        """Handle groups."""

        if len(self.result) > 1:
            self.literal_slots.append("".join(self.result))
            if is_format:
                self.literal_slots.extend(["\\g<", text, ">"])
            else:
                self.literal_slots.append(text)
            del self.result[:]
            self.result.append("")
            self.slot += 1
        elif is_format:
            self.literal_slots.extend(["\\g<", text, ">"])
        else:
            self.literal_slots.append(text)

        self.group_slots.append(
            (
                self.slot,
                (
                    (self.span_stack[-1] if self.span_stack else None),
                    self.get_single_stack(),
                    (() if self.is_bytes else '') if capture is None else capture
                )
            )
        )
        self.slot += 1

    def get_base_template(self) -> AnyStr:
        """Return the unmodified template before expansion."""

        return self._original

    def parse(self) -> ReplaceTemplate[AnyStr]:
        """Parse template."""

        if not isinstance(self.pattern.pattern, type(self._original)):
            raise TypeError('Pattern string type must match replace template string type!')

        self.parse_template()

        return ReplaceTemplate(
            tuple(self.groups),
            tuple(self.group_slots),
            tuple(self.literals),
            hash(self.pattern),
            self.use_format,
            self.is_bytes
        )


class ReplaceTemplate(_util.Immutable, Generic[AnyStr]):
    """Replacement template expander."""

    __slots__ = ("groups", "group_slots", "literals", "pattern_hash", "use_format", "_hash", "_bytes")

    groups: tuple[tuple[int, int], ...]
    group_slots: tuple[tuple[int, tuple[int | None, int | None, Any]], ...]
    literals: tuple[AnyStr | None, ...]
    pattern_hash: int
    use_format: bool
    _hash: int
    _bytes: bool

    def __init__(
        self,
        groups: tuple[tuple[int, int], ...],
        group_slots: tuple[tuple[int, tuple[int | None, int | None, Any]], ...],
        literals: tuple[AnyStr | None, ...],
        pattern_hash: int,
        use_format: bool,
        is_bytes: bool
    ) -> None:
        """Initialize."""

        super().__init__(
            use_format=use_format,
            groups=groups,
            group_slots=group_slots,
            literals=literals,
            pattern_hash=pattern_hash,
            _bytes=is_bytes,
            _hash=hash(
                (
                    type(self),
                    groups, group_slots, literals,
                    pattern_hash, use_format, is_bytes
                )
            )
        )

    def __call__(self, m: Match[AnyStr] | None) -> AnyStr:
        """Call."""

        return self.expand(m)

    def __hash__(self) -> int:
        """Hash."""

        return self._hash

    def __eq__(self, other: Any) -> bool:
        """Equal."""

        return (
            isinstance(other, ReplaceTemplate) and
            self.groups == other.groups and
            self.group_slots == other.group_slots and
            self.literals == other.literals and
            self.pattern_hash == other.pattern_hash and
            self.use_format == other.use_format and
            self._bytes == other._bytes
        )

    def __ne__(self, other: Any) -> bool:
        """Equal."""

        return (
            not isinstance(other, ReplaceTemplate) or
            self.groups != other.groups or
            self.group_slots != other.group_slots or
            self.literals != other.literals or
            self.pattern_hash != other.pattern_hash or
            self.use_format != other.use_format or
            self._bytes != self._bytes
        )

    def __repr__(self) -> str:  # pragma: no cover
        """Representation."""

        return "{}.{}({!r}, {!r}, {!r}, {!r}, {!r})".format(
            self.__module__, self.__class__.__name__,
            self.groups, self.group_slots, self.literals,
            self.pattern_hash, self.use_format
        )

    def _get_group_index(self, index: int) -> int:
        """Find and return the appropriate group index."""

        g_index = 0
        for group in self.groups:
            if group[0] == index:
                g_index = group[1]
                break
        return g_index

    def _get_group_attributes(self, index: int) -> tuple[int | None, int | None, Any]:
        """Find and return the appropriate group case."""

        g_case = (None, None, -1)  # type: tuple[int | None, int | None, Any]
        for group in self.group_slots:
            if group[0] == index:
                g_case = group[1]
                break
        return g_case

    def expand(self, m: Match[AnyStr] | None) -> AnyStr:
        """Using the template, expand the string."""

        if m is None:
            raise ValueError("Match is None!")

        sep = m.string[:0]
        if not isinstance(sep, bytes if self._bytes else str):
            raise TypeError('Match string type does not match expander string type!')
        text = []
        # Expand string
        for x in range(0, len(self.literals)):
            index = x
            l = self.literals[x]
            if l is None:
                g_index = self._get_group_index(index)
                span_case, single_case, capture = self._get_group_attributes(index)
                if not self.use_format:
                    # Non format replace
                    try:
                        l = m.group(g_index)
                        if l is None:
                            l = sep
                    except IndexError as e:  # pragma: no cover
                        raise IndexError(f"'{g_index}' is out of range!") from e
                else:
                    # String format replace
                    try:
                        obj = m.group(g_index)
                    except IndexError as e:  # pragma: no cover
                        raise IndexError(f"'{g_index}' is out of range!") from e
                    l = _util.format_captures(
                        [] if obj is None else [obj],
                        capture,
                        _util._to_bstr if isinstance(sep, bytes) else _util._to_str,
                        sep
                    )
                if span_case is not None:
                    if span_case == _LOWER:
                        l = l.lower()
                    else:
                        l = l.upper()
                if single_case is not None:
                    if single_case == _LOWER:
                        l = l[0:1].lower() + l[1:]
                    else:
                        l = l[0:1].upper() + l[1:]
            text.append(l)

        return sep.join(text)


def _pickle(r):  # type: ignore[no-untyped-def]
    """Pickle."""

    return ReplaceTemplate, (r.groups, r.group_slots, r.literals, r.pattern_hash, r.use_format, r._bytes)


_copyreg.pickle(ReplaceTemplate, _pickle)
