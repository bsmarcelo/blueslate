# SPDX-License-Identifier: LGPL-2.1-or-later
"""Every press of Delete in the feature tree deletes the selected feature, and none does while renaming."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import press  # noqa: E402


def delete(doc, name):
    click(feature_tree().viewport(), row_point(row_of(name)))
    # FreeCAD enables its commands for a new selection up to 150 ms later, or more on a busy computer
    wait_until(lambda: action("Std_Delete").isEnabled(), "Delete to be enabled")
    press(Qt.Key_Delete)
    wait(500)
    return doc.getObject(name) is None


def main():
    doc = new_part()
    boxes = [doc.addObject("Part::Box", "Box").Name for _ in range(4)]
    doc.recompute()
    wait(500)

    # two shortcuts on one key take turns, so a single press proves nothing
    done = [delete(doc, name) for name in (*boxes, "Fillet")]
    check(all(done), f"Which presses of Delete worked: {done}")
    doc.undo()
    wait(500)
    check(doc.getObject("Fillet"), "Undo did not bring the feature back")

    row = row_of("Fillet")
    click(feature_tree().viewport(), row_point(row))
    feature_tree().editItem(row_of("Fillet"), 0)
    editor = wait_until(lambda: feature_tree().findChild(QtWidgets.QLineEdit), "the name's editor")
    editor.setFocus()
    editor.selectAll()
    press(Qt.Key_Delete)
    check(editor.text() == "", f"The editor has {editor.text()!r}")
    press(Qt.Key_Escape)
    wait(300)
    check(doc.getObject("Fillet"), "Delete in the name's editor deleted the feature")


run(main)
