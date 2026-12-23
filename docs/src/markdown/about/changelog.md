---
icon: lucide/scroll-text
---
# Changelog

## Unreleased

-   **FIX**: Fix a digit in a replace template becoming part of the group reference before it when only case back
    references separate them (`\1\E1`, `\1\c1`, or `\1\L1\E`), which either replaced with the wrong group or raised an
    error.
-   **FIX**: Fix centering in format replace templates (`{1:*^5}`) putting the odd fill character on the left for some
    widths, where format strings put it on the right.
-   **FIX**: `bre`: Fix the fractional values of the `Numeric_Value` property (`\p{nv=1/2}`) always raising a
    `PatternError`.
-   **FIX**: `bre`: `\p{nv=-1/2}` now matches `U+0F33`, the only character with a negative numeric value. The sign is no
    longer ignored in `Numeric_Value`, so negative values that no character has (`\p{nv=-1}`), and misplaced signs
    (`\p{nv=--1/2}`, `\p{nv=1/-2}`), are now an error.
-   **FIX**: `bre`: Fix global flags raising a `PatternError` when they follow other global flags, comments, or
    whitespace ignored due to `VERBOSE` at the start of a pattern (`(?i)(?s)a.b`), all of which Re accepts.
-   **FIX**: `bregex`: Fix global flags raising a `PatternError` when they follow other flags, comments, or whitespace
    ignored due to `VERBOSE` at the start of a pattern (`(?i)(?V1)[a-z--b]`). Conflicting versions (`(?V1)(?V0)`) now
    raise the `ValueError` that Regex raises.
-   **FIX**: Fix a digit at the start of quoted text (`\1\Q1\E`) becoming part of the group reference or octal escape
    before the quotes in search patterns.

## 8.3.3

-   **FIX**: `bre`: Fix inverse POSIX classes (`[[:^digit:]]`, `[[:^xdigit:]]`, `[[:^alnum:]]`, and `[[:^punct:]]`)
    using the Unicode standard form of the property instead of the POSIX compatibility form that `[[:digit:]]` and the
    others use.
-   **FIX**: Fix `\N{...}` raising a `TypeError` instead of `PatternError` when given the name of a named character
    sequence (`\N{KEYCAP NUMBER SIGN}`), which is not the name of a character and which Re also rejects.
-   **FIX**: `bre`: Fix `L&`, the terse form of the General Category `Cased_Letter` that is listed beside `LC`, raising
    a `PatternError` in Unicode properties (`\p{L&}`) instead of matching the same characters as `LC`.
-   **FIX**: Fix replace templates raising a `PatternError` for group names that are not ASCII (`\g<café>` or
    `{café}`), which are valid identifiers that Re and Regex accept. As Re does since Python 3.12, `bre` still requires
    ASCII group names in byte strings.

## 8.3.2

-   **FIX**: `bre`: Fix negated character sets containing negated Unicode properties or POSIX classes (such as
    `[^A\P{Lu}]+` or `[^\P{Lu}\P{ASCII}]*`) so quantifiers apply to the whole set rather than only its final class.
-   **FIX**: `bre`: Fix a short octal escape in a character set merging with the digits that follow it when what is
    between them matches nothing (`[\10\P{ASCII}1]`), or when a property that starts with digits follows it
    (`[\10\p{Nd}]`).
-   **FIX**: `bre`: Fix a literal `-` in a byte string character set forming a range when it follows a range of named
    characters beyond the byte range (`[-\N{SNOWMAN}-\N{SNOWFLAKE}-Z]`).
-   **FIX**: `bre`: Character sets that contain negated properties and other members are now usually a single set when
    not using `IGNORECASE`, which is much faster to match when repeated.

## 8.3.1

-   **FIX**: Fix a null escape (`\0` or `\00`) at the end of a replace template being treated as a group reference
    and raising an error.

## 8.3

-   **NEW**: `bre`: Add the binary properties `Any`, `Assigned`, and `ASCII`, which UTS \#18 requires but the Unicode
    Character Database does not define. `ASCII` was previously only available as an alias of the `Basic_Latin` block.
