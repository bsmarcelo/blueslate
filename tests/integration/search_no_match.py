# SPDX-License-Identifier: LGPL-2.1-or-later
"""Command search says why it finds nothing: a workbench's commands are only known once it has been opened."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import press  # noqa: E402

NOTE = "No match in the workbenches opened so far"


def field():
    return ribbon().findChild(QtWidgets.QLineEdit, "RibbonSearch")


def popup():
    return field().completer().popup()


def write(text):
    """Type where the focus is, as a keyboard does."""
    for letter in text:
        QTest.keyClick(mw().windowHandle(), letter)
        wait(20)
    wait(200)


def listed():
    """The rows on the screen, or none if the list is closed."""
    model = popup().model()
    return [model.index(i, 0).data() for i in range(model.rowCount())] if popup().isVisible() else []


def find(text):
    press(Qt.Key_K, Qt.ControlModifier)
    check(field().hasFocus(), "Ctrl+K doesn't lead to the search")
    write(text)
    return listed()


def contrast(image):
    """Of the background, which is the first pixel, and the colour that differs most from it."""
    def light(color):
        parts = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in color.getRgbF()[:3]]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2] + 0.05
    back = light(image.pixelColor(1, 1))
    found = [light(image.pixelColor(x, y)) for x in range(image.width()) for y in range(image.height())]
    return max(max(back, f) / min(back, f) for f in found)


def check_note(text):
    rows = find(text)
    check(rows == [NOTE], f"{text!r} lists {rows[:5]}")
    index = popup().model().index(0, 0)
    check(not index.flags() & Qt.ItemIsEnabled, "The note can be picked")
    wide = popup().fontMetrics().horizontalAdvance(NOTE)
    check(popup().viewport().width() > wide, "The note is cut off")


def main():
    new_part()
    arrange_docked()
    name = Gui.activeWorkbench().name()
    port().parentWidget().setFocus()

    check_note("new job")                      # CAM has it, but has not been opened
    shot("note")
    clear = contrast(popup().viewport().grab().toImage())
    check(clear >= 4, f"The note is too faint: {clear:.1f} to 1")
    press(Qt.Key_Down)
    press(Qt.Key_Return)                       # does nothing, and the text stays to be corrected
    click(popup().viewport(), popup().visualRect(popup().model().index(0, 0)).center())
    wait(300)
    check(field().text() == "new job", f"Return and a click left {field().text()!r}")
    check(Gui.activeWorkbench().name() == name, "The note opened a workbench")
    press(Qt.Key_Escape)
    check(not popup().isVisible() and field().text() == "", "Escape did not close the search")

    check_note("zzqq")                         # goes when the text matches again, and comes back
    press(Qt.Key_Backspace, times=4)
    check(listed() == [], f"Without a text the search lists {listed()[:5]}")
    write("fit all")
    check(listed() and NOTE not in listed(), f"fit all lists {listed()[:5]}")
    write("zz")
    check(listed() == [NOTE], f"fit allzz lists {listed()[:5]}")
    press(Qt.Key_Escape)
    for text in ("no match", "opened so far"):  # the note is no result itself
        check_note(text)
        press(Qt.Key_Escape)

    workbench("CAMWorkbench")
    wait(1500)
    rows = find("new job")
    check(rows and NOTE not in rows, f"With CAM open, new job lists {rows[:5]}")
    press(Qt.Key_Escape)


run(main)
