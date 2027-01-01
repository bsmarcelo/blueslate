# SPDX-License-Identifier: LGPL-2.1-or-later
"""The settings page shows what is stored, changes it only with OK or Apply, and every change takes effect."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import compact_choices, is_compact, tab_bar  # noqa: E402

SWITCHES = {"Ribbon": "ToggleRibbon", "FeatureTree": "ToggleFeatureTree", "ReorderFeatures": "ToggleReorder",
            "OnePanel": "OnePanel", "FitFree": "FitFree", "CollapsePanels": "CollapsePanels",
            "SelectionToolbar": "ToggleSelectionToolbar",
            "ShortcutBox": "ToggleShortcutBox"}


def dialogs():
    return [d for d in mw().findChildren(QtWidgets.QDialog, "BlueslateSettings") if d.isVisible()]


def page():
    if not dialogs():
        next(a for a in blueslate_menu().actions() if a.text() == "Settings…").trigger()
    return wait_until(lambda: dialogs() and dialogs()[0], "the settings page")


def field(key):
    return page().findChild(QtWidgets.QWidget, key)


def press(name):
    """Click one of the buttons at the bottom."""
    buttons = page().findChild(QtWidgets.QDialogButtonBox)
    click(buttons.button(getattr(QtWidgets.QDialogButtonBox, name)))
    wait(800)


def stored():
    """The settings that differ from the defaults."""
    from freecad.Blueslate import prefs as blueslate_prefs
    found = param("Mod/Blueslate").GetContents() or []
    return {name: value for _, name, value in found if name in blueslate_prefs.DEFAULTS}


def ticked(command):
    return action("Blueslate_" + command).isChecked()


def check_switches():
    for key, command in SWITCHES.items():
        for on in (False, True):
            field(key).click()
            check(ticked(command) != on, f"{key} changed before Apply")
            press("Apply")
            check(ticked(command) == on, f"{key}: {'on' if on else 'off'}, but its tick isn't")
            check(stored() == ({} if on else {key: False}), f"{key} {on}: stored {stored()}")
            if key == "Ribbon":
                check((ribbon() is not None and ribbon().isVisible()) == on, f"Ribbon shown: {not on}")
            if key == "FeatureTree":
                shown = feature_tree() is not None and feature_tree().isVisible()
                check(shown == on, f"Feature tree shown: {shown}")


def check_cancel():
    field("ReorderFeatures").click()
    press("Cancel")
    check(not dialogs(), "Cancel left the page open")
    check(stored() == {} and ticked("ToggleReorder"), f"Cancel changed {stored()}")


def check_follows():
    """A switch used elsewhere shows on the open page, and a second Settings opens no second page."""
    page()
    trigger("Blueslate_ToggleReorder")
    check(not field("ReorderFeatures").isChecked(), "The page doesn't follow the command")
    trigger("Blueslate_ToggleReorder")
    check(field("ReorderFeatures").isChecked(), "The page doesn't follow the command back")
    check(stored() == {}, f"The command stored a default: {stored()}")
    trigger("Blueslate_Settings")
    check(len(dialogs()) == 1, f"{len(dialogs())} pages are open")
    press("Cancel")


def check_values():
    field("CompactMode").setCurrentText("Always")
    field("ZoomSmooth").click()
    slider = field("ZoomDrift").findChild(QtWidgets.QSlider)
    slider.setValue(55)
    check(not field("ZoomDuration").isEnabled(), "The duration can be changed without smooth zoom")
    press("Apply")
    check(stored() == {"CompactMode": "Always", "ZoomSmooth": False, "ZoomDrift": 55}, f"Stored {stored()}")
    check(is_compact(), "Always: the ribbon is wide")
    check([n for n, a in compact_choices().items() if a.isChecked()] == ["Always"], "Always is not ticked")


def check_tabs():
    tabs = field("Tabs")
    page().findChild(QtWidgets.QTabWidget).setCurrentIndex(1)
    rows = tabs.findChild(QtWidgets.QListWidget)
    rows.setCurrentRow(1)
    click(next(b for b in tabs.findChildren(QtWidgets.QPushButton) if b.text() == "Move Up"))
    row = next(i for i in range(rows.count()) if rows.item(i).text() == "CAM")
    rows.item(row).setCheckState(Qt.Unchecked)
    press("Apply")
    bar = tab_bar()
    shown = [bar.tabText(i) for i in range(bar.count())]
    check(shown[:3] == ["Sketcher", "Part Design", "Part"] and "CAM" not in shown, f"Tabs: {shown}")


def check_box():
    from freecad.Blueslate import shortcuts as blueslate_shortcuts
    page().findChild(QtWidgets.QTabWidget).setCurrentIndex(2)
    key = field("ShortcutKey").findChild(QtWidgets.QKeySequenceEdit)
    key.setFocus()
    QTest.keyClick(key, Qt.Key_Y, Qt.ControlModifier | Qt.ShiftModifier)
    commands = field("ShortcutsPart")
    rows, edit = commands.findChild(QtWidgets.QListWidget), commands.findChild(QtWidgets.QLineEdit)
    check(rows.count() == 10 and not edit.isEnabled(), f"{rows.count()} commands, and more can be added")
    rows.setCurrentRow(0)
    click(next(b for b in commands.findChildren(QtWidgets.QPushButton) if b.text() == "Remove"))
    check(rows.count() == 9 and edit.isEnabled(), "A command can't be replaced")
    edit.setFocus()
    QTest.keyClicks(edit, "New Document")
    popup = edit.completer().popup()
    wait_until(popup.isVisible, "the list of commands")
    QTest.keyClick(popup, Qt.Key_Down)
    QTest.keyClick(popup, Qt.Key_Return)
    wait(300)
    check(edit.text() == "" and dialogs(), "Adding a command left its text, or closed the page")
    press("Ok")
    check(not dialogs(), "OK left the page open")
    names = stored()["ShortcutsPart"].split(",")
    check(names[0] == "PartDesign_Pad" and names[-1] == "Std_New" and len(names) == 10, f"Commands: {names}")
    used = blueslate_shortcuts._shortcuts.shortcut.key().toString(QtGui.QKeySequence.PortableText)
    check(used == "Ctrl+Shift+Y", f"The key is {used}")


def check_defaults():
    press("RestoreDefaults")
    check(stored() != {}, "Restore Defaults stored something before OK")
    press("Ok")
    check(stored() == {}, f"Not at its default: {stored()}")
    check(not is_compact(), "The ribbon is still compact")
    check(tab_bar().tabText(0) == "Part Design", "The tabs are not in the default order")


def main():
    new_part()
    wait(800)
    check(stored() == {}, f"A new profile stores {stored()}")
    check_switches()
    check_cancel()
    check_follows()
    check_values()
    check_tabs()
    shot("tabs")
    check_box()
    check_defaults()

    ours = theme()
    page()
    apply_theme("FreeCAD Dark")
    wait(800)
    check(not dialogs(), "The page is open under a stock theme")
    apply_theme(ours)
    wait(800)
    press("Cancel")                            # it opens again


run(main)
