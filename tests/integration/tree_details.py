# SPDX-License-Identifier: LGPL-2.1-or-later
"""The row being edited, the mark on the selected row, search in the header, and dragging over the eyes."""
import os
import sys

sys.path.insert(0, os.environ["BLUESLATE_TESTS"])
from harness import *                          # noqa: E402,F403
from checks import *                           # noqa: E402,F403


def window_point(widget, pos):
    return mw().windowHandle().mapFromGlobal(widget.mapToGlobal(pos))


def sweep(first, last, cancel=False, steps=2):
    """Press on one eye, drag to another with real events, and let go."""
    tree, window = feature_tree(), mw().windowHandle()
    points = [row_point(row_of(n), 1) for n in (first, last)]
    QtGui.QCursor.setPos(tree.viewport().mapToGlobal(points[0]))
    wait(300)
    QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, window_point(tree.viewport(), points[0]))
    for i in range(1, steps + 1):
        at = points[0] + (points[1] - points[0]) * i / steps
        QtGui.QCursor.setPos(tree.viewport().mapToGlobal(at))
        QTest.mouseMove(window, window_point(tree.viewport(), at))
        wait(100)
    if cancel:
        QTest.keyClick(window, Qt.Key_Escape)
        wait(100)
    shot(f"sweep-{first}-{last}")
    QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, window_point(tree.viewport(), points[1]))
    wait(500)


def colour(name, x):
    """What is drawn in a row, x pixels from the left edge."""
    row = feature_tree().visualItemRect(row_of(name))
    image = feature_tree().viewport().grab().toImage()
    ratio = image.devicePixelRatio()
    return image.pixelColor(int(x * ratio), int(row.center().y() * ratio)).name()


def main():
    arrange_docked()
    doc = new_part()
    resize_window(1250, 760)
    trigger("Std_ViewFitAll")
    wait_still()
    dark = theme().endswith("Dark")
    accent, soft = ("#3a88ee", "#2a466e") if dark else ("#2678da", "#d6e6fa")
    fillet = doc.getObject("Fillet")
    names = {o.Role: o.Name for o in doc.getObject("Body").Origin.OriginFeatures}
    first, middle, last = (doc.getObject(names[r]) for r in ("XZ_Plane", "XY_Plane", "YZ_Plane"))

    # the selected row
    check(colour("Pad", 2) != accent, "A row that is not selected has the bar")
    click(feature_tree().viewport(), row_point(row_of("Pad")))
    wait(300)
    check(colour("Pad", 2) == accent, f"No bar on the selected row: {colour('Pad', 2)}")
    shot("selected")
    Gui.Selection.clearSelection()
    wait(300)

    # dragging over the eyes, there and back, also when the pointer skips rows
    from freecad.Blueslate.blueslate_tree_outline import is_shown

    def shown():
        return [is_shown(o) for o in (first, middle, last)]
    check(shown() == [False] * 3, f"The planes start as {shown()}")
    undo = doc.UndoCount
    sweep(first.Name, last.Name, steps=1)
    check(shown() == [True] * 3, f"Dragging down shows {shown()}")
    check(doc.UndoCount == undo + 1, f"One drag made {doc.UndoCount - undo} undo steps")
    check(not feature_tree().dragging(), "The drag does not end")
    sweep(last.Name, middle.Name)
    check(shown() == [True, False, False], f"Dragging up leaves {shown()}")
    doc.undo()
    wait(300)
    check(shown() == [True] * 3, f"Undo gives {shown()}")
    doc.undo()
    wait(300)
    check(shown() == [False] * 3, f"A second undo gives {shown()}")
    sweep(first.Name, last.Name, cancel=True)
    check(shown() == [False] * 3, f"Escape still changed {shown()}")
    click(feature_tree().viewport(), row_point(row_of("Fillet"), 1))
    wait(400)
    check(not fillet.Visibility, "A click on an eye does nothing")
    click(feature_tree().viewport(), row_point(row_of("Fillet"), 1))
    wait(400)
    check(fillet.Visibility, "A second click on the eye does nothing")

    # search takes the place of the names, and the tree stays where it is
    top = feature_tree().mapToGlobal(QtCore.QPoint(0, 0)).y()
    search, more = (mw().findChild(QtWidgets.QToolButton, "FeatureTree" + n) for n in ("Search", "More"))
    if search.isHidden():
        click(more)
        menu = wait_until(lambda: QtWidgets.QApplication.activePopupWidget(), "the More menu")
        click(menu, menu.actionGeometry(menu.actions()[0]).center())
    else:
        click(search)
    for letter in "po":
        QTest.keyClick(mw().windowHandle(), letter)
    wait(300)
    count = mw().findChild(QtWidgets.QLabel, "FeatureTreeCount")
    check(count.isVisible() and count.text().split()[0] == "1", f"The count says {count.text()!r}")
    check(feature_tree().mapToGlobal(QtCore.QPoint(0, 0)).y() == top, "The tree jumps when the search opens")
    check(not mw().findChild(QtWidgets.QTabBar, "FeatureTreeTabs").isVisible(), "The names are still there")
    shot("search")
    for letter in "xx":
        QTest.keyClick(mw().windowHandle(), letter)
    wait(200)
    check(count.text().split()[0] == "0", f"The count says {count.text()!r} for nothing")
    QTest.keyClick(mw().windowHandle(), Qt.Key_Escape)
    wait(300)
    check(not count.isVisible() and feature_tree().mapToGlobal(QtCore.QPoint(0, 0)).y() == top,
          "Something of the search stays")

    # the sketch being edited. One Panel would put its Tasks panel in the tree's place
    trigger("Blueslate_OnePanel")
    row_of("Pad").setExpanded(True)
    wait(200)
    click(feature_tree().viewport(), row_point(row_of("Sketch")), double=True)
    wait_until(lambda: Gui.ActiveDocument.getInEdit(), "the sketch to open")
    wait_until(lambda: feature_tree().editing == "Sketch", "the tree to notice")
    wait(500)
    shot("editing")
    if feature_tree().isVisible():
        at = feature_tree().viewport().width() - 40
        feature_tree().scrollToItem(row_of("Sketch"))
        check(colour("Sketch", 2) == accent and colour("Sketch", at) == soft, "The open sketch is not marked")
    check("editing" not in row_of("Sketch").text(0), "The mark became part of the name")
    Gui.ActiveDocument.resetEdit()
    wait_until(lambda: feature_tree().editing is None, "the mark to go")
    wait(300)
    check(doc.getObject("Sketch").Label == "Sketch", "The sketch was renamed")
    trigger("Blueslate_OnePanel")


run(main)
