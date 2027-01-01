# SPDX-License-Identifier: LGPL-2.1-or-later
"""Python files compile and follow the code style; XML, preference and SVG files parse."""
import unittest
import xml.parsers.expat

from project import files, name, read


class Python(unittest.TestCase):
    def test_compiles(self):
        for path in files(".py"):
            with self.subTest(name(path)):
                compile(read(path), name(path), "exec")

    def test_starts_with_the_licence_line(self):
        for path in files(".py"):
            with self.subTest(name(path)):
                first = read(path).partition("\n")[0]
                self.assertEqual(first, "# SPDX-License-Identifier: LGPL-2.1-or-later")

    def test_lines_fit_in_120_characters(self):
        long = [f"{name(p)}:{n}" for p in files(".py") for n, line in enumerate(read(p).splitlines(), 1)
                if len(line) > 120]
        self.assertEqual(long, [])


class Markup(unittest.TestCase):
    def test_well_formed(self):
        found = files(".xml", ".cfg", ".svg", ".ts")
        self.assertGreater(len(found), 2000)
        bad = []
        for path in found:
            try:
                xml.parsers.expat.ParserCreate().Parse(path.read_bytes(), True)
            except xml.parsers.expat.ExpatError as error:
                bad.append(f"{name(path)}: {error}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
