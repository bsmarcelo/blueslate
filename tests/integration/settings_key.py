# SPDX-License-Identifier: LGPL-2.1-or-later
"""The settings say which commands already use the key chosen for the shortcut box."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import box  # noqa: E402

CTRL, SHIFT, NONE = Qt.ControlModifier, Qt.ShiftModifier, Qt.NoModifier


def page():
    return next((d for d in mw().findChildren(QtWidgets.QDialog, "BlueslateSettings") if d.isVisible()), None)


def open_page():
    next(a for a in blueslate_menu().actions() if a.text() == "Settings…").trigger()
    wait_until(page, "the settings page")
    page().findChild(QtWidgets.QTabWidget).setCurrentIndex(2)
    wait(300)


def field():
    return page().findChild(QtWidgets.QWidget, "ShortcutKey")


def warning():
    """What is said below the key, or nothing."""
    return " ".join(w.text() for w in field().findChildren(QtWidgets.QLabel) if w.isVisible())


def press_key(key, modifiers):
    """Click the field and press the new key."""
    edit = field().findChild(QtWidgets.QKeySequenceEdit)
    click(edit.findChild(QtWidgets.QLineEdit))
    QTest.keyClick(mw().windowHandle() if edit.window() is mw() else edit.window().windowHandle(), key, modifiers)
    wait(1300)                                 # it waits a second for more keys
    return edit.keySequence().toString()


def press_button(name):
    buttons = page().findChild(QtWidgets.QDialogButtonBox)
    click(buttons.button(getattr(QtWidgets.QDialogButtonBox, name)))
    wait(500)


def check_says(key, modifiers, text, *names):
    got = press_key(key, modifiers)
    check(got == text, f"The field has {got!r}, not {text!r}")
    said = warning()
    check(bool(said) == bool(names), f"{text}: the page says {said!r}")
    for name in names:
        check(name in said, f"{text}: {name} is not in {said!r}")


def main():
    new_document()
    workbench("DraftWorkbench")                # from here on, Snap Lock has the default key too
    workbench("PartDesignWorkbench")
    wait(500)
    open_page()
    check(not warning(), f"The default key: the page says {warning()!r}")     # the box makes way for Snap Lock
    check_says(Qt.Key_N, CTRL, "Ctrl+N", "New Document")
    shot("used")
    check_says(Qt.Key_Q, CTRL | SHIFT, "Ctrl+Shift+Q")
    shot("free")
    check_says(Qt.Key_K, CTRL, "Ctrl+K", "Command search")
    check_says(Qt.Key_X, NONE, "X", "Vertex Selection (X, S)")                # the start of another shortcut
    check_says(Qt.Key_S, NONE, "S", "Scale (S, C)", "more")                   # of many
    shot("many")
    check_says(Qt.Key_S, SHIFT, "Shift+S")

    press_key(Qt.Key_N, CTRL)                  # it is a warning: the key can still be chosen
    press_button("Ok")
    check(param("Mod/Blueslate").GetString("ShortcutKey", "") == "Ctrl+N", "OK didn't save the key")
    open_page()
    check("New Document" in warning(), f"Opened again, the page says {warning()!r}")
    press_button("RestoreDefaults")
    check(not warning(), f"With the defaults, the page says {warning()!r}")
    press_button("Ok")
    check(box() is None, "The shortcut box opened")


run(main)
