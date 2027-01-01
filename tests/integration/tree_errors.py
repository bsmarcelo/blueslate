# SPDX-License-Identifier: LGPL-2.1-or-later
"""Errors that are expected are handled, and others are shown instead of hidden."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import panels as blueslate_panels  # noqa: E402
from freecad.Blueslate import reorder as blueslate_reorder  # noqa: E402
from freecad.Blueslate import tree_outline as outline  # noqa: E402


def report():
    return dock("Report view").findChild(QtWidgets.QTextEdit).toPlainText()


class Stuck:
    """Stands for a feature whose tool fails to open."""
    Label = "Stuck pad"

    def __init__(self, obj):
        self.obj = obj

    def __getattr__(self, name):
        return getattr(self.obj, name)

    class ViewObject:
        @staticmethod
        def doubleClicked():
            raise RuntimeError("no tool today")


def main():
    doc = new_part()
    panel = mw().findChild(QtWidgets.QWidget, "FeatureTreePanel")

    # a failure to open is reported, and nothing else is opened instead
    panel.object = lambda _: Stuck(doc.getObject("Pad"))
    try:
        click(feature_tree().viewport(), row_point(row_of("Pad")), double=True)
    finally:
        del panel.object
    wait(500)
    check(not Gui.ActiveDocument.getInEdit() and not Gui.Control.activeDialog(), "Something was opened anyway")
    check(report().count("Stuck pad could not be opened: RuntimeError: no tool today") == 1,
          f"The Report view says: {report()}")

    # an object that is gone, and one that has nothing to show
    box = doc.addObject("Part::Box", "Box")
    check(outline.is_a(box, "Part::Box") and outline.claimed(box) == [], "The box is no box")
    doc.removeObject("Box")
    check(not outline.is_a(box, "Part::Box") and outline.claimed(box) == [], "A deleted box is a box")
    bare = doc.addObject("App::GeoFeature", "Bare")
    check(bare.ViewObject is None, "The bare object is no example any more")
    check(outline.claimed(bare) == [], "A bare object has children")
    doc.removeObject("Bare")

    # names of faces and edges that a shape doesn't have
    pad, element = doc.getObject("Pad"), blueslate_reorder.element
    check(element(pad, "Edge1").ShapeType == "Edge", "The pad has no first edge")
    for name in ("Edge999", "Face0", "Nope", "Nope.Edge1", ""):
        check(element(pad, name) is None, f"The pad has {name!r}")
    for obj in doc.Objects:                    # every link can be read, or a move would miss it
        for prop in obj.PropertiesList:
            blueslate_reorder.links(obj, prop)

    # a view that is closed during a glide, or while looking for it
    other = App.newDocument("Other")
    wait(500)
    window = port()
    check(blueslate_panels.Panels.view_of(window) is not None, "The open view is not found")
    camera = blueslate_panels.Camera(view())
    App.closeDocument(other.Name)
    wait(300)
    check(blueslate_panels.Panels.view_of(window) is None, "A closed view is found")
    blueslate_panels._panels.glide = [camera, camera.pos, camera.size, camera.pos, camera.size, 0]
    blueslate_panels._panels.glide_step()
    check(blueslate_panels._panels.glide is None, "The glide of a closed view goes on")


run(main)
