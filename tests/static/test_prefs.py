# SPDX-License-Identifier: LGPL-2.1-or-later
"""The settings have one home: no other module looks up the theme or reads a setting with a default of its own."""
import ast
import re
import unittest

from project import ROOT, name, read

SOURCE = ast.parse(read("blueslate_prefs.py"))


def constant(wanted):
    return next(ast.literal_eval(n.value) for n in SOURCE.body
                if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == wanted)


DEFAULTS, RANGES, CHOICES = constant("DEFAULTS"), constant("RANGES"), constant("CHOICES")


class Preferences(unittest.TestCase):
    def test_nobody_else_reads_them(self):
        keys = "|".join(("Theme", *DEFAULTS))
        direct = re.compile(rf"\b(?:Get|Set|Rem)(?:Bool|Int|String)\(\s*f?[\"'](?:{keys})[\"']")
        modules = [p for p in [ROOT / "InitGui.py", *ROOT.glob("blueslate_*.py")] if p.name != "blueslate_prefs.py"]
        self.assertGreater(len(modules), 10)
        found = [f"{name(p)}:{n}" for p in modules for n, line in enumerate(read(p).splitlines(), 1)
                 if direct.search(line)]
        self.assertEqual(found, [])

    def test_imports_no_other_module(self):
        imported = [a.name for n in ast.walk(SOURCE) if isinstance(n, ast.Import) for a in n.names]
        imported += [n.module for n in ast.walk(SOURCE) if isinstance(n, ast.ImportFrom)]
        self.assertEqual(imported, ["FreeCAD"])

    def test_defaults_are_possible_values(self):
        self.assertEqual(set(RANGES), {k for k, v in DEFAULTS.items() if type(v) is int})
        for key, (low, high) in RANGES.items():
            self.assertTrue(low <= DEFAULTS[key] <= high, key)
        for key, choices in CHOICES.items():
            self.assertIn(DEFAULTS[key], choices)


if __name__ == "__main__":
    unittest.main()
