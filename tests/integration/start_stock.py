# SPDX-License-Identifier: LGPL-2.1-or-later
"""Under a stock theme no feature is loaded. Choosing a Blueslate theme loads all of them, without a restart."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import start as blueslate_start  # noqa: E402


def loaded():
    return [n for n in blueslate_start.FEATURES if "freecad.Blueslate." + n in sys.modules]


def entries():
    return {a.text().replace("&", ""): a.isEnabled() for a in blueslate_menu().actions()}


def main():
    new_part()
    check(not theme().startswith("Blueslate"), f"The theme is {theme()!r}")
    check(loaded() == [], f"Loaded under a stock theme: {loaded()}")
    check(entries() == {"Ribbon": False, "Feature Tree": False, "Settings…": False}, f"The menu has {entries()}")
    for name in ("Sketcher", "PartDesign"):
        workbench(name + "Workbench")
    apply_theme("FreeCAD Light")               # from one stock theme to another
    check(loaded() == [], f"Loaded by another stock theme: {loaded()}")

    apply_theme("Blueslate Dark")
    wait_until(lambda: ribbon() and ribbon().isVisible(), "the ribbon")
    wait_until(lambda: feature_tree() and feature_tree().isVisible(), "the feature tree")
    check(loaded() == list(blueslate_start.FEATURES), f"Loaded by the theme: {loaded()}")
    wait_until(lambda: all(entries().values()), "the menu to be enabled")
    trigger("Blueslate_Settings")
    page = wait_until(lambda: mw().findChild(QtWidgets.QDialog, "BlueslateSettings"), "the settings page")
    page.reject()

    apply_theme("FreeCAD Dark")
    wait_until(lambda: not ribbon() or not ribbon().isVisible(), "the ribbon to go")
    check(by_class("Gui::TreePanel").isVisible(), "FreeCAD's tree is not back")
    apply_theme("Blueslate Light")
    wait_until(lambda: ribbon() and ribbon().isVisible(), "the ribbon to come back")


run(main)
