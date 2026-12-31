# SPDX-License-Identifier: LGPL-2.1-or-later
"""In Blueslate Dark, the dimensions of a sketch stand out from a part and from the empty view."""
import math
import re
import unittest

from project import read

DIMENSIONS = "ConstrainedDimColor", "NonDrivingConstrDimColor", "ExprBasedConstrDimColor"
SHADE = 0.85                                   # a face seen from the front is drawn this much darker than its colour
FREECAD_PART = (204, 204, 204)                 # of parts made without the theme


def colours(theme):
    text = read(f"{theme}/{theme}.cfg")
    return {name: tuple(int(value) >> shift & 255 for shift in (24, 16, 8))
            for name, value in re.findall(r'<FCUInt Name="(\w+)" Value="(\d+)"', text)}


def lab(colour):
    """CIE L*a*b*, in which the distance of two colours is about how different they look."""
    r, g, b = (c / 255 / 12.92 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in colour)
    xyz = ((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.9505, 0.2126 * r + 0.7152 * g + 0.0722 * b,
           (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.089)
    x, y, z = (c ** (1 / 3) if c > 0.008856 else 7.787 * c + 16 / 116 for c in xyz)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


class Dimensions(unittest.TestCase):
    def test_stand_out(self):
        found = colours("Blueslate Dark")
        part = tuple(c * SHADE for c in found["DefaultShapeColor"])
        for name in DIMENSIONS:
            for where, colour in (("part", part), ("FreeCAD's part", FREECAD_PART), ("view", found["BackgroundColor"])):
                with self.subTest(dimension=name, on=where):
                    self.assertGreater(math.dist(lab(found[name]), lab(colour)), 30)


if __name__ == "__main__":
    unittest.main()