-   **NEW**: `bre`: Allow an initial `Is` on General Category values (`\p{IsLu}` or `\p{gc=IsLu}`) and on property names
    (`\p{IsGC=Lu}` or `\p{IsAlphabetic=Yes}`), as Unicode allows, per UAX \#44.
-   **FIX**: `bre`: Fix the inverse of the `No_Block` block property (`\P{No_Block}`) not including the
    Supplementary Private Use Area blocks (`U+F0000` to `U+10FFFF`).
-   **FIX**: `bre`: Fix negated Unicode properties and POSIX classes (`\P{Lu}`, `\p{^Lu}`, `[[:^upper:]]`) matching
    both cases of the characters in the property when using `IGNORECASE`. Character sets that contain negated
    properties are now expressed as alternatives (`[a\P{Lu}]` becomes `(?:[a]|[^...])`).
-   **FIX**: `bre`: Fix an error when negating a binary property alias that has a value (`\P{Alpha=No}`).

## 8.2.1

-   **FIX**: Reject compiled replace templates from another search pattern in compiled search objects,
    matching module-level substitutions and preventing incorrect capture references.
-   **FIX**: `bre`: Fix a `-` after a POSIX class in a character set sometimes forming a range (`[[:blank:]-z]`).
-   **FIX**: `bre`: Fix an escaped `-` before a POSIX or Unicode class in a character set being turned into a
    range operator (`[\-\p{N}]`).
-   **FIX**: `bre`: Fix `^` being treated as a negation when it follows properties in a character set that match
    nothing, such as `\p{Han}` in a byte string (`[\p{Han}^a]`).
-   **FIX**: `bre`: Fix ranges in byte string character sets with a named character beyond the byte range
    (`[a-\N{CJK UNIFIED IDEOGRAPH-4E00}]`). They now match Regex: a range that ends beyond the byte range includes
    everything up to `\xff`, and a range that starts beyond it matches nothing, or is an error if it is reversed.
-   **FIX**: `bre`: Fix a literal `^` after the negating `^` in a character set (`[^^]`) causing an unterminated
    character set error.
-   **FIX**: `bregex`: Fix finding the end of character sets, which could cause false errors or wrongly handle what
    follows a set (such as `\R`, groups, or verbose comments). Character sets now follow Regex's own rules:
    -   POSIX classes are recognized in byte strings, and with qualified names or values (`[[:script=latin:]]`).
    -   In V1, a `]` directly after a set operator is a literal (`[\w--]]`).
    -   A literal `^` after the negating `^` (`[^^]`) no longer causes an unterminated character set error.
-   **FIX**: `bregex`: POSIX classes in character sets are no longer rewritten before being passed to Regex.

## 8.2

-   **NEW**: Drop Python 3.10.
-   **FIX**: Fix error in replace templates when casing a character escape gives two characters (`\C\xdf\E`).
-   **FIX**: Fix wrong text or errors when case conversion of a `\x` escape exceeds the byte range in replace templates.
-   **FIX**: Fix an empty format specification (`{1:}`) raising an error in format replace templates.
-   **FIX**: Fix Unicode properties, such as general category `\p{L}` and `\p{Bidi_Class=L}`, not matching ideographs,
    Hangul syllables, and other characters Unicode defines as ranges.
-   **FIX**: Fix `\g<...>` references in replace templates silently dropping invalid characters in a group name
    instead of raising an error.
-   **FIX**: Fix `\p{...}` Unicode properties rejecting the canonical dotted value form (e.g. `Age=1.1`),
    which previously only worked through the alias form (e.g. `V1_1`).
-   **FIX**: Fix issue where Unicode properties within character classes (e.g. `[x[:property:]]`) were incorrectly
    detected with `[x[l]]` (@rahul05ranjan).
-   **FIX**: Fix an undefined Unicode name in `\N{...}` raising a `KeyError` instead of `PatternError`
    (@rahul05ranjan).

## 8.1

-   **NEW**: Add official support for Python 3.15.

