# SPDX-License-Identifier: LGPL-2.1-or-later
"""The remembered docks follow those that come and go, and looking for changes doesn't search the window again."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import window as blueslate_window  # noqa: E402


def known():
    return sorted(d.objectName() for d in blueslate_window.docks(mw()))


def really():
    return sorted(d.objectName() for d in mw().findChildren(QtWidgets.QDockWidget))


def check_same(when):
    wait(700)                                  # longer than compact mode takes to look again
    check(known() == really(), f"{when}: {known()} instead of {really()}")


def main():
    new_part()
    check_same("At the start")
    first = blueslate_window._docks.found
    wait(1500)
    check(blueslate_window._docks.found is first, "The window is searched although nothing has changed")

    for float_it in (False, True):             # as a macro or another add-on makes one
        dock = QtWidgets.QDockWidget("Mine", mw())
        dock.setObjectName("MyPanel")
        mw().addDockWidget(Qt.LeftDockWidgetArea, dock)
        dock.setFloating(float_it)
        dock.show()
        check_same("A new dock")
        check("MyPanel" in known(), "The new dock isn't there")
        dock.deleteLater()
        check_same("A deleted dock")
        check("MyPanel" not in known(), "The deleted dock is still there")

    names = {n: w for n, w in blueslate_window.overlays(mw()).items()}
    check(sorted(names) == sorted(blueslate_window.AREAS), f"The floating panels are {sorted(names)}")
    check(all(blueslate_window.splitter_of(w) for w in names.values()), "One has no splitter")

    apply_theme("FreeCAD Dark")
    wait(800)
    check(blueslate_window._docks is None, "The docks are still watched under a stock theme")
    check(known() == really(), "The docks are wrong under a stock theme")
    apply_theme("Blueslate Dark")
    wait(800)
    check_same("Back in Blueslate")


run(main)
