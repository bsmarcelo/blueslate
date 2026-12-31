# SPDX-License-Identifier: LGPL-2.1-or-later
"""Enter in "Add a command" adds the first match, and never saves and closes the settings."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403


def page():
    return next((d for d in mw().findChildren(QtWidgets.QDialog, "BlueslateSettings") if d.isVisible()), None)


def press(key, times=1):
    """Press a key where the focus is, as a keyboard does. A held key is pressed several times."""
    window = page().windowHandle()
    for _ in range(times):
        if page():
            QTest.keyPress(window, key)
            wait(40)
    if page():
        QTest.keyRelease(window, key)
    wait(200)


def main():
    new_part()
    stored = param("Mod/Blueslate")
    trigger("Blueslate_Settings")
    wait_until(page, "the settings page")
    page().activateWindow()
    page().findChild(QtWidgets.QTabWidget).setCurrentIndex(2)
    commands = page().findChild(QtWidgets.QWidget, "ShortcutsPart")
    rows, edit = commands.findChild(QtWidgets.QListWidget), commands.findChild(QtWidgets.QLineEdit)
    popup = edit.completer().popup()

    def names():
        return [rows.item(i).data(Qt.UserRole) for i in range(rows.count())]

    def type_in(text):
        click(edit)
        check(edit.hasFocus(), "A click doesn't lead to the field")
        for letter in text:
            QTest.keyClick(page().windowHandle(), letter)
            wait(20)

    def check_kept(when, count):
        check(page(), f"{when}: the settings closed")
        check(not stored.GetString("ShortcutsPart", ""), f"{when}: the commands were saved")
        check(rows.count() == count, f"{when}: {rows.count()} commands instead of {count}: {names()}")

    rows.setCurrentRow(0)
    remove = next(b for b in commands.findChildren(QtWidgets.QPushButton) if b.text() == "Remove")
    for _ in range(4):
        click(remove)
    check_kept("Remove", 6)

    for key in (Qt.Key_Return, Qt.Key_Enter):
        type_in("zzz")
        press(key)
        check_kept("Enter without a match", 6)
        check(edit.text() == "zzz", f"Enter without a match left {edit.text()!r}")
        edit.clear()
        press(key)
        check_kept("Enter in the empty field", 6)

    type_in("new document")
    wait_until(popup.isVisible, "the list of commands")
    press(Qt.Key_Return)
    check_kept("Enter with the list open", 7)
    check(names()[-1] == "Std_New" and edit.text() == "" and edit.hasFocus(), f"Enter: {names()}, {edit.text()!r}")

    type_in("save as")
    wait_until(popup.isVisible, "the list of commands")
    press(Qt.Key_Down)
    press(Qt.Key_Enter)
    check_kept("Enter on a chosen row", 8)
    check(names()[-1] == "Std_SaveAs" and edit.text() == "", f"Down and Enter: {names()}, {edit.text()!r}")

    type_in("close all")
    wait_until(popup.isVisible, "the list of commands")
    press(Qt.Key_Escape)
    check(page() and not popup.isVisible(), "Escape closed more than the list")
    press(Qt.Key_Return)
    check_kept("Enter with the list closed", 9)

    type_in("undo")                            # the last one: the field is switched off after it
    wait_until(popup.isVisible, "the list of commands")
    press(Qt.Key_Return, times=6)
    check_kept("Enter, held, for the last place", 10)
    check(names()[-1] == "Std_Undo", f"Enter, held, changed more: {names()}")    # it could press Restore Defaults
    check(not edit.isEnabled(), "More than ten commands can be added")
    shot("full")

    buttons = page().findChild(QtWidgets.QDialogButtonBox)
    click(buttons.button(QtWidgets.QDialogButtonBox.Ok))
    wait(500)
    check(not page(), "OK left the page open")
    check(stored.GetString("ShortcutsPart", "").endswith("Std_New,Std_SaveAs,Std_CloseAllWindows,Std_Undo"),
          f"OK saved {stored.GetString('ShortcutsPart', '')}")


run(main)