## 8.0

-   **NEW**: Backrefs will preemptively fail, raising a `PatternError`, if parsing and finding an unterminated character
    set (`[]`) or an unterminated subpattern (`()`). Both `re` and `regex` already do this (`re` just issues a warning
    on Python 3.10), but `backrefs` will now terminate parsing early instead of waiting for the underlying regular
    expression parsers to catch it after the fact. This will occur even on Python 3.10. If Python 3.10 behavior is
    required, please use Backrefs `7.0` until migration is possible.
-   **NEW**: Backrefs will now raise a `PatternError` in `bre` if global flag syntax is not used at the start of the
    pattern. Python `re` already does this, except on Python 3.10 where a warning is raised. Backrefs will now do this
    in `bre`, even on Python 3.10, to prevent backtracking in Backrefs' parser when global flags are redefined. If the
    old behavior is required, please use `7.0` until migration is possible.
-   **NEW**: Backrefs will now raise a `PatternError` in `bregex` if a global flag is not used at the start of the
    pattern. This does not affect inline flags that use the global syntax (e.g. `(?i)`) as `regex` allows this to be
    scoped to subpatterns (`(...)`) and affects the pattern after its insertion whether in a subpattern or outside a
    subpattern. While regex doesn't specifically restrict global flag insertion, only the last instance takes effect,
    Backrefs requires these global flags to be declared at the beginning of the pattern to prevent backtracking when
    parsing the pattern. If the old behavior is required, please use `7.0` until migration is possible.
-   **NEW**: Various `ValueError` and `SyntaxError` that used to be raised by the `bre` or `bregex` parser are now
    raised as `backrefs.util.PatternError`.
-   **FIX**: Fixes in `bregex` related to `regex` handling of inline flags using global syntax.

## 7.0

-   **BREAK**: Remove deprecated `\e` and `\h` support.
-   **NEW**: Drop Python 3.9 support.
-   **NEW**: Lazy load Unicode tables as required.
-   **FIX**: Fix bad name for value for Joining Group, which was previously `non_joining`, but should have been
   `no_joining_group`.
-   **FIX**: Update Unicode script to handle unexpected changes in alias of non-explicit value names.

## 6.2

-   **NEW** Add alias `prefixmatch` for `match` in both `bre` and `bregex`.

## 6.1

-   **NEW**: Include Unicode 17 zip for early Python 3.15 usage, though Python 3.15 functionality is not guaranteed.
-   **FIX**: Fix issues with regex imports in later versions.

## 6.0.1

-   **FIX**: Fix a regression that created an ASCII binary property that would override the ASCII block property.

## 6.0

-   **NEW**: POSIX character classes will now always use POSIX compatibility rules instead of Unicode standard rules,
    if any are specified in the Unicode specification. The affected character classes are: `[[:alnum:]]`, `[[:digit:]]`,
    `[[:xdigit:]]`, and  `[[:punct:]]`. To explicitly use standard Unicode rules for these compatibility properties, use
    the Unicode property form instead: `[\p{Alnum}]`, `[\p{Digit}]`, `[\p{Punct}]`, or `[\p{XDigit}]`. This has changed
    to ensure no confusion for users expecting compatible POSIX style character class properties.
-   **FIX**: Scoped ASCII/Unicode flags (`(?a:pattern)`/`(?u:pattern)`) should be respected for Unicode properties in
    `bre` and will ensure ASCII or Unicode range if used.
-   **FIX**: Fix issues related to detecting disabled scoped flags.

## 5.9

-   **NEW**: Add support for Python 3.14.
-   **ENHANCE**: Switch to deploying with PyPI's "Trusted Publisher".

## 5.8

-   **NEW**: Drop Python 3.8.
-   **FIX**: Deprecation warnings.

## 5.7

-   **NEW**: Add support for Python 3.13 beta.

## 5.6.post1

-   **Fix**: Update project metadata to indicate Python 3.12 support.

## 5.6

-   **NEW**: Officially support Python 3.12.

## 5.5.1

