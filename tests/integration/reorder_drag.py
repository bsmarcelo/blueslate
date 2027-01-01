# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dragging a feature in the tree: the line, the reason why not, Escape, and the off switch."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import block, differences, order, snapshot  # noqa: E402

START = ["Pad", "PocketA", "PocketB", "Corner", "Rim"]


def spot(name, below):
    """A place in the upper or lower half of a feature's row."""
    point = row_point(row_of(name))
    return point + QtCore.QPoint(20, 7 if below else -7)


def drag(name, to, below, look=None, drop=True):
    viewport = feature_tree().viewport()
    wait(300)
    row_of(to)
    start, end = row_point(row_of(name)), spot(to, below)
    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, start)
    for step in range(1, 9):
        pos = start + (end - start) * step / 8
        event = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(pos),
                                  QtCore.QPointF(viewport.mapToGlobal(pos)), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
        QtWidgets.QApplication.sendEvent(viewport, event)
        wait(30)
    if look:
        look()
    if drop:
        QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, end)
        wait(900)


def wait_for_tree(body):
    """The tree catches up shortly after a change, but on a busy computer the move itself can take a second."""
    def steps():
        return [r.data(0, NAME) for r in rows() if r.data(0, KIND) == "step"]
    wait_until(lambda: steps() == order(body), f"the tree to show {order(body)}")


def cursor():
    return feature_tree().viewport().cursor().shape()


def message():
    return mw().findChild(QtWidgets.QMessageBox, "ReorderMessage")


def line_colour():
    """Whether the dashed line is drawn, from the screen."""
    tree = feature_tree()
    row = tree.target[0]
    while row.isExpanded() and row.childCount():
        row = row.child(row.childCount() - 1)
    image = tree.viewport().grab().toImage()
    y = tree.visualItemRect(row).bottom()
    from freecad.Blueslate import tree_rows as blueslate_tree_rows
    wanted = QtGui.QColor(blueslate_tree_rows.colors()["bar"])
    return sum(image.pixelColor(x, y) == wanted for x in range(10, image.width() - 10))


def main():
    doc = block()
    body = doc.Body
    before = snapshot(doc)

    def allowed():
        shot("allowed")
        check(cursor() == Qt.ClosedHandCursor, f"The pointer is {cursor()}")
        check(line_colour() > 20, "No line shows where it goes")
        check(not differences(before, snapshot(doc)), "Dragging changed the document")
    drag("PocketB", "PocketA", False, allowed)
    check(order(body) == ["Pad", "PocketB", "PocketA", "Corner", "Rim"], f"Dropped above: {order(body)}")
    wait_for_tree(body)
    check(cursor() == Qt.ArrowCursor, "The pointer stays a hand")
    doc.undo()
    wait(500)
    wait_for_tree(body)
    check(not differences(before, snapshot(doc)), f"Undo left {differences(before, snapshot(doc))}")
    drag("PocketA", "Rim", True, lambda: check_refused("Rim", "PocketA"))
    drag("PocketA", "PocketB", True)
    check(order(body) == ["Pad", "PocketB", "PocketA", "Corner", "Rim"], f"Dropped below: {order(body)}")
    doc.undo()
    wait(500)
    wait_for_tree(body)

    # nothing happens: refused, on its own place, or cancelled
    drag("Rim", "Pad", True, lambda: (shot("refused"), check_refused("Rim", "PocketA")))
    drag("PocketB", "PocketA", True)
    drag("PocketB", "PocketB", True)
    drag("PocketB", "PocketA", False, lambda: QTest.keyClick(feature_tree(), Qt.Key_Escape))
    check(message() is None, "A refused drag opens a message")
    # some features are hidden by the filter
    box = next(e for e in mw().findChildren(QtWidgets.QLineEdit) if e.placeholderText() == "Filter")
    box.setText("Pocket")
    drag("PocketB", "PocketA", False, lambda: check(cursor() == Qt.ForbiddenCursor, "Allowed while filtering"))
    box.clear()
    wait(500)
    # a tool is open
    Gui.ActiveDocument.setEdit(doc.PocketA)
    wait_until(lambda: Gui.Control.activeDialog(), "the pocket's panel")
    if feature_tree().isVisible():
        drag("PocketB", "PocketA", False, lambda: check(cursor() == Qt.ForbiddenCursor, "Allowed while a tool is open"))
    Gui.ActiveDocument.resetEdit()
    Gui.Control.closeDialog()
    wait(800)
    doc.recompute()
    # switched off
    trigger("Blueslate_ToggleReorder")
    drag("PocketB", "PocketA", False)
    trigger("Blueslate_ToggleReorder")
    check(order(body) == START, f"Something was moved: {order(body)}")
    check(not differences(before, snapshot(doc)), f"Something changed: {differences(before, snapshot(doc))}")

    # the tree waits for the end of a move, even if FreeCAD handles events in the middle
    from freecad.Blueslate import reorder as blueslate_reorder
    original, shown = blueslate_reorder.relink, []

    def slowly(*args):
        wait(300)
        shown.append([r.data(0, NAME) for r in rows() if r.data(0, KIND) == "step"])
        original(*args)
    blueslate_reorder.relink = slowly
    drag("PocketB", "PocketA", False)
    wait(500)
    blueslate_reorder.relink = original
    check(shown and all(s == START for s in shown), f"Rebuilt during the move: {shown}")
    check(order(body) != START, "The slow move did nothing")
    doc.undo()
    wait(500)
    wait_for_tree(body)

    # the drop finds something that the check before did not

    def fails(*_):
        raise blueslate_reorder.Refused("Corner would lose its edge.")
    blueslate_reorder.relink = fails
    drag("Corner", "Pad", True)
    blueslate_reorder.relink = original
    box = message()
    check(box and "Corner would lose its edge." in box.text(), "No message says why it was undone")
    shot("message")
    box.accept()
    wait(300)
    check(not differences(before, snapshot(doc)), "The failed move left something behind")

    # a body in a part, with a second body
    part, other = doc.addObject("App::Part", "Part"), doc.addObject("PartDesign::Body", "Other")
    part.addObject(body)
    part.addObject(other)
    doc.recompute()
    wait(800)
    drag("PocketB", "PocketA", False)
    check(order(body) == ["Pad", "PocketB", "PocketA", "Corner", "Rim"], f"In a part: {order(body)}")
    doc.undo()
    wait(500)
    wait_for_tree(body)
    drag("PocketB", "Other", False, lambda: check(feature_tree().target is None
                                                  or feature_tree().target[1] == "Rim", "Leaves its body"), drop=False)
    QTest.keyClick(feature_tree(), Qt.Key_Escape)
    wait(300)
    check(order(body) == START, f"Something was moved: {order(body)}")

    # the rebuild waits for the end of a drag, and a closed document ends it
    drag("PocketB", "PocketA", False, drop=False)
    App.closeDocument(doc.Name)
    wait(500)
    QTest.mouseRelease(feature_tree().viewport(), Qt.LeftButton, Qt.NoModifier, QtCore.QPoint(40, 40))
    wait(500)
    check(not [r for r in rows() if r.data(0, KIND) == "step"], "The closed document is still listed")


def check_refused(*names):
    # the check goes on while the pointer rests, which takes longer on a busy computer
    wait_until(lambda: cursor() == Qt.ForbiddenCursor, "the pointer to show that the move is not allowed")
    check(feature_tree().target is None, "A line shows for a move that is not allowed")
    tip = QtWidgets.QToolTip.text()
    check(QtWidgets.QToolTip.isVisible() and all(n in tip for n in names), f"The reason is {tip!r}")


run(main)
