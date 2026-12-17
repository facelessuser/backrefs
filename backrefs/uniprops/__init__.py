"""Unicode Properties."""
from __future__ import annotations
from typing import Callable
from .unidata import alias

UNICODE_RANGE = '\u0000-\U0010ffff'
ASCII_RANGE = '\x00-\xff'

MODE_NORMAL = 0
MODE_ASCII = 1
MODE_UNICODE = 2


def fmt_string(value: str, is_bytes: bool) -> str:
    """Format for bytes string."""

    if is_bytes:
        return value[:-1] + '\xff' if value.endswith('\U0010ffff') else value
    else:
        return value


def _gc_alias(value: str) -> str:
    """Get the short name the table uses for a General Category value."""

    # `L&` is another name for `LC` (`Cased_Letter`), which is the name the table uses.
    if value == 'l&':
        value = 'lc'
    return alias.unicode_alias['generalcategory'].get(value, value)


def get_gc_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `GC` property."""

    from .unidata import generalcategory as prop_table

    obj = prop_table.ascii_properties if mode != MODE_UNICODE else prop_table.unicode_properties

    if value.startswith('^'):
        negate = True
        value = value[1:]
    else:
        negate = False

    value = _gc_alias(value)
    is_binary = mode == MODE_ASCII

    length = len(value)
    if length < 1 or length > 2:
        raise ValueError('Invalid property')
    elif length == 1 and value not in obj:
        raise ValueError('Invalid property')
    elif length == 2 and (value[0] not in obj or value[1] not in obj[value[0]]):
        raise ValueError('Invalid property')

    if not negate:
        p1, p2 = (value[0], value[1]) if len(value) > 1 else (value[0], None)
        value = ''.join(
            [fmt_string(v, is_binary) for k, v in obj.get(p1, {}).items() if not k.startswith('^')]
        ) if p2 is None else fmt_string(obj.get(p1, {}).get(p2, ''), is_binary)
    else:
        p1, p2 = (value[0], value[1]) if len(value) > 1 else (value[0], '')
        value = fmt_string(obj.get(p1, {}).get('^' + p2, ''), is_binary)
    return value


def get_binary_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `BINARY` property."""

    from .unidata import binary as prop_table

    obj = prop_table.ascii_binary if mode != MODE_UNICODE else prop_table.unicode_binary

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['binary'].get(negated, negated)
    else:
        value = alias.unicode_alias['binary'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_canonical_combining_class_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `CANONICAL COMBINING CLASS` property."""

    from .unidata import canonicalcombiningclass as prop_table

    if mode != MODE_UNICODE:
        obj = prop_table.ascii_canonical_combining_class
    else:
        obj = prop_table.unicode_canonical_combining_class

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['canonicalcombiningclass'].get(negated, negated)
    else:
        value = alias.unicode_alias['canonicalcombiningclass'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_east_asian_width_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `EAST ASIAN WIDTH` property."""

    from .unidata import eastasianwidth as prop_table

    obj = prop_table.ascii_east_asian_width if mode != MODE_UNICODE else prop_table.unicode_east_asian_width

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['eastasianwidth'].get(negated, negated)
    else:
        value = alias.unicode_alias['eastasianwidth'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_grapheme_cluster_break_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `GRAPHEME CLUSTER BREAK` property."""

    from .unidata import graphemeclusterbreak as prop_table

    obj = prop_table.ascii_grapheme_cluster_break if mode != MODE_UNICODE else prop_table.unicode_grapheme_cluster_break

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['graphemeclusterbreak'].get(negated, negated)
    else:
        value = alias.unicode_alias['graphemeclusterbreak'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_line_break_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `LINE BREAK` property."""

    from .unidata import linebreak as prop_table

    obj = prop_table.ascii_line_break if mode != MODE_UNICODE else prop_table.unicode_line_break

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['linebreak'].get(negated, negated)
    else:
        value = alias.unicode_alias['linebreak'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_sentence_break_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `SENTENCE BREAK` property."""

    from .unidata import sentencebreak as prop_table

    obj = prop_table.ascii_sentence_break if mode != MODE_UNICODE else prop_table.unicode_sentence_break

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['sentencebreak'].get(negated, negated)
    else:
        value = alias.unicode_alias['sentencebreak'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_word_break_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `WORD BREAK` property."""

    from .unidata import wordbreak as prop_table

    obj = prop_table.ascii_word_break if mode != MODE_UNICODE else prop_table.unicode_word_break

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['wordbreak'].get(negated, negated)
    else:
        value = alias.unicode_alias['wordbreak'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_hangul_syllable_type_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `HANGUL SYLLABLE TYPE` property."""

    from .unidata import hangulsyllabletype as prop_table

    obj = prop_table.ascii_hangul_syllable_type if mode != MODE_UNICODE else prop_table.unicode_hangul_syllable_type

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['hangulsyllabletype'].get(negated, negated)
    else:
        value = alias.unicode_alias['hangulsyllabletype'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_indic_positional_category_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `INDIC POSITIONAL/MATRA CATEGORY` property."""

    from .unidata import indicpositionalcategory as prop_table

    if mode != MODE_UNICODE:
        obj = prop_table.ascii_indic_positional_category
    else:
        obj = prop_table.unicode_indic_positional_category
    alias_key = 'indicpositionalcategory'

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias[alias_key].get(negated, negated)
    else:
        value = alias.unicode_alias[alias_key].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_indic_syllabic_category_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `INDIC SYLLABIC CATEGORY` property."""

    from .unidata import indicsyllabiccategory as prop_table

    if mode != MODE_UNICODE:
        obj = prop_table.ascii_indic_syllabic_category
    else:
        obj = prop_table.unicode_indic_syllabic_category

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['indicsyllabiccategory'].get(negated, negated)
    else:
        value = alias.unicode_alias['indicsyllabiccategory'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_decomposition_type_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `DECOMPOSITION TYPE` property."""

    from .unidata import decompositiontype as prop_table

    obj = prop_table.ascii_decomposition_type if mode != MODE_UNICODE else prop_table.unicode_decomposition_type

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['decompositiontype'].get(negated, negated)
    else:
        value = alias.unicode_alias['decompositiontype'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_nfc_quick_check_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `NFC QUICK CHECK` property."""

    from .unidata import quickcheck as prop_table

    obj = prop_table.ascii_nfc_quick_check if mode != MODE_UNICODE else prop_table.unicode_nfc_quick_check

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['nfcquickcheck'].get(negated, negated)
    else:
        value = alias.unicode_alias['nfcquickcheck'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_nfd_quick_check_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `NFD QUICK CHECK` property."""

    from .unidata import quickcheck as prop_table

    obj = prop_table.ascii_nfd_quick_check if mode != MODE_UNICODE else prop_table.unicode_nfd_quick_check

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['nfdquickcheck'].get(negated, negated)
    else:
        value = alias.unicode_alias['nfdquickcheck'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_nfkc_quick_check_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `NFKC QUICK CHECK` property."""

    from .unidata import quickcheck as prop_table

    obj = prop_table.ascii_nfkc_quick_check if mode != MODE_UNICODE else prop_table.unicode_nfkc_quick_check

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['nfkcquickcheck'].get(negated, negated)
    else:
        value = alias.unicode_alias['nfkcquickcheck'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_nfkd_quick_check_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `NFKD QUICK CHECK` property."""

    from .unidata import quickcheck as prop_table

    obj = prop_table.ascii_nfkd_quick_check if mode != MODE_UNICODE else prop_table.unicode_nfkd_quick_check

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['nfkdquickcheck'].get(negated, negated)
    else:
        value = alias.unicode_alias['nfkdquickcheck'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_numeric_type_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `NUMERIC TYPE` property."""

    from .unidata import numerictype as prop_table

    obj = prop_table.ascii_numeric_type if mode != MODE_UNICODE else prop_table.unicode_numeric_type

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['numerictype'].get(negated, negated)
    else:
        value = alias.unicode_alias['numerictype'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_numeric_value_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `NUMERIC VALUE` property."""

    from .unidata import numericvalue as prop_table

    obj = prop_table.ascii_numeric_values if mode != MODE_UNICODE else prop_table.unicode_numeric_values

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['numericvalue'].get(negated, negated)
    else:
        value = alias.unicode_alias['numericvalue'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_age_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `AGE` property."""

    from .unidata import age as prop_table

    obj = prop_table.ascii_age if mode != MODE_UNICODE else prop_table.unicode_age

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['age'].get(negated, negated)
    else:
        value = alias.unicode_alias['age'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_joining_type_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `JOINING TYPE` property."""

    from .unidata import joiningtype as prop_table

    obj = prop_table.ascii_joining_type if mode != MODE_UNICODE else prop_table.unicode_joining_type

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['joiningtype'].get(negated, negated)
    else:
        value = alias.unicode_alias['joiningtype'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_joining_group_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `JOINING GROUP` property."""

    from .unidata import joininggroup as prop_table

    obj = prop_table.ascii_joining_group if mode != MODE_UNICODE else prop_table.unicode_joining_group

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['joininggroup'].get(negated, negated)
    else:
        value = alias.unicode_alias['joininggroup'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_script_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `SC` property."""

    from .unidata import script as prop_table

    obj = prop_table.ascii_scripts if mode != MODE_UNICODE else prop_table.unicode_scripts

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['script'].get(negated, negated)
    else:
        value = alias.unicode_alias['script'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_script_extension_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `SCX` property."""

    from .unidata import scriptextensions as prop_table

    obj = prop_table.ascii_script_extensions if mode != MODE_UNICODE else prop_table.unicode_script_extensions

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['script'].get(negated, negated)
    else:
        value = alias.unicode_alias['script'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_block_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `BLK` property."""

    from .unidata import block as prop_table

    obj = prop_table.ascii_blocks if mode != MODE_UNICODE else prop_table.unicode_blocks

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['block'].get(negated, negated)
    else:
        value = alias.unicode_alias['block'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_bidi_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `BC` property."""

    from .unidata import bidiclass as prop_table

    obj = prop_table.ascii_bidi_classes if mode != MODE_UNICODE else prop_table.unicode_bidi_classes

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['bidiclass'].get(negated, negated)
    else:
        value = alias.unicode_alias['bidiclass'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_bidi_paired_bracket_type_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `BPT` property."""

    from .unidata import bidipairedbrackettype as prop_table

    if mode != MODE_UNICODE:
        obj = prop_table.ascii_bidi_paired_bracket_type
    else:
        obj = prop_table.unicode_bidi_paired_bracket_type

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['bidipairedbrackettype'].get(negated, negated)
    else:
        value = alias.unicode_alias['bidipairedbrackettype'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_vertical_orientation_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get `VO` property."""

    from .unidata import verticalorientation as prop_table

    if mode != MODE_UNICODE:
        obj = prop_table.ascii_vertical_orientation
    else:
        obj = prop_table.unicode_vertical_orientation

    if value.startswith('^'):
        negated = value[1:]
        value = '^' + alias.unicode_alias['verticalorientation'].get(negated, negated)
    else:
        value = alias.unicode_alias['verticalorientation'].get(value, value)

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_is_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get shortcut for `GC`, `SC`, or `Binary` property."""

    from .unidata import scriptextensions as scx
    from .unidata import binary

    if value.startswith('^'):
        prefix = value[1:3]
        temp = value[3:]
        negate = '^'
    else:
        prefix = value[:2]
        temp = value[2:]
        negate = ''

    if prefix != 'is':
        raise ValueError("Does not start with 'is'!")

    category = _general_category_name(temp)
    if category is not None:
        return get_gc_property(negate + category, mode)

    script_obj = scx.ascii_script_extensions if mode != MODE_UNICODE else scx.unicode_script_extensions
    bin_obj = binary.ascii_binary if mode != MODE_UNICODE else binary.unicode_binary

    value = negate + alias.unicode_alias['script'].get(temp, temp)

    if value not in script_obj:
        value = negate + alias.unicode_alias['binary'].get(temp, temp)
        obj = bin_obj
    else:
        obj = script_obj

    return fmt_string(obj[value], mode == MODE_ASCII)


def get_in_property(value: str, mode: int = MODE_UNICODE) -> str:
    """Get shortcut for `Block` property."""

    from .unidata import block as prop_table

    if value.startswith('^'):
        prefix = value[1:3]
        temp = value[3:]
        negate = '^'
    else:
        prefix = value[:2]
        temp = value[2:]
        negate = ''

    if prefix != 'in':
        raise ValueError("Does not start with 'in'!")

    value = negate + alias.unicode_alias['block'].get(temp, temp)
    obj = prop_table.ascii_blocks if mode != MODE_UNICODE else prop_table.unicode_blocks

    return fmt_string(obj[value], mode == MODE_ASCII)


def _is_binary(name: str) -> bool:
    """Check if name is an enum (not a binary) property."""

    from .unidata import binary as prop_table

    return name in prop_table.unicode_binary or name in alias.unicode_alias['binary']


def _general_category_name(value: str) -> str | None:
    """Get the short name of a General Category value, or `None` if it isn't one."""

    from .unidata import generalcategory as prop_table

    name = _gc_alias(value)
    table = prop_table.unicode_properties
    if len(name) == 1:
        valid = name in table
    else:
        valid = len(name) == 2 and name[0] in table and name[1] in table[name[0]]
    return name if valid else None


def _strip_is(name: str, is_valid: Callable[[str], bool]) -> str:
    """
    Remove an initial `is` from a name that isn't valid, if it is valid without it.

    Unicode allows an initial `is` on property names and values (UAX #44, `UAX44-LM3`). The name as written is
    always preferred, and `is` is only removed once. A negated name (`^name`) keeps its negation.
    """

    negate = '^' if name.startswith('^') else ''
    base = name[len(negate):]
    if not is_valid(base) and base.startswith('is') and is_valid(base[2:]):
        base = base[2:]
    return negate + base


# Properties that have values, by their normalized name.
_ENUMERATED_PROPERTIES: dict[str, Callable[[str, int], str]] = {
    'generalcategory': get_gc_property,
    'script': get_script_property,
    'scriptextensions': get_script_extension_property,
    'block': get_block_property,
    'bidiclass': get_bidi_property,
    'bidipairedbrackettype': get_bidi_paired_bracket_type_property,
    'age': get_age_property,
    'eastasianwidth': get_east_asian_width_property,
    'indicpositionalcategory': get_indic_positional_category_property,
    'indicsyllabiccategory': get_indic_syllabic_category_property,
    'hangulsyllabletype': get_hangul_syllable_type_property,
    'decompositiontype': get_decomposition_type_property,
    'canonicalcombiningclass': get_canonical_combining_class_property,
    'numerictype': get_numeric_type_property,
    'numericvalue': get_numeric_value_property,
    'joiningtype': get_joining_type_property,
    'joininggroup': get_joining_group_property,
    'graphemeclusterbreak': get_grapheme_cluster_break_property,
    'linebreak': get_line_break_property,
    'sentencebreak': get_sentence_break_property,
    'wordbreak': get_word_break_property,
    'nfcquickcheck': get_nfc_quick_check_property,
    'nfdquickcheck': get_nfd_quick_check_property,
    'nfkcquickcheck': get_nfkc_quick_check_property,
    'nfkdquickcheck': get_nfkd_quick_check_property,
    'verticalorientation': get_vertical_orientation_property,
}


def _is_property_name(name: str) -> bool:
    """Check if a name is a property that can be given a value (`name=value`)."""

    return _is_binary(name) or alias.unicode_alias['_'].get(name, name) in _ENUMERATED_PROPERTIES


def get_unicode_property(prop: str, value: str | None = None, mode: int = MODE_UNICODE) -> str:
    """Retrieve the Unicode category from the table."""

    if value is not None:

        negate = prop.startswith('^')
        name = _strip_is(prop[1:] if negate else prop, _is_property_name)

        # Normalize binary true/false input so we can handle it properly
        if _is_binary(name):
            if value in ('n', 'no', 'f', 'false'):
                negate = not negate
            elif value not in ('y', 'yes', 't', 'true'):
                raise ValueError(f"'{value}' is not a valid value for the binary property '{prop}'")

            return get_binary_property('^' + name if negate else name, mode)

        if negate:
            value = '^' + value

        name = alias.unicode_alias['_'].get(name, name)
        try:
            if name == 'generalcategory':
                value = _strip_is(value, lambda v: _general_category_name(v) is not None)
            get_property = _ENUMERATED_PROPERTIES.get(name)
            if get_property is None:
                raise ValueError(f"'{prop}={value}' does not have a valid property name")
            return get_property(value, mode)
        except Exception as e:
            raise ValueError(f"'{prop}={value}' does not appear to be a valid property") from e

    try:
        return get_gc_property(prop, mode)
    except Exception:
        pass

    try:
        return get_script_extension_property(prop, mode)
    except Exception:
        pass

    try:
        return get_binary_property(prop, mode)
    except Exception:
        pass

    try:
        return get_block_property(prop, mode)
    except Exception:
        pass

    try:
        return get_is_property(prop, mode)
    except Exception:
        pass

    try:
        return get_in_property(prop, mode)
    except Exception:
        pass

    raise ValueError(f"'{prop}' does not appear to be a valid property")


def get_unicode_property_parts(prop: str, value: str | None = None, mode: int = MODE_UNICODE) -> tuple[str, bool]:
    """
    Retrieve the characters of a Unicode property without its negation, and whether it is negated.

    A property is negated when it is an inverse property (`^name`). With the characters of the property itself,
    a negated property can be expressed as a negated character set (`[^...]`), which case-insensitive matching
    handles correctly, unlike a set of the characters outside the property.

    A binary property with a false value (`name=no`) is not a negation: it is the set of characters with that
    value, as it is in Regex.
    """

    negate = prop.startswith('^')
    if negate:
        prop = prop[1:]
    return get_unicode_property(prop, value, mode), negate


def get_general_category_value(prop: str, value: str | None = None) -> tuple[str, bool] | None:
    """
    Get the short name of a General Category value and whether it is negated, or `None` if it isn't one.

    The property and value must be normalized (lowercase, with `[ -_]` removed). For example, `uppercaseletter`
    and `lu` give `('lu', False)`, `^l` gives `('l', True)`, and `gc` with the value `lu` gives `('lu', False)`.
    Names are resolved as `get_unicode_property` does: an initial `is` is allowed on the property name and on the
    value (`isgc` with `islu`), and an unqualified name is a General Category value if it is a valid one, or if
    it is one with an initial `is` (`islu`) and isn't the name of another kind of property.
    """

    negate = prop.startswith('^')
    name = prop[1:] if negate else prop

    if value is not None:
        name = _strip_is(name, _is_property_name)
        if alias.unicode_alias['_'].get(name, name) != 'generalcategory':
            return None
        category = _general_category_name(_strip_is(value, lambda v: _general_category_name(v) is not None))
        return (category, negate) if category is not None else None

    category = _general_category_name(name)
    if category is None and name.startswith('is'):
        # An initial `is` is only considered after the name as written is tried as every other kind of property.
        for get_property in (get_script_extension_property, get_binary_property, get_block_property):
            try:
                get_property(name)
            except Exception:
                continue
            # No property name currently begins with `is` (see the test `test_is_prefix_unambiguous`).
            return None  # pragma: no cover
        category = _general_category_name(name[2:])
    return (category, negate) if category is not None else None


def _resolves(get_property: Callable[[str], str], name: str) -> bool:
    """Check if a name resolves with the given property getter."""

    try:
        get_property(name)
    except Exception:
        return False
    return True


def get_binary_property_value(prop: str, value: str | None = None) -> tuple[str, bool] | None:
    """
    Get the name of a binary property and whether it is negated, or `None` if it isn't one.

    The property and value must be normalized (lowercase, with `[ -_]` removed). Names are resolved as
    `get_unicode_property` does, and the name returned is the one in the binary property table, with aliases
    resolved: `alpha` gives `('alphabetic', False)`, and `^isalpha` or `alpha` with the value `no` give
    `('alphabetic', True)`.
    """

    negate = prop.startswith('^')
    name = prop[1:] if negate else prop

    if value is not None:
        name = _strip_is(name, _is_property_name)
        if not _is_binary(name):
            return None
        if value in ('n', 'no', 'f', 'false'):
            negate = not negate
        elif value not in ('y', 'yes', 't', 'true'):
            return None
    elif _general_category_name(name) is not None or _resolves(get_script_extension_property, name):
        # General Category and Script Extensions are tried before Binary.
        return None
    elif not _is_binary(name):
        # An `Is` form, which is only tried after Block, and tries General Category and Script first.
        base = name[2:]
        if (
            not name.startswith('is') or _resolves(get_block_property, name) or
            _general_category_name(base) is not None or
            alias.unicode_alias['script'].get(base, base) in _script_extension_names() or
            not _is_binary(base)
        ):
            return None
        name = base

    return alias.unicode_alias['binary'].get(name, name), negate


def _script_extension_names() -> dict[str, str]:
    """Get the Script Extensions table."""

    from .unidata import scriptextensions as scx

    return scx.unicode_script_extensions