-   **FIX**: Fix some flag issues in `bregex`.

## 5.5

-   **NEW**: `\e` and `\h` have both been deprecated. Please migrate to using `\x1b` and `\p{Horiz_Space}` in their
    respective place.
-   **FIX**: Fix flag issue with `sub` functions.

## 5.4

-   **NEW**: Officially support Python 3.11.
-   **NEW**: Add to Bre compatible custom Unicode properties `\p{Vert_Space}` and `\p{Horiz_Space}` that match Regex's
    new custom properties. This helps to expose vertical space shorthand that was not previously present.

## 5.3

-   **NEW**: Drop Python 3.6 support.
-   **NEW**: Update build backend to use Hatch.

## 5.2

-   **NEW**: Add type annotations.
-   **FIX**: Re format replacement captures behave more like Regex in that you can technically index into the captures
    of a given group in Re, but in Re there is only ever one or zero captures. Documentation was never really explicit
    on what one should expect if indexing a group in Re occurred. The documentation seemed to vaguely insinuate that it
    would behave like a Regex capture list, just with one or zero values in the list. In reality, the value was a simple
    string or `None`. This caused a bug in some cases where you'd have `None` inserted for a group if a group was
    optional, but referenced in the replacement template. Now the implementation matches the description in the
    documentation with the documentation now being more explicit about behavior.
-   **FIX**: Match Re and Regex handling when doing a non-format replacement that references a group that is present in
    the search pattern but has no actual captures. Such a case should not fail, but simply return an empty string for
    the group.
