# SPDX-License-Identifier: LGPL-2.1-or-later
"""Collapsed panels are back after a restart, however FreeCAD ended."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import start as blueslate_start  # noqa: E402
from checks import fold_buttons, panels_now, part_with_panels, tree_height  # noqa: E402

NOTE = param("Mod/BlueslateTests")


def check_back(when):
    check(tree_height() > 200 and not fold_buttons(), f"{when}: {tree_height()} px of the tree are visible")
    now = panels_now()
    shown = {name: now.get(name) for name in json.loads(NOTE.GetString("Panels"))}
    check(json.dumps(shown) == NOTE.GetString("Panels"), f"{when}: {NOTE.GetString('Panels')} became {now}")


def collapse():
    resize_window(760, 900)
    check(tree_height() == 0 and len(fold_buttons()) == 1, "The panels didn't collapse")
    for name in ("Sketcher", "PartDesign"):    # FreeCAD stores which panels are visible when the workbench changes
        workbench(name + "Workbench")
    check(tree_height() == 0, "The panels came back with another workbench")


def main():
    if PHASE == 1:
        part_with_panels()
        NOTE.SetString("Panels", json.dumps(panels_now()))
        collapse()                             # the harness ends FreeCAD without closing the window, as in a crash
        return
    wait(500)
    if PHASE == 4:                             # a stock theme was chosen while FreeCAD was closed
        doc = new_part()
        names = "Tree view", "Model", "Property view", "Tasks"
        docks = {name: dock(name).isVisible() for name in names if dock(name)}
        check(doc and docks and all(docks.values()), f"Under a stock theme a panel is missing: {docks}")
        # docked one above the other, FreeCAD's three panels share the height
        check(tree_height() > (100 if "Property view" in docks else 200), f"{tree_height()} px of the tree are visible")
        return
    doc = new_part()
    check_back("After a crash" if PHASE == 2 else "After closing the window")
    collapse()
    if PHASE == 2:
        App.closeDocument(doc.Name)
        wait(500)
        mw().close()                           # stores the layout
        return
    # leave everything as it is, and change only the theme
    from freecad.Blueslate import compact as blueslate_compact
    App.saveParameter()
    param("MainWindow").Detach(blueslate_start.theme_observer)
    param("MainWindow").SetString("Theme", "FreeCAD Light")
    check(blueslate_compact._compact and tree_height() == 0, "The panels came back too early")


run(main)
