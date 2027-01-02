# SPDX-License-Identifier: LGPL-2.1-or-later
"""Closing FreeCAD in compact mode doesn't lose the user's own panel width."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import start as blueslate_start  # noqa: E402
from checks import is_compact, panel, saved_width  # noqa: E402

OWN = OPTIONS["width"]


def main():
    """The harness ends each phase without closing the window, so FreeCAD's settings are as in a crash."""
    if PHASE == 4:                             # a stock theme was chosen while FreeCAD was closed
        wait(1000)
        check(saved_width() == OWN, f"Under a stock theme the panel is {saved_width()} px, not {OWN}")
        return
    new_part()
    if PHASE == 1:
        trigger("Blueslate_CollapsePanels")    # this is about the width of open panels
        check(saved_width() == OWN, f"The panel starts at {saved_width()} px")
        resize_window(760, 900)
    elif PHASE == 2:                           # wide again
        check(not is_compact(), "Compact in a wide window")
        check(saved_width() == OWN and panel().width() == OWN, f"The panel is {saved_width()} px, not {OWN}")
        resize_window(760, 900)
    else:                                      # and once more from compact to compact
        resize_window(760, 900)
        param("MainWindow").SetString("Theme", "Blueslate Dark")
    wait(500)
    check(is_compact() and saved_width() < OWN, f"Not compact: the panel is {saved_width()} px")
    if PHASE == 3:
        # leave the settings as they are, and change only the theme
        from freecad.Blueslate import compact as blueslate_compact
        blueslate_compact._compact.look.stop()
        App.saveParameter()
        window = param("MainWindow")
        param("MainWindow").Detach(blueslate_start.theme_observer)
        window.SetString("Theme", "FreeCAD Light")


run(main)
