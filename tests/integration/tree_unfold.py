# SPDX-License-Identifier: LGPL-2.1-or-later
"""What a click on the model unfolds in the feature tree stays unfolded while features are edited."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import pick, press  # noqa: E402

KEY = Qt.UserRole + 2                         # where blueslate_tree_rows stores the stable id of a row
TOP = App.Vector(12, 0, 10)                    # on the top face of the part


def unfolded():
    return sorted({r.data(0, KEY) for r in rows() if r.childCount() and r.isExpanded()})


def visible(name):
    """Whether every row above the feature's is unfolded."""
    row = row_of(name).parent()
    while row and row.isExpanded():
        row = row.parent()
    return row is None


def open_tool(name):
    click(feature_tree().viewport(), row_point(row_of(name)), double=True)
    wait_until(Gui.Control.activeDialog, f"the tool of {name}")
    wait(600)


def close_tool(button):
    box = next(b for b in mw().findChildren(QtWidgets.QDialogButtonBox)
               if b.isVisible() and b.button(getattr(QtWidgets.QDialogButtonBox, button)))
    click(box.button(getattr(QtWidgets.QDialogButtonBox, button)))
    wait_until(lambda: not Gui.Control.activeDialog(), "the tool to close")
    wait(600)


def fold(name):
    """Fold a row with its arrow."""
    tree, row = feature_tree(), row_of(name)
    tree.scrollToItem(row)
    rect = tree.visualItemRect(row)
    click(tree.viewport(), QtCore.QPoint(rect.left() - tree.indentation() // 2, rect.center().y()))
    wait(300)


def main():
    doc = new_part()
    body, outer, inner = doc.getObject("Body"), *(doc.addObject("App::DocumentObjectGroup", n)
                                                  for n in ("Outer", "Inner"))
    outer.addObject(inner)
    inner.addObject(body)
    other = doc.addObject("App::DocumentObjectGroup", "Other")
    other.addObject(doc.addObject("Part::Box", "Box"))
    doc.getObject("Box").Placement.Base = App.Vector(60, 0, 0)
    doc.recompute()
    Gui.ActiveDocument.ActiveView.fitAll()
    wait_still()
    wait(500)
    check(not visible("Pad") and not visible("Box"), f"A new document has {unfolded()} unfolded")

    pick(TOP)
    wait_until(lambda: visible("Pad"), "the tree to unfold after a click on the model")
    wait(300)
    before = unfolded()
    for button, length in (("Cancel", 10), ("Ok", 11)):
        open_tool("Pad")
        check(unfolded() == before, f"The tool is open: {before} became {unfolded()}")
        if length != 10:
            spin = next(w for w in mw().findChildren(QtWidgets.QAbstractSpinBox, "lengthEdit") if w.isVisible())
            spin.setFocus()
            spin.selectAll()
            for letter in str(length):
                QTest.keyClick(mw().windowHandle(), letter)
            press(Qt.Key_Tab)
        close_tool(button)
        check(doc.getObject("Pad").Length.Value == length, f"{button}: the pad is {doc.getObject('Pad').Length}")
        check(unfolded() == before, f"After {button}: {before} became {unfolded()}")
    Gui.Selection.clearSelection()
    doc.recompute(None, True)
    wait(600)
    check(unfolded() == before, f"Without a selection: {before} became {unfolded()}")

    pick(App.Vector(12, 0, 11))                # what is folded by hand stays folded, although it is selected
    wait(500)
    chosen = Gui.Selection.getSelectionEx()
    check(chosen, "The click on the model selected nothing")
    fold("Outer")
    check(not visible("Pad"), "The arrow did not fold the group")
    doc.getObject("Pad").Label = "Base"
    wait(600)
    check(not visible("Pad"), "A group folded by hand unfolded after a change")

    Gui.Selection.clearSelection()             # the next click leads there again
    wait(300)
    pick(App.Vector(12, 0, 11))
    wait_until(lambda: visible("Pad"), "the tree to unfold again")
    check(not visible("Box"), "Another group unfolded too")


run(main)
