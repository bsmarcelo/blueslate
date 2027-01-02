# SPDX-License-Identifier: LGPL-2.1-or-later
"""The calculations for the camera, the groups of the ribbon and its labels."""
import ast
import unittest

import project

logic = project.module("logic")
Rect, Size, reframe = logic.Rect, logic.Size, logic.reframe
fit_groups, group_title, two_lines = logic.fit_groups, logic.group_title, logic.two_lines
VIEW = Size(1000, 800)
WHOLE = Rect(0, 0, 1000, 800)


def seen(size, view, rect, right=0.0, up=0.0):
    """What a rectangle of a view shows: its middle in the world, and the length of its shorter side."""
    pixel = size / min(view)
    return (right + (rect.x + rect.width / 2 - view.width / 2) * pixel,
            up + (view.height / 2 - rect.y - rect.height / 2) * pixel, min(rect.width, rect.height) * pixel)


class Camera(unittest.TestCase):
    def test_nothing_moves_without_a_change(self):
        for rect in (WHOLE, Rect(300, 0, 700, 800)):
            size, right, up = reframe(40, 0.05, VIEW, rect, VIEW, rect)
            self.assertAlmostEqual(size, 40)
            self.assertAlmostEqual(right, 0)
            self.assertAlmostEqual(up, 0)

    def test_fit_beside_a_panel(self):
        """A panel of 400 pixels at the left: the model gets smaller and moves right, so the camera moves left."""
        size, right, up = reframe(80, 0.1, VIEW, WHOLE, VIEW, Rect(400, 0, 600, 800))
        self.assertAlmostEqual(size, 80 * 800 / 600)
        self.assertAlmostEqual(right, -200 * 0.1 * 800 / 600)
        self.assertAlmostEqual(up, 0)

    def test_up_is_up(self):
        """A panel at the top: the model moves down, so the camera moves up."""
        _, right, up = reframe(80, 0.1, VIEW, WHOLE, VIEW, Rect(0, 200, 1000, 600))
        self.assertAlmostEqual(right, 0)
        self.assertGreater(up, 0)

    def test_the_free_area_keeps_what_it_showed(self):
        for old, new_view, new in ((WHOLE, VIEW, Rect(300, 0, 700, 800)),
                                   (Rect(300, 0, 700, 800), Size(600, 800), Rect(300, 0, 300, 800)),
                                   (Rect(0, 50, 640, 700), Size(1700, 500), Rect(210, 0, 1200, 450)),
                                   (Rect(300, 0, 400, 800), Size(501, 1203), Rect(0, 7, 501, 1100))):
            with self.subTest(old=old, new=new):
                size, right, up = reframe(80, 80 / 800, VIEW, old, new_view, new)
                for before, after in zip(seen(80, VIEW, old), seen(size, new_view, new, right, up), strict=True):
                    self.assertAlmostEqual(before, after)

    def test_back_again(self):
        beside, narrow = Rect(300, 0, 700, 800), Size(700, 800)
        size, right, up = reframe(80, 0.1, VIEW, beside, narrow, Rect(300, 0, 400, 800))
        again = reframe(size, size / 700, narrow, Rect(300, 0, 400, 800), VIEW, beside)
        for value, wanted in zip((again[0], right + again[1], up + again[2]), (80, 0, 0), strict=True):
            self.assertAlmostEqual(value, wanted)