-   **FIX**: Format replacements that have groups with no captures will yield an empty string as the only capture as
    long as the user does not try to index into any captures as there are no actual captures. This behavior was a bug in
    Regex that we duplicated and should now be fixed in the latest Regex (mrabarnett/mrab-regex#439) as well as in
    Backrefs.

## 5.1

-   **NEW**: Add support for Python 3.10.

## 5.0.1

-   **FIX**: Fix wheel names.

## 5.0

-   **NEW**: Significant improvements to Unicode handling. A lot of testing was implemented to catch existing bugs and
    to improve result.
-   **NEW**: POSIX style properties now handle all existing Unicode properties.
-   **NEW**: POSIX properties now follow the [Unicode specification for POSIX compatibility][unicode-posix].
    Read the [documentation](../refs.md#posix-character-classes) to learn more.
-   **NEW**: Unicode properties are now sensitive to the `ASCII` flag and will properly restrict the range of properties
    to the ASCII range even in Unicode strings.
-   **NEW**: Removed the old deprecated search references: `\l`, `\L`, `\c`, and `\C`. These are available in various
    other forms: `[[:lower:]]`, `\p{lower}`, etc.
-   **NEW**: To reduce conflicts of naming, Binary properties are evaluated before Block properties when using short
    names. Block has conflicts with some other properties of various types, using short names for blocks is discouraged.
-   **FIX**: Numerous fixes to existing Unicode properties: missing values, incorrect values, etc.

## 4.6

- **NEW**: Provide wheels for all officially supported versions of Python.

## 4.5

-   **NEW**: Added new back reference `\h` to Re. To get similar functionality with Regex, users must update to the
    latest Regex release.

## 4.4

-   **NEW**: Added the following binary properties for Unicode 13.0 support (Python 3.9): `emoji`, `emojicomponent`,
    `emojimodifier`, `emojimodifierbase`, and `emojipresentation`. Associated aliases are also included: `ecomp`,
    `emod`, `ebase`, and `epres`.

## 4.3

-   **NEW**: Install Regex library along Backrefs via `pip install backrefs[extras]`.
-   **NEW**: Remove `version` and `__version__` and remove associated deprecation code.

## 4.2.1

-   **FIX**: Fix Python 3.8 installation issue due to Unicode bundle having an incorrect encoding in some files.

## 4.2

-   **NEW**: Deprecate the **search** references `\l`, `\L`, `\c`, and `\C`. The POSIX alternatives (which these were
    shortcuts for) should be used instead: `[[:lower:]]`, `[[:^lower:]]`, `[:upper:]]`, and `[[:^upper:]]` respectively.
-   **NEW**: Formally drop support for Python 3.4.

## 4.1.1

-   **FIX**: Later pre-release versions of Python 3.8 will support Unicode 12.1.0.

## 4.1

-   **NEW**: Add official support for Python 3.8.
-   **NEW**: Vendor the `Pep562` library instead of requiring as a dependency.
-   **NEW**: Input parameters accept `*args` and `**kwargs` instead of specify every parameter in order to allow
    Backrefs to work even when the Re or Regex API changes. Change was made to support new Regex `timeout` parameter.

## 4.0.2

-   **FIX**: Fix compatibility issues with latest Regex versions.

## 4.0.1

-   **FIX**: Ensure that when generating the Unicode property tables, that the property files are read in with `UTF-8`
    encoding.

## 4.0

-   **NEW**: Drop support for new features in Python 2. Python 2 support is limited to the 3.X.X series and will only
    receive bug fixes up to 2020. All new features moving forward will be on the 4.X.X series and will be for Python 3+
    only.

## 3.6

-   **NEW**: Make version available via the new, and more standard, `__version__` attribute and add the
    `__version_info__` attribute as well. Deprecate the old `version` and `version_info` attribute for future removal.

## 3.5.2

-   **FIX**: Include zip for Unicode 11 (Python 3.7) to make installation more reliable.

## 3.5.1

-   **FIX**: POSIX character classes should not be part of a range.
-   **FIX**: Replace string casing logic properly follows other implementations like Boost etc. `\L`, `\C`, and `\E`
    should all terminate `\L`, and `\C`. `\l` and `\c` will be ignored if followed by `\C` or `\L`.

## 3.5

-   **NEW**: Use a more advanced format string implementation that implements all string features, included those found
    in `format_spec`.
-   **FIX**: Relax validation so not to exclude valid named Unicode values.
-   **FIX**: Caching issues where byte string patterns were confused with Unicode patterns.
-   **FIX**: More protection against using conflicting string type combinations with search and replace.

## 3.4

-   **NEW**: Add support for generic line breaks (`\R`) to Re.
-   **NEW**: Add support for an overly simplified form of grapheme clusters (`\X`) to Re. Roughly equivalent to
    `(?>\PM\pM*)`.
-   **NEW**: Add support for `Vertical_Orientation` property for Unicode 10.0.0 on Python 3.7.

## 3.3

-   **NEW**: Add support for `Indic_Positional_Category`\\`Indic_Matra_Category` and `Indic_Syllabic_Category`
    properties.

## 3.2.1

-   **FIX**: `Bidi_Paired_Bracket_type` property's `None` value should be equivalent to all characters that are not
    `open` or `close` characters.

## 3.2

-   **NEW**: Add support for `Script_Extensions` Unicode properties (Python 3 only as Python 2, Unicode 5.2.0 does not
    define these). Can be accessed via `\p{scripts_extensions: kana}` or `\p{scx: kana}`.
-   **NEW**: When defining scripts with just their name `\p{Kana}`, use `Script_Extensions` instead of `Scripts`. To get
    `Scripts` results, you must specify `\p{scripts: kana}` or `\p{sc: scripts}`.
-   **NEW**: Add `Bidi_Paired_Bracket_Type` Unicode property (Python 3.4+ only).
-   **NEW**: Add support for `IsBinary` for binary properties: `\p{IsAlphabetic}` == `\p{Alphabetic: Y}`.
-   **FIX**: Tweaks/improvements to string iteration.

## 3.1.2

-   **FIX**: Properly escape any problematic characters in Unicode tables.

## 3.1.1

-   **FIX**: `bregex.compile` now supports additional keyword arguments for named lists like `bregex.compile_search`
    does.

## 3.1

-   **NEW**: Start and end word boundary back references are now specified with `\m` and `\M` like Regex does.  `\<` and
    `\>` have been removed from Regex.
-   **FIX**: Escaped `\<` and `\>` are no longer processed as Re is known to escape these in versions less than Python
    3.7.

## 3.0.5

-   **FIX**: Process non raw string equivalent escaped Unicode on Python 2.7.
-   **FIX**: Compiled objects should return the pattern string, not the pattern object via the property `pattern`.

## 3.0.4

-   **FIX**: Formally enable Python 3.7 support.
-   **FIX**: Tweak to Unicode wide character handling.

## 3.0.3

-   **FIX**: Compiled search and replace objects should be hashable.
-   **FIX**: Handle cases where a new compiled pattern object is passed back through compile functions.

## 3.0.2

-   **FIX**: Bregex purge was calling Re's purge instead of Regex's purge.

## 3.0.1

-   **FIX**: Do not accidentally `\.` as a group in replace strings (don't use `isdigit` string method).
-   **FIX**: Group names can start with `_` in replace strings.
-   **FIX**: Do not rely on Re for parsing string.
-   **FIX**: Match behavior in `\g<group>` parsing better.
-   **FIX**: Raise some exceptions in a few places we weren't.

## 3.0

-   **NEW**: Added new `compile` function that returns a pattern object that feels like Re's and Regex's pattern object.
-   **NEW**: Add some caching of search and replace patterns.
-   **NEW**: Completely refactored algorithm for search and replace pattern augmentation.
-   **NEW**: Add support for `\e` for escape character `\x1b` in both Re and Regex.
-   **NEW**: Add support for `\R` for generic newlines in the Regex module (Regex only).
-   **NEW**: Support Unicode property form `\pP` and `\PP`.
-   **NEW**: Add support for properly handling per group, scoped verbose flags in the preprocess step (Regex).
-   **NEW**: Handle `(?#comments)` properly in the preprocess step.
-   **NEW**: Add support for `\N` in byte strings (characters out of range won't be included).
-   **NEW**: Add support for `\p` and `\P` in byte strings (characters out of range won't be included).
-   **NEW**: Add support for `\<` and `\>` word boundary escapes.
-   **FIX**: Missing block properties on narrow systems when the property starts beyond the narrow limit.
-   **FIX**: Fix issue where an invalid general category could sometimes pass and return no characters.
-   **FIX**: Fix `\Q...\E` behavior so it is applied first as a separate step. No longer avoids `\Q...\E` in things like
    character groups or comments.
-   **FIX**: Flag related parsing issues in Regex and Re Python 3.6+.

## 2.2

-   **NEW**: Proper support for `\N{Unicode Name}`.
-   **FIX**: Incomplete escapes will not be passed through, but will instead throw an error. For instance `\p` should
    only be passed through if it is complete `\p{category}`.  Python 3.7 will error on this if we pass it through, and
    Python 3.6 will generate warnings.  We should just consistently fail on it for all Python versions.

## 2.1

-   **NEW**: Handle Unicode and byte notation in Re replace templates.
-   **NEW**: Rework algorithm to handle replace casing back references in Python 3.7 development builds in preparation
    for Python 3.7 release.
-   **NEW**: Add support for case back references when using the Regex module's `subf` and `subfn`.
-   **NEW**: Add new convenience method `expandf` to Regex that can take a format string and apply format style replaces.
-   **NEW**: Add `FORMAT` flag to `compile_replace` to apply format style replaces when applicable.
-   **NEW**: Add the same support that Regex has in relation to format style replacements to Re.
-   **NEW**: Compiled replacements are now immutable.
-   **NEW**: Various logic checking proper types and values.
-   **FIX**: Fix octal/group logic in Regex and Re.
-   **FIX**: Fix issue dealing with trailing backslashes in replace templates.

## 2.0

-   **NEW**: First attempt at bringing Python 3.7 support, fixing back reference logic, and adding new back reference.
    Released and then removed due to very poor behavior.

## 1.0.2

-   **FIX**: Issues related to downloading Unicode data and Unicode table generation. Include Unicode data in release.

## 1.0.1

-   **FIX**: Fixes for Python 3.6.

## 1.0

-   **NEW**: Initial release.
