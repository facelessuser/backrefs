"""Test `Binary`."""
import unittest
import re
from backrefs import uniprops
from backrefs.uniprops.unidata import binary
from backrefs.uniprops.unidata import alias


class TestBinary(unittest.TestCase):
    """Test `Binary` access."""

    def test_table_integrity(self):
        """Test that there is parity between Unicode and ASCII tables."""

        re_key = re.compile(r'^\^?[a-z0-9./]+$')

        keys1 = set(binary.unicode_binary.keys())
        keys2 = set(binary.ascii_binary.keys())

        # Ensure all keys are lowercase (only need to check Unicode as the ASCII keys must match the Unicode later)
        for k in keys1:
            self.assertTrue(re_key.match(k) is not None)

        # Ensure the same keys are in both the Unicode table as the ASCII table
        self.assertEqual(keys1, keys2)

        # Ensure each positive key has an inverse key
        for key in keys1:
            if not key.startswith('^'):
                self.assertTrue('^' + key in keys1)

    def test_binary(self):
        """Test `Binary` properties."""

        for k, v in binary.unicode_binary.items():
            result = uniprops.get_unicode_property(k)
            self.assertEqual(result, v)

    def test_binary_ascii(self):
        """Test `Binary` properties."""

        for k, v in binary.ascii_binary.items():
            result = uniprops.get_unicode_property(k, mode=uniprops.MODE_NORMAL)
            self.assertEqual(result, v)

    def test_binary_binary(self):
        """Test `Binary` ASCII properties."""

        for k, v in binary.ascii_binary.items():
            result = uniprops.get_unicode_property(k, mode=uniprops.MODE_ASCII)
            self.assertEqual(result, uniprops.fmt_string(v, True))

    def test_binary_true(self):
        """Test binary Category with a value."""

        result = uniprops.get_unicode_property('alphabetic', 'true')
        self.assertEqual(result, binary.unicode_binary['alphabetic'])

    def test_binary_t(self):
        """Test binary Category with a value."""

        result = uniprops.get_unicode_property('alphabetic', 't')
        self.assertEqual(result, binary.unicode_binary['alphabetic'])

    def test_binary_yes(self):
        """Test binary Category with a value."""

        result = uniprops.get_unicode_property('alphabetic', 'yes')
        self.assertEqual(result, binary.unicode_binary['alphabetic'])

    def test_binary_y(self):
        """Test binary Category with a value."""

        result = uniprops.get_unicode_property('alphabetic', 'y')
        self.assertEqual(result, binary.unicode_binary['alphabetic'])

    def test_binary_true_inverted(self):
        """Test binary Category with an inverted value."""

        result = uniprops.get_unicode_property('^alphabetic', 'true')
        self.assertEqual(result, binary.unicode_binary['^alphabetic'])

    def test_binary_false(self):
        """Test false."""

        result = uniprops.get_unicode_property('alphabetic', 'false')
        self.assertEqual(result, binary.unicode_binary['^alphabetic'])

    def test_binary_f(self):
        """Test short false."""

        result = uniprops.get_unicode_property('alphabetic', 'f')
        self.assertEqual(result, binary.unicode_binary['^alphabetic'])

    def test_binary_no(self):
        """Test no."""

        result = uniprops.get_unicode_property('alphabetic', 'no')
        self.assertEqual(result, binary.unicode_binary['^alphabetic'])

    def test_binary_n(self):
        """Test short no."""

        result = uniprops.get_unicode_property('alphabetic', 'n')
        self.assertEqual(result, binary.unicode_binary['^alphabetic'])

    def test_binary_false_inverted(self):
        """Test inverted false."""

        result = uniprops.get_unicode_property('^alphabetic', 'false')
        self.assertEqual(result, binary.unicode_binary['alphabetic'])

    def test_bad_binary(self):
        """Test binary property with bad value."""

        with self.assertRaises(ValueError):
            uniprops.get_unicode_property('alphabetic', 'bad')

    def test_alias(self):
        """Test aliases."""

        # Test aliases for values
        for k, v in alias.unicode_alias['binary'].items():
            result1 = uniprops.get_unicode_property(k, 't')
            result2 = uniprops.get_unicode_property(v, 't')
            self.assertEqual(result1, result2)

    def test_alias_detect(self):
        """Test aliases."""

        # Test aliases for values
        for k, v in alias.unicode_alias['binary'].items():
            result1 = uniprops.get_unicode_property(k)
            result2 = uniprops.get_unicode_property(v)
            self.assertEqual(result1, result2)

    def test_isbinary_detect(self):
        """Test detection of `Binary` properties."""

        for k, v in binary.unicode_binary.items():
            if k.startswith('^'):
                k = '^is' + k[1:]
            else:
                k = 'is' + k
            result = uniprops.get_unicode_property(k)
            self.assertEqual(result, v)

    def test_isalias_detect(self):
        """Test aliases."""

        # Test aliases for values
        for k, v in alias.unicode_alias['binary'].items():
            is_k = 'is' + k
            is_v = 'is' + v
            result1 = uniprops.get_unicode_property(is_k)
            result2 = uniprops.get_unicode_property(is_v)
            self.assertEqual(result1, result2)

    def test_uts18_properties(self):
        """Test the UTS #18 properties that are not in the Unicode Character Database: `Any`, `Assigned`, `ASCII`."""

        import re._parser as parser
        from backrefs.uniprops.unidata import generalcategory

        def code_points(text):
            if not text:
                return set()
            node = parser.parse(f'[{text}]')[0]
            points = set()
            for op, av in [node] if node[0] is parser.LITERAL else node[1]:
                points.update([av] if op is parser.LITERAL else range(av[0], av[1] + 1))
            return points

        everything = set(range(0x110000))
        ascii_range = set(range(0x80))
        assigned = everything - code_points(generalcategory.unicode_properties['c']['n'])

        for table, expected in (
            (binary.unicode_binary, {'any': everything, 'assigned': assigned, 'ascii': ascii_range}),
            # `Any` is everything even in ASCII mode, as it is in Regex.
            (binary.ascii_binary, {'any': everything, 'assigned': assigned & ascii_range, 'ascii': ascii_range}),
        ):
            for name, points in expected.items():
                self.assertEqual(code_points(table[name]), points, name)
                self.assertEqual(code_points(table['^' + name]), everything - points, name)

    def test_uts18_property_forms(self):
        """Test that the UTS #18 properties can be used like other binary properties."""

        for name in ('any', 'assigned', 'ascii'):
            positive = uniprops.get_unicode_property(name)
            negative = uniprops.get_unicode_property('^' + name)
            for prop, value in (
                (name, 'yes'), (name, 't'), ('^' + name, 'no'), ('is' + name, None), ('is' + name, 'y')
            ):
                self.assertEqual(uniprops.get_unicode_property(prop, value), positive, (prop, value))
            for prop, value in ((name, 'no'), ('^' + name, None), ('^' + name, 'yes'), ('^is' + name, None)):
                self.assertEqual(uniprops.get_unicode_property(prop, value), negative, (prop, value))

    def test_binary_property_value(self):
        """Test getting the name of a binary property from any accepted form, resolved as properties are."""

        for args, expected in (
            (('alphabetic',), ('alphabetic', False)),
            (('alpha',), ('alphabetic', False)),
            (('^alpha',), ('alphabetic', True)),
            (('isalpha',), ('alphabetic', False)),
            (('^isalpha',), ('alphabetic', True)),
            (('alpha', 'yes'), ('alphabetic', False)),
            (('alpha', 'no'), ('alphabetic', True)),
            (('^alpha', 'f'), ('alphabetic', False)),
            (('isalpha', 't'), ('alphabetic', False)),
            (('posixalpha',), ('alphabetic', False)),
            (('posixword',), ('posixword', False)),
            (('space',), ('whitespace', False)),
            (('ascii',), ('ascii', False)),
            (('ascii', 'no'), ('ascii', True)),
        ):
            self.assertEqual(uniprops.get_binary_property_value(*args), expected, args)

        # Not a binary property: General Category, Script, and Block names are resolved first, as they are when
        # getting a property, and invalid values or names aren't binary properties either.
        for args in (
            ('lu',), ('digit',), ('cntrl',), ('latin',), ('islatin',), ('basiclatin',), ('inbasiclatin',), ('islu',),
            ('gc', 'lu'), ('alpha', 'maybe'), ('isisalpha',), ('xx',), ('isxx',)
        ):
            self.assertIsNone(uniprops.get_binary_property_value(*args), args)

        # The same as `get_unicode_property`
        for name in ('alpha', 'isalpha', '^alpha', 'posixalpha', 'space', 'word', 'any'):
            result = uniprops.get_binary_property_value(name)
            self.assertIsNotNone(result, name)
            prop, negated = result
            expected = uniprops.get_unicode_property(('^' if negated else '') + prop)
            self.assertEqual(uniprops.get_unicode_property(name), expected, name)

    def test_python_properties(self):
        """Test `Numeric` and `Printable`, which follow Python's `str.isnumeric()` and `str.isprintable()`."""

        import re._parser as parser
        import unicodedata
        from backrefs.uniprops.unidata import generalcategory

        def code_points(text):
            if not text:
                return set()
            node = parser.parse(f'[{text}]')[0]
            points = set()
            for op, av in [node] if node[0] is parser.LITERAL else node[1]:
                points.update([av] if op is parser.LITERAL else range(av[0], av[1] + 1))
            return points

        everything = set(range(0x110000))
        ascii_range = set(range(0x80))

        # From the Unicode data the tables are built with
        numeric = set()
        for value in ('decimal', 'digit', 'numeric'):
            numeric |= code_points(uniprops.get_unicode_property('numerictype', value))
        gc = generalcategory.unicode_properties
        other_or_separator = set()
        for major in ('c', 'z'):
            for minor, value in gc[major].items():
                if not minor.startswith('^'):
                    other_or_separator |= code_points(value)
        printable = (everything - other_or_separator) | {0x20}

        for table, limit in ((binary.unicode_binary, everything), (binary.ascii_binary, ascii_range)):
            for name, points in (('numeric', numeric & limit), ('printable', printable & limit)):
                self.assertEqual(code_points(table[name]), points, name)
                self.assertEqual(code_points(table['^' + name]), everything - points, name)

        # The same as Python, when the tables are for the Unicode version Python uses
        if f'version {unicodedata.unidata_version} ' in binary.__doc__:
            self.assertEqual(numeric, {c for c in everything if chr(c).isnumeric()})
            self.assertEqual(printable, {c for c in everything if chr(c).isprintable()})

    def test_python_property_forms(self):
        """Test that `Numeric` and `Printable` can be used like other binary properties."""

        for name in ('numeric', 'printable'):
            positive = uniprops.get_unicode_property(name)
            negative = uniprops.get_unicode_property('^' + name)
            for prop, value in ((name, 'yes'), ('^' + name, 'no'), ('is' + name, None)):
                self.assertEqual(uniprops.get_unicode_property(prop, value), positive, (prop, value))
            for prop, value in ((name, 'no'), ('^' + name, None), ('^is' + name, None)):
                self.assertEqual(uniprops.get_unicode_property(prop, value), negative, (prop, value))
