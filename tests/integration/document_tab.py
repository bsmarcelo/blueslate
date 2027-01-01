# SPDX-License-Identifier: LGPL-2.1-or-later
"""The tab stays on the document when a tool opens and closes, and the Start page doesn't get the focus."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import press  # noqa: E402


def area():
    return mw().findChild(QtWidgets.QMdiArea)


def start_page():
    return next((s for s in area().subWindowList() if s.widget().metaObject().className() == "StartGui::StartView"),
                None)


def check_tab(window, when):
    """The Start page must not come up, not even for a moment, so the changes of tab are counted as well."""
    focus = QtWidgets.QApplication.focusWidget()
    stayed = area().activeSubWindow() is window and not seen
    check(stayed, f"{when}: the tab changed to {seen}, the focus is on {focus}")
    check(focus and focus.isVisible(), f"{when}: the focus is on {focus}")
    check(not start_page().isAncestorOf(focus), f"{when}: the Start page has the focus")


def height(widget):
    return widget.visibleRegion().boundingRect().height()


def open_tool(name):
    """Double-click a feature, as a user does."""
    wait_until(lambda: height(feature_tree()) > 200, "the tree")
    point = row_point(row_of(name))
    click(feature_tree().viewport(), point)
    check(QtWidgets.QApplication.focusWidget() is feature_tree(), "A click doesn't give the tree the focus")
    click(feature_tree().viewport(), row_point(row_of(name)), double=True)
    wait_until(lambda: Gui.Control.activeDialog(), f"the tool of {name}")
    wait_until(lambda: height(feature_tree()) == 0, "Tasks to take the tree's place")
    wait(600)


def click_button(which):
    box = next(b for b in dock("Tasks").findChildren(QtWidgets.QDialogButtonBox) if b.isVisible())
    found = box.button(which)
    found.setFocus(Qt.MouseFocusReason)        # as a click does on most systems
    click(found)


def press_escape():
    next(w for w in dock("Tasks").findChildren(QtWidgets.QAbstractSpinBox) if w.isVisible()).setFocus()
    press(Qt.Key_Escape)


def close_by_script():
    Gui.ActiveDocument.resetEdit()
    Gui.Control.closeDialog()


seen = []


def main():
    arrange_docked()
    Gui.runCommand("Start_Start")
    wait(800)
    check(start_page(), "The Start page is not open")
    doc = new_part()
    cut = doc.addObject("Part::Cut", "Cut")    # its double-click opens a tool that doesn't take the focus
    cut.Base, cut.Tool = doc.addObject("Part::Box", "Box"), doc.addObject("Part::Cylinder", "Cylinder")
    doc.recompute()
    wait(800)
    window = area().activeSubWindow()
    check(window is not start_page(), "The document is not the current tab")
    area().subWindowActivated.connect(lambda w: w and w is not window and seen.append(w.windowTitle()))

    buttons = QtWidgets.QDialogButtonBox
    ways = {"OK": lambda: click_button(buttons.Ok), "Escape": press_escape, "a script": close_by_script}
    for name in ("Cut", "Pad"):
        for way, close in ways.items():
            open_tool(name)
            check_tab(window, f"{name} opened")
            close()
            wait_until(lambda: not Gui.Control.activeDialog(), f"{name} to close with {way}")
            wait_until(lambda: height(feature_tree()) > 200, "the tree to come back")
            wait(500)
            check_tab(window, f"{name} closed with {way}")


run(main)
