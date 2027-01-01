# SPDX-License-Identifier: LGPL-2.1-or-later
"""Names that look like HTML are shown as they are in the tree's tooltips and messages."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from PySide6.QtGui import Qt as Text  # noqa: E402  (FreeCAD's PySide has no mightBeRichText)
from harness import *  # noqa: E402, F403


NAMES = "A < B > C", "<b>1</b>", 'Nut & "bolt" <i>'


def seen(tip):
    """What a person reads in a tooltip."""
    if not Text.mightBeRichText(tip):
        return tip
    text = QtGui.QTextDocument()
    text.setHtml(tip)
    return text.toPlainText().replace("\xa0", " ")


def main():
    doc = new_part()
    tree, viewport = feature_tree(), feature_tree().viewport()
    pad, pocket = doc.getObject("Pad"), doc.getObject("Pocket")
    for name in NAMES:
        pocket.Label = name
        wait(500)
        tip = seen(row_of("Pocket").toolTip(0))
        check(tip.startswith(f"{pocket.Label} (Pocket)"), f"{pocket.Label!r} is shown as {tip!r}")

    pad.Label = "<b>base</b>"
    wait(500)
    # the pocket can't go before the pad's sketch is used: the reason names the pad
    start, end = row_point(row_of("Pocket")), row_point(row_of("Pad")) - QtCore.QPoint(0, 9)
    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, start)
    for step in range(1, 8):
        QTest.mouseMove(viewport, start + (end - start) * step / 7)
        wait(40)
    reason = QtWidgets.QToolTip.text()
    QTest.mouseMove(viewport, start)
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, start)
    wait(300)
    check(reason, "No reason was shown")
    check(pocket.Label in seen(reason), f"The reason is shown as {seen(reason)!r}")

    pocket.Label = "<b>1</b>"
    from freecad.Blueslate import reorder as blueslate_reorder
    keep, blueslate_reorder.move = blueslate_reorder.move, lambda feature, after: "<b>1</b> needs it."
    try:
        tree.moved.emit("Fillet", "Pad")
        box = wait_until(lambda: mw().findChild(QtWidgets.QMessageBox, "ReorderMessage"), "the message")
        check(box.textFormat() == Qt.PlainText, "The message reads names as HTML")
        box.close()
    finally:
        blueslate_reorder.move = keep
    wait(300)


run(main)
