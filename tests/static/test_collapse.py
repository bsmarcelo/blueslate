# SPDX-License-Identifier: LGPL-2.1-or-later
"""Which side panels compact mode collapses."""
import unittest

from project import module

logic = module("logic")
BACK, ROOM, choose = logic.BACK, logic.ROOM, logic.choose
L, R = "OverlayLeft", "OverlayRight"


class Collapse(unittest.TestCase):
    def test_limits(self):
        self.assertEqual((ROOM, BACK), (600, 660))
        one = {L: 300}
        for total, before, after in ((900, [], []), (899, [], [L]), (959, [L], [L]), (960, [L], []), (930, [], []),
                                     (930, [L], [L])):
            with self.subTest(total=total, before=before):
                self.assertEqual(choose(total, one, before), set(after))

    def test_widest_first(self):
        self.assertEqual(choose(1000, {L: 250, R: 300}, []), {R})
        self.assertEqual(choose(1000, {L: 300, R: 250}, []), {L})
        self.assertEqual(choose(1000, {L: 300, R: 300}, []), {L})
        self.assertEqual(choose(800, {L: 300, R: 300}, []), {L, R})

    def test_last_to_go_comes_back_first(self):
        both = {L: 300, R: 300}
        self.assertEqual(choose(959, both, [L, R]), {L, R})
        self.assertEqual(choose(960, both, [L, R]), {L})
        self.assertEqual(choose(1259, both, [L]), {L})
        self.assertEqual(choose(1260, both, [L]), set())

    def test_odd_values(self):
        self.assertEqual(choose(300, {}, []), set())
        self.assertEqual(choose(300, {}, [L]), set())            # a panel that is gone
        self.assertEqual(choose(0, {L: 300}, []), {L})
        self.assertEqual(choose(-5, {L: 300, R: 1}, []), {L, R})
        self.assertEqual(choose(700, {L: 5000}, []), {L})        # wider than the window
        self.assertEqual(choose(10 ** 6, {L: 5000}, [L]), set())
        self.assertEqual(choose(700, {L: 0}, [L]), set())

    def test_no_flicker(self):
        """In a slow drag each side changes once in each direction, and asking again changes nothing."""
        for widths in ({L: 300}, {R: 568}, {L: 300, R: 300}, {L: 210, R: 450}, {L: 700, R: 90}):
            with self.subTest(widths):
                now, changes = set(), []
                for total in [*range(1500, 400, -1), *range(400, 1501)]:
                    new = choose(total, widths, now)
                    self.assertEqual(choose(total, widths, new), new)
                    changes += [(name, name in new) for name in widths if (name in new) != (name in now)]
                    now = new
                self.assertEqual(sorted(changes), sorted((n, on) for n in widths for on in (True, False)))


if __name__ == "__main__":
    unittest.main()
