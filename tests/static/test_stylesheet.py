# SPDX-License-Identifier: LGPL-2.1-or-later
"""The stylesheets are identical, and everything they refer to exists in both themes."""
import re
import unittest

from project import ROOT, THEMES, read

FROM_FREECAD = {"ThemeAccentColor1", "BackgroundColor"}


def qss(theme):
    return read(f"{theme}/Blueslate.qss")


def parameters(theme):
    found = re.findall(r'^([A-Za-z0-9]+):[ \t]*"?([^"\n]*)"?', read(f"{theme}/parameters/{theme}.yaml"), re.M)
    return dict(found)


class Stylesheet(unittest.TestCase):
    def test_both_copies_are_identical(self):
        dark, light = ((ROOT / t / "Blueslate.qss").read_bytes() for t in THEMES)
        self.assertTrue(dark == light, "The two Blueslate.qss files differ")

    def test_parameters_are_defined(self):
        for theme in THEMES:
            with self.subTest(theme):
                used = set(re.findall(r"@([A-Za-z0-9]+)", qss(theme))) - FROM_FREECAD
                self.assertEqual(sorted(used - set(parameters(theme))), [])

    def test_images_exist(self):
        for theme in THEMES:
            with self.subTest(theme):
                values = parameters(theme)
                wanted = set(re.findall(r"qss:(blueslate_images/[^)\"'\s]+)", qss(theme)))
                self.assertGreater(len(wanted), 10)
                paths = (re.sub(r"@([A-Za-z0-9]+)", lambda m, values=values: values[m[1]], w) for w in wanted)
                self.assertEqual(sorted(p for p in paths if not (ROOT / theme / p).is_file()), [])


if __name__ == "__main__":
    unittest.main()
