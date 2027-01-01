# SPDX-License-Identifier: LGPL-2.1-or-later
"""Renaming in the tree stores what was typed. The marks that the tree adds never get into a label, or out of it."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403


def rename(name, *steps, key=Qt.Key_Return):
    """Press F2 on a row and type. Return what the field showed first."""
    tree = feature_tree()
    wait(400)                                  # a rebuild would close the field
    click(tree.viewport(), row_point(row_of(name)))
    wait(300)
    tree.setFocus()
    QTest.keyClick(tree, Qt.Key_F2)
    editor = wait_until(lambda: tree.findChild(QtWidgets.QLineEdit), "F2 to start renaming")
    shown = editor.text()
    for step in steps:
        QTest.keyClicks(editor, step) if isinstance(step, str) else QTest.keyClick(editor, step)
    QTest.keyClick(editor, key)
    wait_until(lambda: not tree.findChild(QtWidgets.QLineEdit), "the field to close")
    wait(400)
    return shown


def expect(obj, label, row):
    check(obj.Label == label, f"The label is {obj.Label!r}, not {label!r}")
    wait_until(lambda: row_of(obj.Name).text(0) == row, f"the row to show {row!r}")


def main():
    import Part
    import Sketcher
    doc = new_part()
    pad, fillet = doc.getObject("Pad"), doc.getObject("Fillet")
    loose, hole = doc.getObject("Sketch"), doc.getObject("Sketch001")
    row_of("Pad").setExpanded(True)
    row_of("Pocket").setExpanded(True)

    # a feature, whose row has no marks
    for label in ("Plate (-) tolerance", "Hot ⚠ plate", "(-) Plate", "⚠ Plate", "(-) (-) Plate"):
        pad.Label = label
        shown = rename("Pad", Qt.Key_End, " 2")
        check(shown == label, f"The field shows {shown!r} instead of {label!r}")
        expect(pad, label + " 2", label + " 2")
        check("Not fully constrained" not in row_of("Pad").toolTip(0), f"Wrong tooltip for {label!r}")
    rename("Pad", "(-) Typed")                 # F2 selects the old name
    expect(pad, "(-) Typed", "(-) Typed")

    # an under-constrained sketch
    expect(loose, "Sketch", "(-) Sketch")
    check("Not fully constrained" in row_of("Sketch").toolTip(0), "The tooltip doesn't explain the mark")
    check(rename("Sketch", Qt.Key_End, " (-) base") == "Sketch", "The field shows the mark")
    expect(loose, "Sketch (-) base", "(-) Sketch (-) base")
    rename("Sketch", "(-) Base")
    expect(loose, "(-) Base", "(-) (-) Base")
    undo = doc.UndoCount
    check(rename("Sketch") == "(-) Base", "The field does not show the sketch's own (-)")   # nothing typed
    expect(loose, "(-) Base", "(-) (-) Base")
    rename("Sketch", "Other", key=Qt.Key_Escape)
    expect(loose, "(-) Base", "(-) (-) Base")
    check(doc.UndoCount == undo, "A rename without a change is an undo step")

    # a failed feature
    fillet.Radius = 500
    doc.recompute()
    wait_until(lambda: row_of("Fillet").text(0) == "⚠ Fillet", "the error mark")
    rename("Fillet", "Round")
    expect(fillet, "Round", "⚠ Round")
    fillet.Radius = 2
    doc.recompute()
    wait_until(lambda: row_of("Fillet").text(0) == "Round", "the error mark to go")

    # a failed sketch that is constrained, then one that is both
    hole.addConstraint(Sketcher.Constraint("Radius", 0, 9.0))      # against the radius of 5
    doc.recompute()
    check(not hole.isValid(), "The sketch did not fail")
    marks = wait_until(lambda: row_of("Sketch001").text(0).startswith("⚠ ") and row_of("Sketch001").text(0),
                       "the mark of the failed sketch")[:-len("Sketch001")]
    check(rename("Sketch001", Qt.Key_Home, "My ") == "Sketch001", "The field shows the mark of a failure")
    expect(hole, "My Sketch001", marks + "My Sketch001")
    rename("Sketch001", "Hole (-) 5")
    expect(hole, "Hole (-) 5", marks + "Hole (-) 5")
    shot("marks")
    both = doc.getObject("Body").newObject("Sketcher::SketchObject", "Both")
    both.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(9, 0, 0)), False)
    for length in (9.0, 7.0):
        both.addConstraint(Sketcher.Constraint("Distance", 0, length))
    doc.recompute()
    wait_until(lambda: row_of("Both").text(0) == "⚠ (-) Both", "both marks")
    check(rename("Both", Qt.Key_End, " (-) 2") == "Both", "The field shows both marks")
    expect(both, "Both (-) 2", "⚠ (-) Both (-) 2")


run(main)
