# SPDX-License-Identifier: LGPL-2.1-or-later
"""A failed feature can be found in the feature tree while the rows above it are folded."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403


def drawn(row):
    """The text and its colour as the tree draws them."""
    tree = feature_tree()
    index, option = tree.indexFromItem(row), QtWidgets.QStyleOptionViewItem()
    tree.itemDelegate().initStyleOption(option, index)
    return option.text, option.palette.color(QtGui.QPalette.Text).name()


def marked(name):
    """Whether the row of an object is drawn as a failure."""
    text, color = drawn(row_of(name))
    warned = text.startswith("⚠ ")
    check(not text.startswith("⚠ ⚠"), f"Marked twice: {text}")
    check(warned == (color in ("#f06460", "#d63636")), f"{text!r} is drawn in {color}")
    return warned


def show(name, on):
    row_of(name).setExpanded(on)
    wait(100)


def main():
    import Sketcher
    doc = new_part()
    group = doc.addObject("App::DocumentObjectGroup", "Group")
    group.addObject(doc.getObject("Body"))
    calm = doc.addObject("App::DocumentObjectGroup", "Calm")
    calm.addObject(doc.addObject("Part::Box", "Box"))
    doc.recompute()
    wait(600)
    check(not any(marked(n) for n in ("Group", "Calm")), "A part without a failure is marked")

    sketch = doc.getObject("Sketch001")
    sketch.addConstraint(Sketcher.Constraint("Radius", 0, 9.0))    # against the radius of 5
    doc.recompute()
    check(not sketch.isValid(), "The sketch did not fail")
    wait(600)
    for name in ("Group", "Body", "Pocket"):   # from the outside to the failure
        check(marked(name), f"{name} is folded and doesn't show the failure")
        check(sketch.Label in row_of(name).toolTip(0), f"The tooltip of {name} is {row_of(name).toolTip(0)!r}")
        show(name, True)
        if doc.getObject(name).isValid():
            check(not marked(name), f"{name} is unfolded and still marked")
    check(marked("Sketch001"), "The failed sketch is not marked")
    check(not marked("Calm") and not marked("Pad"), "A row without a failure is marked")
    check(row_of("Group").text(0) == "Group", f"The mark became part of the name {row_of('Group').text(0)!r}")
    shot("unfolded")
    show("Group", False)
    check(marked("Group"), "Folding the group again hides the failure")
    shot("folded")

    sketch.delConstraint(sketch.ConstraintCount - 1)
    doc.recompute()
    check(sketch.isValid(), "The sketch is still wrong")
    wait(600)
    check(not marked("Group") and "Failed" not in row_of("Group").toolTip(0), "The mark stays after the repair")


run(main)