class Groups(unittest.TestCase):
    WIDTHS = [[300, 200, 100, 50]] * 3

    def test_all_large_if_they_fit(self):
        self.assertEqual(fit_groups(self.WIDTHS, 900, False), [0, 0, 0])
        self.assertEqual(fit_groups([], 0, False), [])

    def test_shrinks_from_the_right_one_level_at_a_time(self):
        for room, levels in ((899, [0, 0, 1]), (799, [0, 1, 1]), (600, [1, 1, 1]), (599, [1, 1, 2]),
                             (150, [3, 3, 3]), (0, [3, 3, 3])):
            with self.subTest(room=room):
                self.assertEqual(fit_groups(self.WIDTHS, room, False), levels)

    def test_skips_a_level_that_saves_nothing(self):
        self.assertEqual(fit_groups([[300, 200], [60, 70]], 300, False), [1, 0])
        self.assertEqual(fit_groups([[300, 300, 100]], 200, False), [2])

    def test_gives_room_back(self):
        """Only the wide group at the left has to be a drop-down, but the small ones at the right shrink first."""
        widths = [[500, 50], [80, 50], [80, 50]]
        self.assertEqual(fit_groups(widths, 300, False), [1, 1, 1])
        self.assertEqual(fit_groups(widths, 300, True), [1, 0, 0])
        self.assertEqual(fit_groups(widths, 185, True), [1, 0, 1])


class Order(unittest.TestCase):
    def test_put_behind(self):
        def moved(items):
            return "".join(logic.put_behind(items, str, "p", "a"))
        self.assertEqual(moved("abcpd"), "apbcd")
        self.assertEqual(moved("pbac"), "bapc")
        self.assertEqual(moved("abc"), "abc")          # nothing to move
        self.assertEqual(moved("pbc"), "pbc")          # nowhere to put it


class Labels(unittest.TestCase):
    def test_two_lines(self):
        for text, wanted in (("Pad", "Pad"), ("New Sketch", "New Sketch"), ("Linear Pattern", "Linear\nPattern"),
                             ("Extrudefurther", "Extrudefurther"), ("Create Shape Binder", "Create\nShape Binder"),
                             ("Import From a File", "Import\nFrom a File")):
            self.assertEqual(two_lines(text), wanted)


class Titles(unittest.TestCase):
    def test_english(self):
        for name, workbench, wanted in (("Part Design Helper Features", "Part Design", "Helper"),
                                        ("Part Design Helper Features", "Assembly", "Helper"),
                                        ("3D/BIM Tools", "BIM", "3D/BIM Tools"), ("Mesh Tools", "Mesh", "Tools"),
                                        ("Mesh Tools", "OpenSCAD", "Mesh Tools"), ("Assembly", "Assembly", "Assembly"),
                                        ("Geometrical Analysis Features", "FEM", "Geometrical Analysis")):
            with self.subTest(name=name, workbench=workbench):
                self.assertEqual(group_title(name, name, workbench), wanted)

    def test_translated(self):
        for name, title, workbench, wanted in (
                ("TechDraw Pages", "Páginas TechDraw", "TechDraw", "Páginas TechDraw"),
                ("TechDraw Pages", "TechDraw Seiten", "TechDraw", "Seiten"),
                ("Other Features", "Autres Features", "FEM", "Autres Features"),
                ("Part Design Helper Features", "Part Design Hilfen", "Assembly", "Part Design Hilfen")):
            with self.subTest(title=title, workbench=workbench):
                self.assertEqual(group_title(name, title, workbench), wanted)

    def test_short_translation(self):
        short = {"Pages": "Páginas", "Helper": "Auxiliares"}
        for name, title, workbench, wanted in (
                ("TechDraw Pages", "Páginas TechDraw", "TechDraw", "Páginas"),
                ("Part Design Helper Features", "Part Design Helper Features", "Part Design", "Auxiliares"),
                ("TechDraw Views", "Vistas TechDraw", "TechDraw", "Vistas TechDraw"),
                ("Mesh Tools", "Mesh Tools", "Mesh", "Tools")):
            with self.subTest(title=title):
                self.assertEqual(group_title(name, title, workbench, lambda s: short.get(s, s)), wanted)


class Module(unittest.TestCase):
    def test_needs_no_freecad(self):
        tree = ast.parse(project.read(project.PACKAGE / "logic.py"))
        found = {n.module if isinstance(n, ast.ImportFrom) else n.names[0].name for n in ast.walk(tree)
                 if isinstance(n, (ast.Import, ast.ImportFrom))}
        self.assertEqual(found, {"collections.abc", "typing"})


if __name__ == "__main__":
    unittest.main()
