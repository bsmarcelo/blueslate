# SPDX-License-Identifier: LGPL-2.1-or-later
"""How much of the ribbon a window's size leaves."""
import unittest

import project  # noqa: F401  finds the modules
from blueslate_logic import form


class Form(unittest.TestCase):
    def test_limits_of_the_height(self):
        for now, height, wanted in ((0, 600, 0), (0, 599, 1), (1, 639, 1), (1, 640, 0), (1, 460, 1), (1, 459, 2),
                                    (2, 499, 2), (2, 500, 1), (2, 639, 1), (2, 640, 0), (0, 459, 2), (0, 0, 2)):
            self.assertEqual(form("Automatic", False, height, now), (wanted, wanted), (now, height))

    def test_width_and_modes(self):
        self.assertEqual(form("Automatic", True, 900, 0), (0, 1))
        self.assertEqual(form("Automatic", True, 440, 0), (2, 2))
        self.assertEqual(form("Always", True, 900, 0), (0, 1))
        self.assertEqual(form("Always", True, 440, 1), (2, 2))
        self.assertEqual(form("Never", False, 440, 0), (2, 0))

    def test_a_narrow_window_does_not_move_the_limits_of_the_height(self):
        low, _ = form("Automatic", True, 620, 0)
        self.assertEqual(form("Automatic", False, 620, low), (0, 0))


if __name__ == "__main__":
    unittest.main()
