# SPDX-License-Identifier: LGPL-2.1-or-later
"""Command search gives the keyboard back, after Escape and after a command."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import Runs, press  # noqa: E402


def field():
    return ribbon().findChild(QtWidgets.QLineEdit, "RibbonSearch")


def popup():
    return field().completer().popup()


def focus():
    return QtWidgets.QApplication.focusWidget()


def write(text):
    """Type where the focus is, as a keyboard does."""
    for letter in text:
        QTest.keyClick(mw().windowHandle(), letter)
        wait(20)


def find(text):
    """Open the search from the keyboard and type, with the list open."""
    press(Qt.Key_K, Qt.ControlModifier)
    check(field().hasFocus(), "Ctrl+K doesn't lead to the search")
    write(text)
    wait_until(popup().isVisible, "the list of commands")


def check_left(before, how):
    check(not popup().isVisible() and field().text() == "", f"{how}: the search still has {field().text()!r}")
    check(focus() is before, f"{how}: the focus is on {focus()}, not on {before}")


def check_escape(name, before):
    runs = Runs("Std_ViewStatusBar")           # a switch: search runs it through its action, which can be counted
    for times in (1, 5):                       # tapped, and held
        find("status bar")
        press(Qt.Key_Escape, times=times)
        check_left(before, f"{name}, Escape {times} times")
    find("zzqq")                               # the list only says that nothing matches
    press(Qt.Key_Escape)
    check_left(before, f"{name}, Escape without a match")
    find("p")
    press(Qt.Key_Backspace)
    wait_until(lambda: not popup().isVisible(), "the list to close without a text")
    press(Qt.Key_Escape)
    check_left(before, f"{name}, Escape without a list")
    check(runs.count == 0, "Escape ran the command")
    runs.stop()


def check_command(name, before):
    runs = Runs("Std_ViewStatusBar")           # a switch: search runs it through its action, which can be counted
    for i, keys in enumerate(([Qt.Key_Return], [Qt.Key_Down, Qt.Key_Return], [Qt.Key_Down, Qt.Key_Enter]), 1):
        find("status bar")
        for key in keys:
            press(key)
        wait(300)
        check(runs.count == i, f"{name}: {i} commands picked, {runs.count} run")
        check_left(before, f"{name}, command {i}")
    find("status bar")
    index = popup().model().index(0, 0)
    click(popup().viewport(), popup().visualRect(index).center())
    wait(300)
    check(runs.count == 4, "A click in the list did not run the command once")
    check_left(before, f"{name}, a click in the list")
    runs.stop()


def check_length(doc):
    """The next digits are for the length again, and a held Return doesn't accept the tool."""
    Gui.ActiveDocument.setEdit(doc.getObject("Pad"))
    wait_until(lambda: Gui.Control.activeDialog(), "the pad's Tasks panel")
    wait(800)
    spin = next(w for w in mw().findChildren(QtWidgets.QAbstractSpinBox, "lengthEdit") if w.isVisible())
    for how, key, times in (("Escape", Qt.Key_Escape, 1), ("Escape, held", Qt.Key_Escape, 5),
                            ("a command", Qt.Key_Return, 1), ("a command, held", Qt.Key_Return, 5)):
        spin.setFocus(Qt.TabFocusReason)
        find("fit all")
        press(key, times=times)
        wait(300)
        check(bool(Gui.Control.activeDialog()), f"{how}: the tool closed")
        check(focus() is spin, f"{how}: the focus is on {focus()}, not on the length")
        turned = view().getCameraOrientation().Q
        write("33")
        wait(300)
        check(spin.text() == "33 mm", f"{how}: 33 gives {spin.text()!r}")
        check(view().getCameraOrientation().Q == turned, f"{how}: the digits turned the view")
        press(Qt.Key_Tab)                      # FreeCAD applies a length when its field is left
        check(doc.getObject("Pad").Length.Value == 33, f"{how}: the pad did not get its length")
        spin.setFocus(Qt.TabFocusReason)
        write("10")
        press(Qt.Key_Tab)
    Gui.ActiveDocument.resetEdit()
    Gui.Control.closeDialog()
    wait(500)


def check_new_owner():
    """What a command opens keeps the focus, and a field that is gone is no problem."""
    port().parentWidget().setFocus()
    gone = QtWidgets.QLineEdit(mw())
    gone.show()
    gone.setFocus()
    press(Qt.Key_K, Qt.ControlModifier)
    gone.deleteLater()
    wait(200)
    press(Qt.Key_Escape)
    check(not field().hasFocus(), "The search keeps the focus when the last field is gone")
    before = len(App.listDocuments())
    port().parentWidget().setFocus()
    find("new document")
    press(Qt.Key_Return)
    wait(1000)
    check(len(App.listDocuments()) == before + 1, "The search did not make a document")
    check(not field().hasFocus(), "The search keeps the focus after a new document")
    App.closeDocument(App.ActiveDocument.Name)
    wait(500)


def check_drawing(doc):
    """Escape in the search doesn't cancel a line that is being drawn."""
    sketch = doc.getObject("Sketch001")
    Gui.ActiveDocument.setEdit(sketch)
    wait(1500)
    wait_still()
    port().parentWidget().setFocus()
    count = sketch.GeometryCount
    Gui.runCommand("Sketcher_CreateLine")
    wait(500)
    find("fit all")
    press(Qt.Key_Escape, times=5)
    window, middle = mw().windowHandle(), port().rect().center()
    for x, y in ((150, -120), (220, -60)):
        at = window.mapFromGlobal(port().mapToGlobal(middle + QtCore.QPoint(x, y)))
        QtGui.QCursor.setPos(window.mapToGlobal(at))
        QTest.mouseMove(window, at)
        wait(150)
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, at)
        wait(300)
    check(sketch.GeometryCount == count + 1, "Escape in the search cancelled the line")
    press(Qt.Key_Escape)
    Gui.ActiveDocument.resetEdit()
    wait(800)


def main():
    doc = new_part()
    arrange_docked()
    mw().activateWindow()
    for name, widget in (("view", port().parentWidget()), ("tree", feature_tree())):
        widget.setFocus()
        wait(200)
        before = focus()
        check_escape(name, before)
        check_command(name, before)
    check_length(doc)
    check_new_owner()
    check_drawing(doc)


run(main)
