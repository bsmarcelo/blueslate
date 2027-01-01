# SPDX-License-Identifier: LGPL-2.1-or-later
"""A module that can't be loaded is reported once, and everything that doesn't need it works."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import blueslate_start  # noqa: E402

BROKEN = next(iter(OPTIONS["broken"])).removesuffix(".py")
OFF = {"blueslate_selection": ["blueslate_settings"],
       "blueslate_panels": ["blueslate_zoom", "blueslate_compact", "blueslate_selection", "blueslate_settings"]}[BROKEN]


def report():
    return dock("Report view").findChild(QtWidgets.QTextEdit).toPlainText()


def ribbon_shown():
    return bool(ribbon() and ribbon().isVisible())


def main():
    text = report()
    check(text.count(f"{BROKEN} could not be loaded") == 1 and text.count("Traceback") == 1,
          f"The failure is not reported once: {text}")
    check("broken by tests" in text, f"The report doesn't show where it failed: {text}")
    told = [n for n in blueslate_start.FEATURES if f"{n} is off, because it needs {BROKEN}." in text]
    check(told == OFF, f"Reported as off: {told}, not {OFF}")

    def working():
        return [n for n in blueslate_start.FEATURES if "freecad.Blueslate." + n in sys.modules]
    check(working() == [n for n in blueslate_start.FEATURES if n != BROKEN and n not in OFF], f"Loaded: {working()}")

    doc = new_part()
    check(ribbon_shown(), "The ribbon is missing")
    row_of("Pad")
    check(feature_tree().isVisible(), "The feature tree is missing")
    check(param("Bitmaps/ExternalTheme").GetBool("Enabled", False), "The icons are not set")
    for on in (False, True):                   # the switches still work
        trigger("Blueslate_ToggleRibbon")
        check(ribbon_shown() == on, f"The ribbon is {'hidden' if on else 'shown'}")
        trigger("Blueslate_ToggleFeatureTree")
        check(bool(feature_tree() and feature_tree().isVisible()) == on, f"The tree is {'hidden' if on else 'shown'}")
    trigger("Blueslate_Settings")              # needs the broken one
    check("blueslate_settings is not loaded" in report(), "Nothing tells why the settings page doesn't open")
    check(report().count("Traceback") == 1, f"Reported again: {report()}")
    Gui.ActiveDocument.setEdit(doc.getObject("Pad"))
    wait_until(lambda: Gui.Control.activeDialog(), "the pad's Tasks panel")
    Gui.Control.closeDialog()
    wait(500)

    apply_theme("FreeCAD Dark")                # a change of theme doesn't try, or report, it again
    wait_until(lambda: not ribbon_shown() and by_class("Gui::TreePanel").isVisible(), "FreeCAD's interface to be back")
    apply_theme(OPTIONS["theme"])
    wait_until(ribbon_shown, "the ribbon to come back")
    check(report().count(f"{BROKEN} could not be loaded") == 1, "Reported again after a change of theme")


run(main)
