# SPDX-License-Identifier: LGPL-2.1-or-later
"""A drag stays smooth while the edges take long to check, and the answer comes when the pointer rests."""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import block, differences, order, snapshot  # noqa: E402
from freecad.Blueslate import blueslate_reorder as reorder  # noqa: E402

START = ["Pad", "PocketA", "PocketB", "Corner", "Rim"]
compared = [0]
original = reorder.compare


def slow(shape, old):
    """As in a body with hundreds of features: each part takes a while, and there are many."""
    for name in original(shape, old):
        for _ in range(3):
            time.sleep(0.003)
            yield None
        compared[0] += 1
        yield name


def move_to(pos):
    """One move of the mouse. Return how long it took, in ms."""
    viewport = feature_tree().viewport()
    event = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(pos), QtCore.QPointF(viewport.mapToGlobal(pos)),
                              Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    start = time.perf_counter()
    QtWidgets.QApplication.sendEvent(viewport, event)
    return (time.perf_counter() - start) * 1000


def press_on(name):
    wait(300)
    start = row_point(row_of(name))
    QTest.mousePress(feature_tree().viewport(), Qt.LeftButton, Qt.NoModifier, start)
    return start


def spot(name, below):
    return row_point(row_of(name)) + QtCore.QPoint(20, 7 if below else -7)


def cursor():
    return feature_tree().viewport().cursor().shape()


def message():
    return mw().findChild(QtWidgets.QMessageBox, "ReorderMessage")


def main():
    doc = block()
    body, before, tree = doc.Body, snapshot(doc), feature_tree()
    reorder.compare = slow
    try:
        # Rim is a fillet on an edge of PocketA, which only comparing the edges can tell
        above, other = spot("PocketA", False), spot("PocketB", False)
        press_on("Rim")
        took = [move_to(other), move_to(above), move_to(above + QtCore.QPoint(3, 0))]
        check(max(took) < 100, f"The moves took {took} ms")
        check(tree.checking is not None, "The check is done already, so this proves nothing")
        check(cursor() == Qt.ClosedHandCursor and tree.target, "No line while the check isn't done")
        wait_until(lambda: cursor() == Qt.ForbiddenCursor, "the refusal once the pointer rests")
        check(tree.target is None and "PocketA" in QtWidgets.QToolTip.text(), f"Why: {QtWidgets.QToolTip.text()!r}")

        # what was found out counts for the other places
        done = compared[0]
        move_to(other)
        wait_until(lambda: tree.checking is None, "the check of the other place")
        check(tree.target and cursor() == Qt.ClosedHandCursor, "It can't go to a place where it can")
        move_to(above)
        check(cursor() == Qt.ForbiddenCursor, "The answer for the first place is forgotten")
        check(compared[0] == done, f"{compared[0] - done} parts were compared again")
        QTest.keyClick(tree, Qt.Key_Escape)
        QTest.mouseRelease(tree.viewport(), Qt.LeftButton, Qt.NoModifier, above)
        check(not tree.rest.isActive() and tree.checking is None, "The check goes on after Escape")
        wait(300)

        # a drop that is quicker than the check
        press_on("Rim")
        move_to(other)
        move_to(above)
        check(tree.checking is not None, "The check is done already, so this proves nothing")
        QTest.mouseRelease(tree.viewport(), Qt.LeftButton, Qt.NoModifier, above)
        box = wait_until(message, "the message after the drop")
        check("PocketA" in box.text(), f"The message is {box.text()!r}")
        box.close()
        wait(500)
        check(order(body) == START and not differences(before, snapshot(doc)), f"The drop changed {order(body)}")

        # the document closes while the pointer rests
        press_on("Rim")
        move_to(other)
        move_to(above)
        wait(150)
        App.closeDocument(doc.Name)
        wait(500)
        QTest.mouseRelease(tree.viewport(), Qt.LeftButton, Qt.NoModifier, above)
        wait(500)
        check(not list(rows()), "The closed document is still listed")
    finally:
        reorder.compare = original


run(main)
