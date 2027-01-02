# SPDX-License-Identifier: LGPL-2.1-or-later
"""A crash while a tool hides the tree doesn't leave it hidden, also if a stock theme was chosen in between."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import start as blueslate_start  # noqa: E402
from checks import tree_height  # noqa: E402


def noted():
    return param("Mod/Blueslate").GetString("HiddenPanels", "")


def main():
    names = ["Model"] if OPTIONS["layout"].endswith("combined") else ["Tree view", "Property view"]
    if PHASE == 1:
        arrange_docked()
        doc = new_part()
        check(tree_height() > 200, "The tree is missing at the start")
        Gui.ActiveDocument.setEdit(doc.getObject("Pad"))
        wait_until(lambda: Gui.Control.activeDialog(), "the pad's Tasks panel")
        wait_until(lambda: not dock(names[0]).isVisible(), "the tree to make place")
        check(set(noted().split(",")) >= {names[0]}, f"The hidden panels are noted as {noted()!r}")
        for name in ("Sketcher", "PartDesign"):    # FreeCAD stores which panels are visible when this changes
            workbench(name + "Workbench")
        App.saveParameter()                    # the harness ends FreeCAD without closing the window, as in a crash
        window = param("MainWindow")
        param("MainWindow").Detach(blueslate_start.theme_observer)
        window.SetString("Theme", "FreeCAD Light")
        return
    check(theme() == "FreeCAD Light" and not ribbon(), "This is not a stock theme")
    new_part()
    missing = [n for n in names if not dock(n).isVisible()]
    check(not missing, f"Still hidden under a stock theme: {missing}")
    check(not noted(), f"Still noted as hidden: {noted()}")


run(main)
