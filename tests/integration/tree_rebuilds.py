# SPDX-License-Identifier: LGPL-2.1-or-later
"""Hiding or renaming a feature changes its rows without a rebuild, and a rebuild asks each object once."""
import collections
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import tree as blueslate_tree  # noqa: E402
from freecad.Blueslate import tree_outline as blueslate_tree_outline  # noqa: E402
from freecad.Blueslate import tree_panel as blueslate_tree_panel  # noqa: E402

counted = collections.Counter()                # names of the objects asked for their children, and "rebuild"


def count():
    """Count what the tree does from now on."""
    def watch(owner, name, key):
        original = getattr(owner, name)

        def call(*args):
            counted[key(*args)] += 1
            return original(*args)
        setattr(owner, name, call)
    watch(blueslate_tree_outline, "claimed", lambda obj: obj.Name)
    watch(blueslate_tree_panel.FeatureTree, "fill", lambda *_: "rebuild")


def eye(name):
    """Whether each row of an object has an open eye."""
    shown = blueslate_tree._panel.eyes[0].cacheKey()
    return [r.icon(1).cacheKey() == shown for r in rows() if r.data(0, NAME) == name and not r.icon(1).isNull()]


def expect(rebuilds, when):
    wait(500)
    check(counted["rebuild"] == rebuilds, f"{counted['rebuild']} rebuilds instead of {rebuilds} after {when}")
    counted.clear()


def click_eye(name):
    click(feature_tree().viewport(), row_point(row_of(name), 1))


def main():
    doc = new_part()
    wait(600)
    count()

    # the eyes
    check(eye("Fillet") == [True] and eye("Pocket") == [False], f"At first: {eye('Fillet')}, {eye('Pocket')}")
    click_eye("Fillet")
    expect(0, "hiding a feature with its eye")
    check(not doc.getObject("Fillet").Visibility and eye("Fillet") == [False], "The eye is still open")
    click_eye("Pocket")                        # a body shows one of its features at a time
    expect(0, "showing another feature")
    check(eye("Pocket") == [True], "The eye is still closed")
    click_eye("Fillet")
    expect(0, "showing the first one again")
    check(eye("Fillet") == [True] and eye("Pocket") == [False], f"In the end: {eye('Fillet')}, {eye('Pocket')}")
    doc.getObject("Body").Visibility = False
    expect(0, "hiding the body")
    check(set(eye("Body")) == {False}, f"The eyes of the body: {eye('Body')}")
    doc.getObject("Body").Visibility = True

    # the planes of an origin show only when it does
    origin = doc.getObject("Body").Origin
    planes = [o.Name for o in origin.OriginFeatures if o.Role in ("XY_Plane", "XZ_Plane", "YZ_Plane")]
    for on in (True, False):
        for name in planes:
            doc.getObject(name).Visibility = True
        origin.Visibility = on
        expect(0, "a change of the origin")
        check([eye(n) for n in planes] == [[on]] * 3, f"The origin is {on}, its planes {[eye(n) for n in planes]}")

    # labels
    doc.getObject("Pad").Label = "Base <b>"
    doc.getObject("Sketch").Label = "Outline"
    doc.getObject("Body").Label = "Housing"
    expect(0, "new labels")
    check(row_of("Pad").text(0) == "Base <b>" and "Base &lt;b&gt;" in row_of("Pad").toolTip(0),
          f"{row_of('Pad').text(0)}: {row_of('Pad').toolTip(0)}")
    check(row_of("Sketch").text(0) == "(-) Outline" and "Not fully constrained" in row_of("Sketch").toolTip(0),
          f"{row_of('Sketch').text(0)}: {row_of('Sketch').toolTip(0)}")
    check([r.text(0) for r in rows() if r.data(0, NAME) == "Body" and r.data(0, KIND) == "body"] == ["Housing"],
          "The body has its old name")
    panel = blueslate_tree._panel
    panel.header.search.setChecked(True)
    panel.header.filter.setText("outline")
    wait(300)
    check(panel.header.count.toolTip() == "1 found",
          f"The filter doesn't know the new label: {panel.header.count.toolTip()}")
    doc.getObject("Sketch").Label = "Profile"
    wait(500)
    check(panel.header.count.toolTip() == "0 found",
          f"The filter still finds the old label: {panel.header.count.toolTip()}")
    panel.header.search.setChecked(False)
    wait(500)

    # the label of what failed is also in the tooltips above it
    doc.getObject("Fillet").Radius = 500
    doc.recompute()
    wait(600)
    doc.getObject("Fillet").Label = "Round"
    wait(600)
    root = feature_tree().topLevelItem(0)
    check("Round" in root.toolTip(0), f"The tooltip of the document is {root.toolTip(0)}")
    doc.getObject("Fillet").Radius = 2
    doc.recompute()
    wait(600)

    # a rebuild, and undo
    counted.clear()
    panel.rebuild()
    counted.pop("rebuild")
    check(counted and set(counted.values()) == {1}, f"Asked for their children more than once: {counted}")
    counted.clear()
    doc.openTransaction("Hide")
    doc.getObject("Fillet").Visibility = False
    doc.commitTransaction()
    wait(300)
    doc.undo()
    wait(500)
    check(eye("Fillet") == [True], "Undo did not open the eye again")


run(main)
