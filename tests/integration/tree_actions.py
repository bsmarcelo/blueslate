# SPDX-License-Identifier: LGPL-2.1-or-later
"""Selection, rollback bar, eye, rename, suppress, filter, error mark and double-click."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403


def selected():
    return [s.ObjectName for s in Gui.Selection.getSelectionEx()]


def main():
    doc = new_part()
    tree = feature_tree()
    viewport = tree.viewport()
    pad, fillet, body = doc.getObject("Pad"), doc.getObject("Fillet"), doc.getObject("Body")

    # selection, both ways
    Gui.Selection.clearSelection()
    click(viewport, row_point(row_of("Pad")))
    wait_until(lambda: selected() == ["Body"] or selected() == ["Pad"], "a click in the tree to select")
    check(Gui.Selection.getSelectionEx("", 0)[0].SubElementNames[0].startswith("Pad."), "Not the pad")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, "Pocket")
    wait_until(lambda: [r.data(0, NAME) for r in tree.selectedItems()] == ["Pocket"],
               "FreeCAD's selection to reach the tree")
    Gui.Selection.clearSelection()
    wait_until(lambda: not tree.selectedItems(), "the tree to drop the selection")

    # the rollback bar
    check(body.Tip == fillet, "The fillet is not the tip")
    bar = next(r for r in rows() if r.data(0, KIND) == "bar")
    start, end = row_point(bar), row_point(row_of("Pad"))
    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, start)
    for step in range(1, 6):
        QTest.mouseMove(viewport, start + (end - start) * step / 5)
        wait(30)
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, end)
    wait_until(lambda: body.Tip == pad, "dragging the bar to make the pad the tip")
    check(pad.ViewObject.Visibility and not fillet.ViewObject.Visibility, "The view does not show the pad")
    doc.undo()
    wait_until(lambda: body.Tip == fillet, "undo to restore the fillet")
    wait(500)

    # the eye
    for expected in (not fillet.ViewObject.Visibility, fillet.ViewObject.Visibility):
        click(viewport, row_point(row_of("Fillet"), column=1))
        wait_until(lambda expected=expected: fillet.Visibility == expected, "the eye to show or hide")
        wait(300)

    # rename
    click(viewport, row_point(row_of("Pocket")))
    wait(300)
    tree.setFocus()
    QTest.keyClick(tree, Qt.Key_F2)
    editor = wait_until(lambda: tree.findChild(QtWidgets.QLineEdit), "F2 to start renaming")
    editor.selectAll()
    QTest.keyClicks(editor, "Bore")
    QTest.keyClick(editor, Qt.Key_Return)
    wait_until(lambda: doc.getObject("Pocket").Label == "Bore", "the new name")
    wait_until(lambda: row_of("Pocket").text(0) == "Bore", "the tree to show the new name")

    # suppress, from the context menu
    Gui.Selection.clearSelection()
    tree.customContextMenuRequested.emit(row_point(row_of("Fillet")))
    menu = wait_until(lambda: QtWidgets.QApplication.activePopupWidget(), "the context menu")
    next(a for a in menu.actions() if a.text() == "Suppress").trigger()
    menu.close()
    wait_until(lambda: fillet.Suppressed, "the fillet to be suppressed")
    wait_until(lambda: "Suppressed" in row_of("Fillet").toolTip(0), "the tree to show it")
    doc.undo()
    wait_until(lambda: not fillet.Suppressed, "undo to unsuppress")
    wait(500)

    # filter
    click(mw().findChild(QtWidgets.QToolButton, "FeatureTreeSearch"))
    field = next(f for f in mw().findChildren(QtWidgets.QLineEdit)
                 if f.placeholderText() == "Filter")
    QTest.keyClicks(field, "bore")
    wait(300)
    check(not row_of("Pocket").isHidden() and row_of("Pad").isHidden() and row_of("Fillet").isHidden(),
          "The filter does not narrow the tree to the match")
    field.clear()
    wait(500)
    check(not row_of("Pad").isHidden(), "Clearing the filter does not bring the rows back")

    # error mark
    good = fillet.Radius
    fillet.Radius = 500
    doc.recompute()
    wait_until(lambda: row_of("Fillet").text(0).startswith("⚠ "), "the error mark")
    fillet.Radius = good
    doc.recompute()
    wait_until(lambda: not row_of("Fillet").text(0).startswith("⚠ "), "the error mark to go")
    wait(500)

    # double-click edits
    click(viewport, row_point(row_of("Pad")), double=True)
    wait_until(lambda: Gui.Control.activeDialog(), "a double-click to open the pad")
    edited = Gui.ActiveDocument.getInEdit()
    check(edited is not None and edited.Object == pad, "The pad is not the object in edit")
    Gui.ActiveDocument.resetEdit()
    Gui.Control.closeDialog()
    wait(500)


run(main)
