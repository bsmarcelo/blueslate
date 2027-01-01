# SPDX-License-Identifier: LGPL-2.1-or-later
"""The switches work only under a Blueslate theme, and their ticks always show what is stored."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import blueslate_prefs as prefs  # noqa: E402

SWITCHES = {"Ribbon": "ToggleRibbon", "FeatureTree": "ToggleFeatureTree", "ReorderFeatures": "ToggleReorder",
            "OnePanel": "OnePanel", "FitFree": "FitFree", "CollapsePanels": "CollapsePanels",
            "SelectionToolbar": "ToggleSelectionToolbar", "ShortcutBox": "ToggleShortcutBox"}


def values():
    return {key: prefs.read(key) for key in SWITCHES}


def ticks():
    return {key: action("Blueslate_" + name).isChecked() for key, name in SWITCHES.items()}


def check_enabled(on, where):
    def wrong():
        return [n for n in SWITCHES.values() if action("Blueslate_" + n).isEnabled() != on]
    wait_until(lambda: not wrong(), f"{where}: the switches to be {'enabled' if on else 'disabled'}")


def check_ticks(where):
    check(ticks() == values(), f"{where}: the ticks {ticks()} differ from what is stored {values()}")


def page(change):
    """Change one setting on the settings page."""
    trigger("Blueslate_Settings")
    dialog = wait_until(lambda: next((d for d in mw().findChildren(QtWidgets.QDialog, "BlueslateSettings")
                                      if d.isVisible()), None), "the settings page")
    dialog.findChild(QtWidgets.QCheckBox, change).click()
    dialog.accept()
    wait(600)


def main():
    ours = theme()
    new_part()
    check_enabled(True, ours)
    check(all(values().values()), f"Not at the defaults: {values()}")
    check_ticks("At the start")
    for key, name in SWITCHES.items():
        trigger("Blueslate_" + name)
        check(values()[key] is False, f"{name} did not switch {key} off")
        check_ticks(f"After {name}")
        page(key)
        check(values()[key] is True, f"The settings page did not switch {key} on")
        check_ticks(f"After {key} on the settings page")
    trigger("Blueslate_ToggleReorder")         # one that is off, to come back to
    before = values()

    apply_theme("FreeCAD Dark")
    check_enabled(False, "FreeCAD Dark")
    for name in SWITCHES.values():
        trigger("Blueslate_" + name)           # as the menu or a key would
        Gui.runCommand("Blueslate_" + name)    # as a macro would
        wait(100)
    check(values() == before, f"A switch changed a setting under a stock theme: {before} -> {values()}")
    check_ticks("Under a stock theme")

    apply_theme(ours)
    check_enabled(True, "Back in " + ours)
    check_ticks("Back in " + ours)
    trigger("Blueslate_ToggleReorder")
    check(values()["ReorderFeatures"] and ticks()["ReorderFeatures"], "The switch does not work after coming back")


run(main)
